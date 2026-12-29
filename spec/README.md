# Clutched Data Specification

This directory defines the canonical JSON format (`schema_version: "1.0"`) so any LLM can generate course content for **Clutched**.

## Files

- `course.schema.json`: Full course schema (`CoursePack`).
- `lesson.schema.json`: Single lesson schema (`LessonPayload`).
- `sample_course.json`: Valid sample course pack.
- `sample_lesson.json`: Valid sample lesson payload.
- `prompts/generate_lesson.md`: Prompt template for generating one lesson (`LessonPayload`).
- `prompts/repair_json.md`: Prompt template for repairing invalid JSON output.

## Recommended Workflow (No API Key Required)

1. Place source PDF files in `courses/<course-id>/raw/`.
2. Generate a complete prompt copied directly to your clipboard (the CLI injects the schema, sample, and lesson metadata, and slices the relevant PDF pages into `outbox/` when needed):

   ```bash
   uv run clutched prompt --course <course-id> --lesson <lesson-id>
   ```

   Without a `skeleton.json`, target a PDF and page range directly:

   ```bash
   uv run clutched prompt --course <course-id> --pdf <filename>.pdf --pages 1-15 --lesson <lesson-id>
   ```

3. Attach the PDF path printed by the CLI into your preferred LLM chat, paste the clipboard (`Ctrl + V`), and send.
4. Copy the full LLM response and run:

   ```bash
   uv run clutched import --course <course-id> --lesson <lesson-id> --clipboard
   ```

5. If validation fails, the CLI automatically copies a repair prompt back to your clipboard. Paste it into the chat, copy the fixed JSON, and rerun step 4.

## Manual Validation

Validate any JSON file directly:

```bash
uv run clutched validate <path-to-file>.json --kind auto
```
