# Mandatory layered-cartoon production standard

Apply this standard to every video made with this skill unless the user explicitly requests a different visual production method. Treat each section as a delivery gate, not an optional style suggestion.

## 1. Lock shots before generating visuals

Use the verified晓曼 narration as the master clock. Split it into 4–7 narrative shots for a 30–90 second video. Define for every shot:

- narrative purpose;
- start/end time;
- main subject;
- subject orientation and gaze;
- camera scale: wide, medium, or close;
- required foreground occlusion;
- spoken sentence and subtitle range.

Do not generate character assets before the shot list fixes size, direction, and role. Do not change shot duration independently of the downloaded narration.

## 2. Build at least four independent depth layers per shot

Create a layer manifest for every shot with these required groups:

| Layer | Required content | Motion rule |
| --- | --- | --- |
| background | Environment plate, architecture, landscape, paper texture | Slowest; about 1% push or restrained drift |
| rear | Distant characters, attendants, secondary architecture | Small movement; lower contrast or opacity |
| subject | Main character or main narrative object | Largest size; strongest entrance and emphasis |
| foreground | Nearby characters, paper scraps, tape, props, partial occluders | Faster local motion; create depth through overlap |

Keep principal characters as independent transparent PNG files. Never flatten the background, subject, and foreground into one image. A shot may contain more than four files, but it must preserve all four depth functions.

Use this canonical manifest shape:

```json
{
  "shots": [
    {
      "id": "01-hook",
      "start": 0.0,
      "end": 7.8,
      "staticLayout": "checks/layout-01-hook.png",
      "layers": [
        {"id": "bg", "src": "public/assets/plates/01-hook-bg.png", "depth": "background", "z": 0, "animated": false},
        {"id": "rear", "src": "public/assets/layers/rear.png", "depth": "rear", "z": 10, "animated": true, "role": "tertiary", "delay": 34, "sfx": "tick"},
        {"id": "hero", "src": "public/assets/layers/hero.png", "depth": "subject", "z": 30, "animated": true, "role": "primary", "delay": 4, "sfx": "impact"},
        {"id": "front", "src": "public/assets/layers/front.png", "depth": "foreground", "z": 40, "animated": true, "role": "secondary", "delay": 18, "sfx": "whoosh"}
      ]
    }
  ]
}
```

## 3. Generate background plates without principal characters

Generate each background plate separately with image2/gpt-image-2. Include only the environment, texture, architecture, landscape, lighting, and non-critical decorative elements.

Exclude principal people and movable narrative objects. Once a person is painted into the plate, reject the plate instead of trying to animate around it.

Store plates under:

```text
public/assets/plates/<shot-id>-bg.png
```

## 4. Generate characters for clean extraction

Generate each character or a regular character sheet on a pure green background. Require:

- correct clothing, period, props, and role;
- explicit left/right/front orientation;
- complete head, hands, feet, and held objects;
- white paper-cut outline when the collage style needs it;
- no cast shadow on the green background;
- no environment, other characters, watermark, or unintended text;
- enough empty border for later movement and cropping.

Prefer one character per image. Use a sheet only when every cell has equal dimensions, clear separation, and a declared row/column grid.

Store unprocessed files under `public/assets/source/` or `public/assets/source-sheets/`. Preserve them for provenance.

## 5. Convert to transparent layers and validate alpha

Use the bundled helper with the system Python image runtime:

```bash
LAYER_TOOL=/Users/xdf/.codex/skills/youmind-vox-video/scripts/layer_assets.py

/usr/bin/python3 "$LAYER_TOOL" chroma-key \
  --input public/assets/source/character-green.png \
  --output public/assets/layers/character.png \
  --key '#00ff00' \
  --padding 32
```

For a regular sheet:

```bash
/usr/bin/python3 "$LAYER_TOOL" split-grid \
  --input public/assets/source-sheets/characters-green.png \
  --output-dir public/assets/layers \
  --prefix character \
  --rows 2 \
  --cols 3 \
  --key '#00ff00' \
  --padding 24
```

