# Clutched

Exam-focused learning platform and CLI toolkit for turning course PDFs into structured study packs.

## Quick Start

### Python CLI (`uv`)

```bash
uv run clutched doctor
uv run clutched spec
uv run clutched validate spec/sample_lesson.json
```

### Automated API Pipeline

```bash
uv run clutched skeleton --course data-mining --dry-run
uv run clutched skeleton --course data-mining
uv run clutched expand --course data-mining --limit 2
uv run clutched pack --course data-mining --with-connections
```

### No-Key Web Chat Pipeline

```bash
uv run clutched prompt --course data-mining
uv run clutched import --course data-mining --lesson <lesson-id> --clipboard
uv run clutched pack --course data-mining
```

### Web App

```bash
cd web && npm run dev
```

See `spec/README.md` for schema details, prompt templates, and both workflows.