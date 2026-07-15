# YouMind prompts

Use these prompts as low-freedom contracts. Replace placeholders and append the exact narration without editing it.

## Create the narration document

```text
请调用 Write，在当前 Chaos Board 中创建文档《<TITLE>｜口播稿》。

硬性要求：
1. 文档正文只能包含下方“口播正文”的原文；
2. 逐字保留中文、英文、数字、标点和段落顺序；
3. 不改写、不润色、不摘要，不增加标题、小标题、序号、导语、结语或说明；
4. 创建完成后返回 page/document id，并回显正文用于核对。

口播正文：
---BEGIN VOICEOVER---
<EXACT CONTENT OF voiceover.md>
---END VOICEOVER---
```

The delimiter lines are instructions, not document content. Verify that they did not enter the document.

## Generate the audio

```text
请以刚创建的《<TITLE>｜口播稿》文档为唯一来源，调用音频生成工具生成朗读音频。

硬性要求：
1. 生成模式选择“原文朗读”，不要摘要、播客、对谈或二次创作；
2. 声音选择“晓曼”；
3. 从正文第一个字读到最后一个字，逐字朗读；
4. 不添加问候、节目名、主播介绍、转场、解释、结语或背景对白；
5. 不改写数字、英文词、专有名词和句子顺序；
6. 完成后明确返回：生成状态、声音名、模式、来源文档 id、音频/文件 id、时长和可下载地址。
```

## Readback when metadata is incomplete

```text
请检查刚生成的音频产物并只返回以下字段，不要重新生成：
- status
- voice_name
- generation_mode
- source_document_id
- audio_or_file_id
- duration_ms
- play_url_or_download_url
如果某字段无法从产物元数据确认，请写 null，不要根据我的提示词推断。
```

Do not accept the user's requested voice name merely echoed from the prompt as proof. Prefer generated-file metadata or a concrete artifact field.