Validate every exported character layer:

```bash
/usr/bin/python3 "$LAYER_TOOL" check \
  public/assets/layers/*.png \
  --report checks/layer-assets-report.json
```

Require RGBA output, meaningful transparent area, visible subject content, and clear padding around all visible pixels. Reject cropped heads/hands/feet, green spill, accidental holes, opaque rectangular backgrounds, and layers touching the canvas edge.

After static layout frames exist, validate the shot manifest and evidence paths:

```bash
/usr/bin/python3 "$LAYER_TOOL" check-manifest \
  --manifest storyboard-layers.json \
  --project "$PWD" \
  --report checks/layer-manifest-report.json
```

## 6. Finish static composition before animation

Place all layers as still images first. Render one static layout frame per shot under `checks/layout-<shot-id>.png`. Review it before writing entrance or camera animation.

Require:

1. the primary subject to be the largest and clearest element;
2. secondary and rear figures to have visibly different scale;
3. feet and objects to share a believable ground plane;
4. no face, hand, prop, or key label to be hidden accidentally;
5. foreground overlap to create depth without covering the story;
6. subtitle-safe space to remain clear.

Use narrative importance, not equal spacing. As a starting range for `1080x1920`:

- primary subject: about 45–60% of frame width;
- secondary figure: about 22–35%;
- tertiary/rear figure: about 12–22%.

Adjust by shot scale, but preserve a clear hierarchy.

## 7. Assign role-based motion

Classify every animated character as `primary`, `secondary`, or `tertiary`. Start from this motion vocabulary:

```tsx
const roleMotion = {
  primary:   {distance: 78, rise: 55, startScale: 0.86},
  secondary: {distance: 58, rise: 38, startScale: 0.90},
  tertiary:  {distance: 38, rise: 22, startScale: 0.95},
};
```

Keep the role differences visible even when adapting values to a new resolution. Stagger entrances instead of revealing everyone simultaneously:

```tsx
{src: "primary.png", delay: 4, role: "primary"}
{src: "secondary.png", delay: 18, role: "secondary"}
{src: "tertiary.png", delay: 34, role: "tertiary"}
```

Let the primary establish the shot, let secondary layers add context, then let tertiary layers complete the group. Add only subtle idle drift after arrival.

## 8. Enforce z-order and paper depth

Use this base stack:

```text
background plate
rear characters/architecture
middle characters
primary subject
foreground characters/props
subtitles and accessibility labels
```

Assign explicit `zIndex` values; do not rely on incidental JSX order. Preserve white paper-cut edging and a deeper shadow where appropriate:

```tsx
filter: `
  drop-shadow(4px 0 #f5eedc)
  drop-shadow(-4px 0 #f5eedc)
  drop-shadow(0 4px #f5eedc)
  drop-shadow(0 18px 9px rgba(20,15,12,.32))
`
```

Use foreground occlusion as the main depth cue. Do not substitute excessive 3D rotation or random scale animation.

## 9. Map audio cues to layer roles

Keep four audio functions separate:

1. downloaded晓曼 narration: master timeline;
2. background music: continuous and ducked under speech;
3. scene transition cues: impact/riser only at meaningful changes;
4. layer entrance cues: `primary → impact`, `secondary → whoosh`, `tertiary → tick/pop`.

Align every cue to the actual entrance frame. Avoid adding an effect to every movement.

## 10. Required evidence before final render

Do not render the delivery MP4 until all of these exist:

- shot list with timings bound to the narration;
- four-layer manifest for every shot;
- no-person background plates;
- original green-screen character assets;
- extracted RGBA character layers;
- passing `checks/layer-assets-report.json`;
- reviewed static layout frame for every shot;
- explicit role and z-index data in the Remotion scene model.

After render, check representative opening/middle/ending frames plus every scene transition. Verify layer hierarchy, delayed entrances, foreground occlusion, subtitle safety, audio sync, and media streams.
