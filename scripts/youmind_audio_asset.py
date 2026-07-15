#!/usr/bin/env python3
"""Inspect/download YouMind audio artifacts and keep conservative provenance."""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.request
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Iterable


URL_RE = re.compile(r"https?://[^\s\"'<>]+")
AUDIO_SUFFIXES = {".aac", ".aiff", ".flac", ".m4a", ".mp3", ".ogg", ".opus", ".wav", ".webm"}
KEY_SCORES = {
    "playurl": 120,
    "play_url": 120,
    "audiourl": 110,
    "audio_url": 110,
    "downloadurl": 100,
    "download_url": 100,
    "storageurl": 75,
    "storage_url": 75,
    "originalurl": 70,
    "original_url": 70,
    "url": 30,
}


@dataclass(frozen=True)
class Candidate:
    url: str
    path: str
    score: int


def read_json_source(source: str) -> Any:
    text = sys.stdin.read() if source == "-" else Path(source).expanduser().read_text(encoding="utf-8")
    return json.loads(text)


def _urls_in_string(value: str) -> Iterable[str]:
    if value.startswith("http://") or value.startswith("https://"):
        yield value
        return
    yield from URL_RE.findall(value)


def _score(key: str, path: str, url: str) -> int:
    normalized_key = key.lower().replace("-", "_")
    compact_key = normalized_key.replace("_", "")
    score = KEY_SCORES.get(normalized_key, KEY_SCORES.get(compact_key, 0))
    lower_path = path.lower()
    lower_url = url.lower().split("?", 1)[0]
    suffix = Path(lower_url).suffix
    if suffix in AUDIO_SUFFIXES:
        score += 80
    if any(token in lower_path for token in ("audio", "voice", "media", "pod", "tts")):
        score += 35
    if any(token in lower_url for token in ("audio", "voice", "speech", "tts")):
        score += 20
    if any(lower_url.endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".gif", ".svg", ".mp4", ".mov")):
        score -= 100
    return score


def find_candidates(payload: Any) -> list[Candidate]:
    found: dict[str, Candidate] = {}

    def walk(value: Any, path: str = "$", key: str = "") -> None:
        if isinstance(value, dict):
            for child_key, child_value in value.items():
                walk(child_value, f"{path}.{child_key}", str(child_key))
            return
        if isinstance(value, list):
            for index, child_value in enumerate(value):
                walk(child_value, f"{path}[{index}]", key)
            return
        if not isinstance(value, str):
            return

        stripped = value.strip()
        if stripped[:1] in {"{", "["}:
            try:
                walk(json.loads(stripped), f"{path}<json>", key)
            except json.JSONDecodeError:
                pass

        for url in _urls_in_string(stripped):
            clean = url.rstrip(".,);]")
            candidate = Candidate(clean, path, _score(key, path, clean))
            previous = found.get(clean)
            if previous is None or candidate.score > previous.score:
                found[clean] = candidate

    walk(payload)
    return sorted(found.values(), key=lambda item: (-item.score, item.path, item.url))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_ffprobe() -> str | None:
    direct = shutil.which("ffprobe")
    if direct:
        return direct
    patterns = (
        "/opt/homebrew/Cellar/ffmpeg/*/bin/ffprobe",
        "/usr/local/Cellar/ffmpeg/*/bin/ffprobe",
        "/opt/homebrew/Caskroom/miniforge/base/pkgs/ffmpeg-*/bin/ffprobe",
        str(Path.home() / "miniforge3/pkgs/ffmpeg-*/bin/ffprobe"),
    )
    candidates = [candidate for pattern in patterns for candidate in glob.glob(pattern)]
    executable = [candidate for candidate in candidates if Path(candidate).is_file() and Path(candidate).stat().st_mode & 0o111]
    return sorted(executable, reverse=True)[0] if executable else None


