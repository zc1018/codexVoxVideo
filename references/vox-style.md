# VOX-style short explainer grammar

Use an editorial explainer language without copying a publication's brand assets or exact identity.

Apply [layered-cartoon-standard.md](layered-cartoon-standard.md) as the mandatory visual-production method. Use this file only for story shape, editorial tone, palette, and pacing. Do not use a full-frame slideshow or flattened image when the mandatory standard requires independent depth layers.

## Story shape

- Default duration: 30–90 seconds.
- Use one thesis, not a roundup.
- Structure: hook/conflict → evidence or mechanism → implication → compact takeaway.
- Plan 4–7 beats. Give each beat one job and one dominant visual idea.
- For teaching videos, replace “evidence” with a learner action: hear/see → discriminate → map → verify.

## Visual system

- Prefer bold editorial collage, paper cutouts, diagrams, maps, charts, highlighted objects, and clean negative space.
- Use one focal message per shot. Avoid paragraphs and dashboard walls.
- Generate background plates and independent character/prop layers with image2/gpt-image-2. Put any text that belongs inside an illustration into the generation prompt.
- Keep subtitles as timed video overlays because they must stay synchronized and accessible.
- Use a limited palette with one accent color, strong contrast, and consistent texture.
- Preserve room for subtitles and mobile-safe crops when generating images.

## Motion

- Use slow push/pull or pan on stills, layered parallax, masked reveals, paper/card entrances, number emphasis, and restrained camera movement.
- Cut on narration beats and sound cues, not at arbitrary equal intervals.
- Keep important labels on screen long enough to read. Avoid constant motion when a number or example needs attention.
- Prefer a few clear transitions over a different effect in every scene.

## Audio

- The downloaded晓曼 narration is the master clock and remains uncut unless removing accidental leading/trailing silence.
- Keep narration intelligible above music and effects. Duck background audio during speech.
- Use sound effects to clarify events or transitions, not to decorate every cut.
- Do not time-stretch the voice to repair a storyboard that was planned before the audio existed.

## Verification targets

- Video: H.264 MP4, requested aspect ratio, stable frame rate, no black-frame run.
- Audio: AAC in final MP4, no clipping, no sustained unintended silence, voice clearly foregrounded.
- Content: first/last narration sentence present, figures and English terms match the frozen script, subtitles match what is heard.
- Visual: no critical crop, unreadable text, unwanted watermark, or misspelled image2 wording.
- Proof: contact sheet plus representative frames from the opening, middle, and ending.
