---
name: youmind-vox-video
description: Create short VOX-style layered-cartoon videos through a script-first workflow that mirrors the exact voiceover into the YouMind Chaos Board, generates a verbatim 原文朗读 audio with the 晓曼 voice, downloads and verifies it locally, then enforces a four-depth-layer image2/Remotion production method with green-screen character extraction, static-layout approval, role-based staggered motion, explicit occlusion, and final media QA. Use for VOX 视频、分层卡通视频、纸片拼贴动画、口播视频、先写口播稿、YouMind 原文朗读、晓曼配音、数据解说短片、微课短视频，或“按之前这种视频再做一条”。
---

# YouMind VOX Video

Create the narration before any storyboard or animation. Keep one canonical script across the local file, YouMind document, generated voice, subtitles, and final video.

## Required dependencies

- Read and follow `/Users/xdf/.agents/skills/youmind/SKILL.md` before any YouMind operation. Use its API commands for business operations; use a browser only to refresh authentication.
- For a Remotion/React build that edits multiple TSX/JSX components, read and apply `/Users/xdf/.codex/plugins/cache/openai-curated/vercel/ed8ce2ea/skills/react-best-practices/SKILL.md` before finalizing the code.
- Read [youmind-prompts.md](references/youmind-prompts.md) before creating the document or audio.
- Read [layered-cartoon-standard.md](references/layered-cartoon-standard.md) completely before generating any visual asset. Treat it as the mandatory production standard.
- Read [vox-style.md](references/vox-style.md) for editorial story and palette guidance only; when it conflicts with the layered-cartoon standard, follow the layered-cartoon standard.

## Non-negotiable contract

1. Write `voiceover.md` first. Keep it to spoken words only; do not put production notes inside the narration.
2. Treat `voiceover.md` as the source of truth. Do not silently improve it after YouMind audio generation. If the wording changes, update the document and regenerate the audio.
3. Default to the existing board whose name is exactly `Chaos`. Do not create a substitute board unless the user explicitly asks.
4. Create a YouMind document containing the same narration, then generate `原文朗读` with voice `晓曼`. Reject summaries, podcast rewrites, added greetings, conclusions, or speaker dialogue.
5. Download the YouMind audio locally before building the video. Treat the downloaded audio duration as the master clock.
6. Generate visual assets with image2/gpt-image-2 by default. Ask image2 to render any words that belong inside an image; reserve local text rendering for synchronized subtitles, time-varying labels, and accessibility.
7. Keep local, YouMind-created, downloaded, rendered, previewed, and shared states distinct.
8. Enforce the attachment-derived layered-cartoon method: four depth functions per shot, no-person background plates, independently extracted RGBA characters, static layout before animation, role-based staggered motion, explicit z-order, foreground occlusion, and role-mapped sound cues. Do not replace it with full-frame slideshow images or flattened scene art.

## Workflow

### 1. Create the local narration package

Create a project folder with this minimum structure:

```text
project/
  voiceover.md
  storyboard.md
  youmind/
  audio/
  public/assets/plates/
  public/assets/source/
  public/assets/source-sheets/
  public/assets/layers/
  src/
  checks/
  out/
```

Write a 30–90 second script unless the user specifies another duration. Prefer one claim, a clear hook, 4–7 beats, and a closing takeaway. For data claims, record the source and cutoff in `storyboard.md`; do not read an unverified number aloud.

Freeze the script before YouMind generation:

```bash
shasum -a 256 /absolute/path/to/project/voiceover.md
```

### 2. Verify YouMind access and resolve Chaos

Use the installed YouMind runtime:

```bash
YM=/Users/xdf/.agents/skills/youmind
YM_PY="$YM/.venv/bin/python"
[ -x "$YM_PY" ] || YM_PY=/opt/homebrew/bin/python3
"$YM_PY" "$YM/scripts/run.py" auth_manager.py status
"$YM_PY" "$YM/scripts/run.py" board_manager.py list
"$YM_PY" "$YM/scripts/run.py" board_manager.py find --query "Chaos"
```

Treat `board_manager.py list` as the real auth gate. If it returns `401`, run `auth_manager.py setup`, complete login, and repeat the list call. Do not continue from a merely positive status/validate message when the Board API still fails.

Select only the exact `Chaos` match and record its board ID. If it is absent or ambiguous, stop and ask the user which existing board to use.

### 3. Create and verify the matching document

Use the document prompt in [youmind-prompts.md](references/youmind-prompts.md) with the exact `voiceover.md` body. Create it inside `Chaos` through YouMind chat/write and capture the chat ID, page/document ID, title, and board ID.

```bash
"$YM_PY" "$YM/scripts/run.py" chat_manager.py create \
  --board-id <chaos-board-id> \
  --message '<document prompt from references/youmind-prompts.md>'
```

If the streamed create response does not expose the chat ID cleanly, call `chat_manager.py history --board-id <chaos-board-id>` and bind the newest chat whose title/time matches this request. Do not guess a UUID from unrelated fields.

Extract the created document with raw content:

```bash
"$YM_PY" "$YM/scripts/run.py" artifact_manager.py extract --chat-id <chat-id> --include-raw-content
```

Read back the document body and compare it with `voiceover.md`. Ignore only formatting serialization and whitespace. Correct the YouMind document before audio generation if any spoken word, number, English term, or order changed.

### 4. Generate the晓曼原文朗读

Continue the same chat so the created document remains the explicit source:

```bash
"$YM_PY" "$YM/scripts/run.py" chat_manager.py send \
  --board-id <chaos-board-id> \
  --chat-id <chat-id> \
  --message '<audio prompt from references/youmind-prompts.md>'
```

Poll chat detail until the audio tool is `success`; do not treat a queued/generating response as a finished asset. Confirm all three properties from the result or returned metadata:

- mode: `原文朗读`
- voice: `晓曼`
- source: the created narration document

If any property is missing or another voice/mode appears, regenerate instead of accepting it by inference.

### 5. Download and validate the audio

Save the final chat-detail or artifact JSON under `youmind/`, then inspect and download the best audio URL:

```bash
VOX_SKILL=/Users/xdf/.codex/skills/youmind-vox-video
"$YM_PY" "$VOX_SKILL/scripts/youmind_audio_asset.py" inspect \
  --artifact /absolute/path/to/project/youmind/audio-artifact.json

"$YM_PY" "$VOX_SKILL/scripts/youmind_audio_asset.py" download \
  --url '<confirmed audio playUrl from inspect>' \
  --output /absolute/path/to/project/audio/narration.mp3
```

Run an ASR transcript when available and compare it with the frozen script:

```bash
"$YM_PY" "$VOX_SKILL/scripts/youmind_audio_asset.py" verify \
  --script /absolute/path/to/project/voiceover.md \
  --transcript /absolute/path/to/project/audio/transcript.txt
```

Treat the similarity result as an initial gate, not proof of word-for-word identity. Require an audio stream, non-zero duration, audible beginning/end, correct first and last sentence, correct figures/English terms, and no inserted host copy. Regenerate content errors in YouMind; do not hide them with subtitle edits.

### 6. Build with the mandatory layered-cartoon method

Probe the narration first, then derive scene boundaries and total frames from its real duration. Build with Remotion/React by default unless the existing project already uses another stack. Follow [layered-cartoon-standard.md](references/layered-cartoon-standard.md) as a sequence of hard gates:

1. **Lock shots:** bind 4–7 shots to actual narration timings; record purpose, scale, orientation, and foreground overlap in `storyboard.md`.
2. **Declare four depth functions:** create a background, rear, subject, and foreground entry for every shot. Permit multiple files per function, but never omit or flatten a function.
3. **Generate plates and characters separately:** generate no-person background plates with image2; generate complete characters on pure green with explicit orientation and safe padding. Preserve the green originals.
4. **Extract and validate layers:** convert characters to transparent PNG files with `scripts/layer_assets.py`; require the alpha report to pass before composition.
5. **Approve static composition:** place all layers without animation, render `checks/layout-<shot-id>.png`, and review hierarchy, ground line, crop, occlusion, and subtitle-safe space.
6. **Validate the manifest:** run `layer_assets.py check-manifest` and require `checks/layer-manifest-report.json` to pass before adding animation.
7. **Add differentiated motion:** classify characters as `primary`, `secondary`, or `tertiary`; use visibly different distance/rise/scale values and stagger their entrance frames.
8. **Enforce depth:** assign explicit z-index values, preserve paper-cut edging/shadows, and use foreground overlap rather than excessive 3D effects.
9. **Map sound to roles:** use impact for primary entrances, whoosh for secondary, tick/pop for tertiary, while ducking music beneath the晓曼 narration.

Use the narration as the timing spine. Default to `1080x1920`, `9:16`, `30fps` for a new short-video project; preserve an explicitly requested or existing project format. Derive subtitles from the frozen script, and never rewrite them to conceal voice/script drift. Preserve exact claim sources and data cutoffs in `storyboard.md` even when they are not spoken.

### 7. Verify and hand off

Before declaring completion:

- Run typecheck/build and render the final MP4.
- Confirm every shot has all four required depth functions in the scene data.
- Require both `checks/layer-assets-report.json` and `checks/layer-manifest-report.json` to pass, then visually inspect every `checks/layout-<shot-id>.png` before accepting animation.
- Confirm primary, secondary, and tertiary layers have different entrance motion and do not appear simultaneously.
- Confirm explicit z-order, foreground occlusion, white paper depth, and role-mapped sound cues in representative frames.
- Confirm codec, frame size, frame rate, duration, and an AAC audio stream with `ffprobe`.
- Check black frames, sustained silence, clipping, subtitle safe zones, image crops, and a contact sheet of representative frames.
- Preview the final video visually; technical success alone is insufficient.
- Create a conservative provenance manifest:

```bash
"$YM_PY" "$VOX_SKILL/scripts/youmind_audio_asset.py" manifest \
  --script /absolute/path/to/project/voiceover.md \
  --audio /absolute/path/to/project/audio/narration.mp3 \
  --video /absolute/path/to/project/out/final.mp4 \
  --board-id <chaos-board-id> \
  --document-id <document-id> \
  --chat-id <chat-id> \
  --voice-name 晓曼 \
  --read-mode 原文朗读 \
  --document-content-verified \
  --audio-metadata-confirmed \
  --video-previewed \
  --output /absolute/path/to/project/provenance.json
```

Report the exact local paths, YouMind IDs, voice/mode, audio duration, final dimensions/duration, and whether the result is only local, previewed, uploaded, or shared.

## Failure handling

- On YouMind `401`, repair auth; do not switch to browser-driven Board operations.
- If audio generation succeeds but no URL is exposed, fetch chat detail and the generated file/document again; inspect `playUrl`, `file.url`, `storageUrl`, and generated-media fields.
- If the generated audio does not match the script, regenerate from the corrected document. Do not proceed to video.
- If image2 misspells critical in-image text, regenerate the asset. Do not patch the image text locally unless the user explicitly requests that exception.
- If a shot lacks background/rear/subject/foreground separation, stop before render and rebuild the assets. Do not substitute a single full-frame illustration.
- If a character layer has no alpha, touches the canvas edge, contains green spill, or crops the body/prop, regenerate or re-extract it before composition.
- If the static layout has not been reviewed, do not proceed to entrance animation.
- Do not claim the video is done when only the script, document, or audio exists.
