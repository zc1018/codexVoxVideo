#!/usr/bin/env python3
"""Prepare and validate transparent character layers for VOX collage videos."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple


def load_dependencies():
    try:
        import numpy as np
        from PIL import Image
    except ImportError as exc:
        raise SystemExit(
            "Pillow and NumPy are required. On this Mac use /usr/bin/python3, "
            "which provides both dependencies."
        ) from exc
    return np, Image


def parse_color(value: str) -> Tuple[int, int, int]:
    match = re.fullmatch(r"#?([0-9a-fA-F]{6})", value.strip())
    if not match:
        raise argparse.ArgumentTypeError("color must be a six-digit hex value such as #00ff00")
    raw = match.group(1)
    return int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)


def ensure_output(path: Path, force: bool) -> None:
    if path.exists() and not force:
        raise SystemExit(f"Output already exists: {path} (use --force to overwrite)")
    path.parent.mkdir(parents=True, exist_ok=True)


def trim_transparent(image, padding: int):
    _, Image = load_dependencies()
    alpha = image.getchannel("A")
    bbox = alpha.getbbox()
    if bbox is None:
        raise SystemExit("No visible foreground remains after chroma-key removal")
    cropped = image.crop(bbox)
    if padding <= 0:
        return cropped
    canvas = Image.new("RGBA", (cropped.width + padding * 2, cropped.height + padding * 2), (0, 0, 0, 0))
    canvas.alpha_composite(cropped, (padding, padding))
    return canvas


def chroma_key_image(
    image,
    key: Tuple[int, int, int],
    transparent_threshold: float,
    opaque_threshold: float,
    despill: bool,
    padding: int,
):
    np, Image = load_dependencies()
    if transparent_threshold < 0 or opaque_threshold <= transparent_threshold:
        raise SystemExit("Require 0 <= transparent threshold < opaque threshold")

    rgba = image.convert("RGBA")
    array = np.asarray(rgba).astype(np.float32)
    rgb = array[..., :3]
    key_array = np.array(key, dtype=np.float32)
    distance = np.linalg.norm(rgb - key_array, axis=2)
    matte = np.clip(
        (distance - float(transparent_threshold)) / float(opaque_threshold - transparent_threshold),
        0.0,
        1.0,
    )
    array[..., 3] = np.rint(array[..., 3] * matte)

    if despill:
        spill_channel = int(np.argmax(key_array))
        other_channels = [index for index in range(3) if index != spill_channel]
        edge = matte < 0.999
        anchor = np.max(rgb[..., other_channels], axis=2) + 12.0
        rgb[..., spill_channel] = np.where(edge, np.minimum(rgb[..., spill_channel], anchor), rgb[..., spill_channel])

    invisible = array[..., 3] <= 1
    array[invisible, :3] = 0
    array[..., 3] = np.where(invisible, 0, array[..., 3])
    output = Image.fromarray(np.clip(array, 0, 255).astype(np.uint8))
    return trim_transparent(output, padding)


def validate_layer(path: Path, edge_margin: int = 4) -> Dict[str, Any]:
    np, Image = load_dependencies()
    original = Image.open(path)
    has_alpha = "A" in original.getbands()
    image = original.convert("RGBA")
    alpha = np.asarray(image.getchannel("A"))
    visible = alpha > 8
    total = int(alpha.size)
    visible_count = int(visible.sum())
    transparent_count = int((alpha == 0).sum())
    partial_count = int(((alpha > 0) & (alpha < 255)).sum())

    bbox = None
    touches_edge = True
    if visible_count:
        ys, xs = np.where(visible)
        left, top, right, bottom = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
        bbox = [left, top, right + 1, bottom + 1]
        touches_edge = (
            left <= edge_margin
            or top <= edge_margin
            or right >= image.width - 1 - edge_margin
            or bottom >= image.height - 1 - edge_margin
        )

    visible_ratio = visible_count / total if total else 0.0
    transparent_ratio = transparent_count / total if total else 0.0
    partial_ratio = partial_count / total if total else 0.0
    issues: List[str] = []
    if not has_alpha:
        issues.append("missing alpha channel")
    if visible_ratio < 0.005:
        issues.append("foreground is empty or too small")
    if visible_ratio > 0.95:
        issues.append("foreground fills almost the entire canvas")
    if transparent_ratio < 0.05:
        issues.append("insufficient transparent background")
    if touches_edge:
        issues.append("visible pixels touch the canvas edge")

    return {
        "path": str(path.resolve()),
        "ok": not issues,
        "width": image.width,
        "height": image.height,
        "mode": original.mode,
        "bbox": bbox,
        "visible_ratio": round(visible_ratio, 6),
        "transparent_ratio": round(transparent_ratio, 6),
        "partial_alpha_ratio": round(partial_ratio, 6),
        "touches_edge": touches_edge,
        "issues": issues,
    }


def save_report(results: Sequence[Dict[str, Any]], report_path: str | None) -> None:
    payload = {"ok": all(item["ok"] for item in results), "layers": list(results)}
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if report_path:
        output = Path(report_path).expanduser().resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
    print(text, end="")


def command_chroma_key(args: argparse.Namespace) -> int:
    _, Image = load_dependencies()
    source = Path(args.input).expanduser().resolve()
    output = Path(args.output).expanduser().resolve()
    if not source.is_file():
        raise SystemExit(f"Input not found: {source}")
    ensure_output(output, args.force)
    image = Image.open(source)
    result = chroma_key_image(
        image,
        args.key,
        args.transparent_threshold,
        args.opaque_threshold,
        not args.no_despill,
        args.padding,
    )
    result.save(output, format="PNG")
    check = validate_layer(output, args.edge_margin)
    print(json.dumps(check, ensure_ascii=False, indent=2))
    return 0 if check["ok"] else 1


def command_split_grid(args: argparse.Namespace) -> int:
    _, Image = load_dependencies()
    source = Path(args.input).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()
    if not source.is_file():
        raise SystemExit(f"Input not found: {source}")
    if args.rows < 1 or args.cols < 1:
        raise SystemExit("--rows and --cols must be positive")
    image = Image.open(source)
    output_dir.mkdir(parents=True, exist_ok=True)
    cell_width = image.width / args.cols
    cell_height = image.height / args.rows
    results: List[Dict[str, Any]] = []
    index = 1
    for row in range(args.rows):
        for col in range(args.cols):
            box = (
                round(col * cell_width),
                round(row * cell_height),
                round((col + 1) * cell_width),
                round((row + 1) * cell_height),
            )
            cell = image.crop(box)
            layer = chroma_key_image(
                cell,
                args.key,
                args.transparent_threshold,
                args.opaque_threshold,
                not args.no_despill,
                args.padding,
            )
            output = output_dir / f"{args.prefix}-{index:02d}.png"
            ensure_output(output, args.force)
            layer.save(output, format="PNG")
            results.append(validate_layer(output, args.edge_margin))
            index += 1
    save_report(results, args.report)
    return 0 if all(item["ok"] for item in results) else 1


def command_check(args: argparse.Namespace) -> int:
    paths = [Path(value).expanduser().resolve() for value in args.inputs]
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise SystemExit("Missing input files: " + ", ".join(missing))
    results = [validate_layer(path, args.edge_margin) for path in paths]
    save_report(results, args.report)
    return 0 if all(item["ok"] for item in results) else 1


def command_check_manifest(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest).expanduser().resolve()
    if not manifest_path.is_file():
        raise SystemExit(f"Manifest not found: {manifest_path}")
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    shots = payload.get("shots") if isinstance(payload, dict) else None
    if not isinstance(shots, list) or not shots:
        raise SystemExit("Manifest must contain a non-empty shots array")

    project = Path(args.project).expanduser().resolve() if args.project else None
    required_depths = {"background", "rear", "subject", "foreground"}
    valid_roles = {"primary", "secondary", "tertiary"}
    expected_sfx = {"primary": "impact", "secondary": "whoosh", "tertiary": "tick"}
    shot_results: List[Dict[str, Any]] = []

    for shot_index, shot in enumerate(shots):
        issues: List[str] = []
        shot_id = str(shot.get("id") or f"index-{shot_index}") if isinstance(shot, dict) else f"index-{shot_index}"
        if not isinstance(shot, dict):
            shot_results.append({"id": shot_id, "ok": False, "issues": ["shot must be an object"]})
            continue

        start, end = shot.get("start"), shot.get("end")
        if not isinstance(start, (int, float)) or not isinstance(end, (int, float)) or start >= end:
            issues.append("shot requires numeric start < end")
        layers = shot.get("layers")
        if not isinstance(layers, list) or not layers:
            issues.append("shot requires a non-empty layers array")
            layers = []

        depths = {layer.get("depth") for layer in layers if isinstance(layer, dict)}
        missing_depths = sorted(required_depths - depths)
        if missing_depths:
            issues.append("missing depth functions: " + ", ".join(missing_depths))

        primary_subject = False
        delays: List[float] = []
        for layer_index, layer in enumerate(layers):
            label = f"layer[{layer_index}]"
            if not isinstance(layer, dict):
                issues.append(f"{label} must be an object")
                continue
            for field in ("id", "src", "depth", "z"):
                if field not in layer:
                    issues.append(f"{label} missing {field}")
            depth = layer.get("depth")
            if depth not in required_depths:
                issues.append(f"{label} has invalid depth {depth!r}")
            if not isinstance(layer.get("z"), (int, float)):
                issues.append(f"{label} requires numeric z")

            src = layer.get("src")
            if project and isinstance(src, str) and not (project / src).is_file():
                issues.append(f"{label} source not found: {src}")

            animated = bool(layer.get("animated", depth != "background"))
            if animated:
                role = layer.get("role")
                delay = layer.get("delay")
                sfx = layer.get("sfx")
                if role not in valid_roles:
                    issues.append(f"{label} requires role primary/secondary/tertiary")
                if not isinstance(delay, (int, float)):
                    issues.append(f"{label} requires numeric delay")
                else:
                    delays.append(float(delay))
                if role in expected_sfx:
                    allowed_sfx = {expected_sfx[role]}
                    if role == "tertiary":
                        allowed_sfx.add("pop")
                    if sfx not in allowed_sfx:
                        issues.append(f"{label} role {role} requires sfx {sorted(allowed_sfx)}")
                if depth == "subject" and role == "primary":
                    primary_subject = True

        if not primary_subject:
            issues.append("subject depth requires an animated primary layer")
        if len(delays) >= 2 and len(set(delays)) < 2:
            issues.append("animated layer entrances are not staggered")

        layout = shot.get("staticLayout")
        if not isinstance(layout, str) or not layout:
            issues.append("shot requires staticLayout evidence path")
        elif project and not (project / layout).is_file():
            issues.append(f"static layout evidence not found: {layout}")

        shot_results.append({"id": shot_id, "ok": not issues, "issues": issues})

    report = {"ok": all(item["ok"] for item in shot_results), "shots": shot_results}
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        output = Path(args.report).expanduser().resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0 if report["ok"] else 1


def add_chroma_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--key", type=parse_color, default=parse_color("#00ff00"))
    parser.add_argument("--transparent-threshold", type=float, default=70.0)
    parser.add_argument("--opaque-threshold", type=float, default=155.0)
    parser.add_argument("--padding", type=int, default=32)
    parser.add_argument("--edge-margin", type=int, default=4)
    parser.add_argument("--no-despill", action="store_true")
    parser.add_argument("--force", action="store_true")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    chroma = subparsers.add_parser("chroma-key", help="Convert one green-screen asset to a trimmed RGBA PNG")
    chroma.add_argument("--input", required=True)
    chroma.add_argument("--output", required=True)
    add_chroma_options(chroma)
    chroma.set_defaults(func=command_chroma_key)

    split = subparsers.add_parser("split-grid", help="Split a regular green-screen sheet into RGBA PNG layers")
    split.add_argument("--input", required=True)
    split.add_argument("--output-dir", required=True)
    split.add_argument("--prefix", required=True)
    split.add_argument("--rows", type=int, required=True)
    split.add_argument("--cols", type=int, required=True)
    split.add_argument("--report")
    add_chroma_options(split)
    split.set_defaults(func=command_split_grid)

    check = subparsers.add_parser("check", help="Validate transparent padding and alpha coverage")
    check.add_argument("inputs", nargs="+")
    check.add_argument("--edge-margin", type=int, default=4)
    check.add_argument("--report")
    check.set_defaults(func=command_check)

    manifest = subparsers.add_parser("check-manifest", help="Validate four-depth shots, roles, z-order, stagger, and evidence")
    manifest.add_argument("--manifest", required=True)
    manifest.add_argument("--project", help="Project root used to verify src and staticLayout paths")
    manifest.add_argument("--report")
    manifest.set_defaults(func=command_check_manifest)

    return parser


def main() -> int:
    args = build_parser().parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