def probe_media(path: Path) -> dict[str, Any]:
    ffprobe = find_ffprobe()
    if not ffprobe:
        return {"available": False, "reason": "ffprobe not found"}
    command = [
        ffprobe,
        "-v",
        "error",
        "-show_entries",
        "format=duration,format_name,size:stream=index,codec_type,codec_name,sample_rate,channels,width,height,r_frame_rate",
        "-of",
        "json",
        str(path),
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return {"available": True, "ok": False, "error": result.stderr.strip()}
    payload = json.loads(result.stdout)
    payload["available"] = True
    payload["ok"] = True
    return payload


def command_inspect(args: argparse.Namespace) -> int:
    candidates = find_candidates(read_json_source(args.artifact))
    print(json.dumps([candidate.__dict__ for candidate in candidates], ensure_ascii=False, indent=2))
    return 0 if candidates else 1


def command_download(args: argparse.Namespace) -> int:
    if args.url:
        selected = Candidate(args.url, "--url", 999)
    else:
        candidates = find_candidates(read_json_source(args.artifact))
        if not candidates:
            raise SystemExit("No URL candidate found in artifact JSON")
        selected = candidates[0]

    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(
        selected.url,
        headers={"User-Agent": "Mozilla/5.0 YouMind-VOX-Skill/1.0", "Accept": "audio/*,*/*;q=0.8"},
    )
    with urllib.request.urlopen(request, timeout=args.timeout) as response:
        content_type = response.headers.get_content_type()
        data = response.read()

    if len(data) < args.min_bytes:
        raise SystemExit(f"Downloaded asset is too small: {len(data)} bytes")
    output.write_bytes(data)
    probe = probe_media(output)
    audio_streams = [stream for stream in probe.get("streams", []) if stream.get("codec_type") == "audio"]
    if probe.get("available") and (not probe.get("ok") or not audio_streams):
        output.unlink(missing_ok=True)
        raise SystemExit("Downloaded asset is not a valid audio file")

    result = {
        "status": "downloaded",
        "source_url": selected.url,
        "source_path": selected.path,
        "source_score": selected.score,
        "content_type": content_type,
        "output": str(output),
        "bytes": len(data),
        "sha256": sha256_file(output),
        "probe": probe,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def normalize_spoken_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"^\s{0,3}(?:#{1,6}|[-*+]\s|\d+[.)]\s)", "", text, flags=re.M)
    return "".join(character for character in text if character.isalnum())


def command_verify(args: argparse.Namespace) -> int:
    script_text = Path(args.script).expanduser().read_text(encoding="utf-8")
    transcript_text = Path(args.transcript).expanduser().read_text(encoding="utf-8")
    script = normalize_spoken_text(script_text)
    transcript = normalize_spoken_text(transcript_text)
    ratio = SequenceMatcher(None, script, transcript, autojunk=False).ratio() if script and transcript else 0.0
    anchor_length = min(16, len(script))
    prefix = bool(anchor_length and script[:anchor_length] in transcript)
    suffix = bool(anchor_length and script[-anchor_length:] in transcript)
    ok = ratio >= args.threshold and prefix and suffix
    result = {
        "ok": ok,
        "similarity": round(ratio, 6),
        "threshold": args.threshold,
        "prefix_anchor_present": prefix,
        "suffix_anchor_present": suffix,
        "script_normalized_chars": len(script),
        "transcript_normalized_chars": len(transcript),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if ok else 1


def command_manifest(args: argparse.Namespace) -> int:
    script = Path(args.script).expanduser().resolve()
    audio = Path(args.audio).expanduser().resolve()
    video = Path(args.video).expanduser().resolve() if args.video else None
    if not script.is_file() or not audio.is_file():
        raise SystemExit("Both --script and --audio must exist")

    payload: dict[str, Any] = {
        "script": {"status": "ready", "path": str(script), "sha256": sha256_file(script)},
        "youmind_document": {
            "status": "verified" if args.document_id and args.document_content_verified else ("bound_unverified" if args.document_id else "unbound"),
            "board_id": args.board_id,
            "document_id": args.document_id,
            "chat_id": args.chat_id,
        },
        "youmind_audio": {
            "status": "downloaded_verified" if args.audio_metadata_confirmed else "downloaded_unverified_metadata",
            "voice_name": args.voice_name,
            "generation_mode": args.read_mode,
            "path": str(audio),
            "sha256": sha256_file(audio),
            "probe": probe_media(audio),
        },
        "video": {
            "status": ("previewed" if args.video_previewed else "rendered_unpreviewed") if video and video.is_file() else "not_rendered",
            "path": str(video) if video else None,
            "sha256": sha256_file(video) if video and video.is_file() else None,
            "probe": probe_media(video) if video and video.is_file() else None,
        },
    }
    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "written", "output": str(output)}, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser("inspect", help="List downloadable URL candidates from artifact JSON")
    inspect_parser.add_argument("--artifact", required=True, help="JSON path or - for stdin")
    inspect_parser.set_defaults(func=command_inspect)

    download_parser = subparsers.add_parser("download", help="Download and probe the best audio candidate")
    source = download_parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--artifact", help="JSON path or - for stdin")
    source.add_argument("--url", help="Direct audio URL")
    download_parser.add_argument("--output", required=True)
    download_parser.add_argument("--timeout", type=float, default=120.0)
    download_parser.add_argument("--min-bytes", type=int, default=1024)
    download_parser.set_defaults(func=command_download)

    verify_parser = subparsers.add_parser("verify", help="Compare an ASR transcript with the frozen voiceover")
    verify_parser.add_argument("--script", required=True)
    verify_parser.add_argument("--transcript", required=True)
    verify_parser.add_argument("--threshold", type=float, default=0.95)
    verify_parser.set_defaults(func=command_verify)

    manifest_parser = subparsers.add_parser("manifest", help="Write conservative local/YouMind/video state")
    manifest_parser.add_argument("--script", required=True)
    manifest_parser.add_argument("--audio", required=True)
    manifest_parser.add_argument("--video")
    manifest_parser.add_argument("--board-id")
    manifest_parser.add_argument("--document-id")
    manifest_parser.add_argument("--chat-id")
    manifest_parser.add_argument("--document-content-verified", action="store_true")
    manifest_parser.add_argument("--audio-metadata-confirmed", action="store_true")
    manifest_parser.add_argument("--video-previewed", action="store_true")
    manifest_parser.add_argument("--voice-name", default="晓曼")
    manifest_parser.add_argument("--read-mode", default="原文朗读")
    manifest_parser.add_argument("--output", required=True)
    manifest_parser.set_defaults(func=command_manifest)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
