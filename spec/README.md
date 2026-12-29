# Clutched Data Specification

This directory defines the canonical JSON format (`schema_version: "1.0"`) so any LLM can generate course content for **Clutched**.

## Files

- `course.schema.json`: Full course schema (`CoursePack`).
- `lesson.schema.json`: Single lesson schema (`LessonPayload`).
- `sample_course.json`: Valid sample course pack.
- `sample_lesson.json`: Valid sample lesson payload.
- `prompts/generate_lesson.md`: Prompt template for generating one lesson (`LessonPayload`).
- `prompts/repair_json.md`: Prompt template for repairing invalid JSON output.
- `prompts/build_skeleton.md`: Prompt template for chunked PDF outline extraction (`clutched skeleton`).
- `prompts/build_connections.md`: Prompt template for cross-lesson connection mapping (`clutched pack --with-connections`).

## Workflow A: Web Chat (No API Key Required)

1. Place source PDF files in `courses/<course-id>/raw/`.
2. Generate a complete prompt copied directly to your clipboard:

   ```bash
   uv run clutched prompt --course <course-id> --pdf <filename>.pdf --pages 1-15 --lesson <lesson-id>
   ```

3. Attach the PDF path printed by the CLI into your preferred LLM chat, paste the clipboard (`Ctrl + V`), and send.
4. Copy the full LLM response and run:

   ```bash
   uv run clutched import --course <course-id> --lesson <lesson-id> --clipboard
   ```

5. If validation fails, paste the automatically copied repair prompt back into the chat and rerun step 4.
6. Assemble and publish to the web app:

   ```bash
   uv run clutched pack --course <course-id>
   ```

## Workflow B: Automated Pipeline (Gemini API)

1. Place source PDF files in `courses/<course-id>/raw/` and configure `GEMINI_API_KEY` in `.env`.
2. Build and review the course outline (add `--dry-run` first to inspect chunks):

   ```bash
   uv run clutched skeleton --course <course-id>
   ```

3. Expand lessons into cached JSON payloads (use `--limit` to pace free-tier quota):

   ```bash
   uv run clutched expand --course <course-id> --limit 3
   ```

4. Validate, assemble `course.json`, optionally build cross-lesson links, and publish to `web/public/courses/`:

   ```bash
   uv run clutched pack --course <course-id> --with-connections
   ```

## Manual Validation

Validate any JSON file directly:

```bash
uv run clutched validate <path-to-file>.json --kind auto
```
