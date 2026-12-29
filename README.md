# Clutched

Exam-focused learning platform and CLI toolkit for turning course PDFs into structured study packs.

## Quick Start

### Python CLI (`uv`)

```bash
uv run clutched doctor
uv run clutched spec
uv run clutched validate spec/sample_lesson.json
uv run clutched prompt --course data-mining
uv run clutched import --course data-mining --lesson sample-01 --file spec/sample_lesson.json
```

### Web App

```bash
cd web && npm run dev
```

See `spec/README.md` for data format specifications and the no-API-key web chat workflow.
