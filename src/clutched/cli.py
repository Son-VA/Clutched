import argparse
import sys
from pathlib import Path

from clutched.commands.doctor import run_doctor
from clutched.commands.import_cmd import run_import
from clutched.commands.prompt import run_prompt
from clutched.schema import SCHEMA_VERSION, export_spec_files
from clutched.validate import print_report, validate_file


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clutched",
        description="Clutched CLI: standardize study packs, validate payloads, and run content workflows.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    doctor_parser = subparsers.add_parser(
        "doctor",
        help="Check .env, spec files, and Gemini model connectivity.",
    )
    doctor_parser.add_argument(
        "--list-models",
        action="store_true",
        help="Print all Gemini models visible to the API key.",
    )
    doctor_parser.add_argument(
        "--probe",
        action="store_true",
        help="Benchmark latency and thinking tokens across fallback models too.",
    )

    subparsers.add_parser(
        "spec",
        help="Regenerate JSON schemas and sample payloads into spec/.",
    )

    validate_parser = subparsers.add_parser(
        "validate",
        help="Validate schema, ID/reference integrity, and KaTeX math balance.",
    )
    validate_parser.add_argument(
        "file",
        type=Path,
        help="Path to the JSON file to validate.",
    )
    validate_parser.add_argument(
        "--kind",
        choices=["auto", "course", "lesson", "skeleton"],
        default="auto",
        help="Payload kind to validate (default: auto-detect).",
    )
    validate_parser.add_argument(
        "--raw-dir",
        type=Path,
        default=None,
        help="Course raw/ directory containing original PDFs for page-bound checks.",
    )
    validate_parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero if any warnings are reported.",
    )

    prompt_parser = subparsers.add_parser(
        "prompt",
        help="Build a lesson prompt, copy it to clipboard, and slice the target PDF for web chat.",
    )
    prompt_parser.add_argument("--course", required=True, help="Course ID under courses/.")
    prompt_parser.add_argument("--lesson", default=None, help="Lesson ID (omit to list lessons/PDFs).")
    prompt_parser.add_argument("--pdf", default=None, help="PDF filename in raw/ when no skeleton.json exists.")
    prompt_parser.add_argument("--pages", default="all", help="Page range to slice, e.g., 1-15, 5, or all.")
    prompt_parser.add_argument("--title", default=None, help="Optional lesson title override.")
    prompt_parser.add_argument("--order", type=int, default=1, help="1-indexed lesson order (used with --pdf).")
    prompt_parser.add_argument(
        "--exam-weight",
        choices=["high", "medium", "low"],
        default="high",
        help="Exam priority (used with --pdf).",
    )
    prompt_parser.add_argument("--lang", choices=["vi", "en"], default=None, help="Output content language.")
    prompt_parser.add_argument("--depth", default=None, help="Override explanation depth guidance.")
    prompt_parser.add_argument("--questions", default=None, help="Override minimum question target note.")
    prompt_parser.add_argument("--notes", default=None, help="Additional instructions for this lesson.")
    prompt_parser.add_argument("--out", type=Path, default=None, help="Also save the generated prompt to a file.")
    prompt_parser.add_argument("--no-copy", action="store_true", help="Do not copy the prompt to clipboard.")

    import_parser = subparsers.add_parser(
        "import",
        help="Validate and import JSON from clipboard or file; copies a repair prompt on failure.",
    )
    import_parser.add_argument("--course", required=True, help="Course ID under courses/.")
    import_parser.add_argument("--lesson", default=None, help="Target lesson ID for cache/lessons/.")
    import_parser.add_argument(
        "--kind",
        choices=["auto", "lesson", "skeleton", "course"],
        default="auto",
        help="Payload kind to import (default: auto-detect).",
    )
    source_group = import_parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument("--clipboard", action="store_true", help="Read JSON input from clipboard.")
    source_group.add_argument("--file", type=Path, default=None, help="Read JSON input from a file.")
    import_parser.add_argument("--strict", action="store_true", help="Reject import if warnings are present.")
    import_parser.add_argument(
        "--no-repair-copy",
        action="store_true",
        help="Do not copy the repair prompt to clipboard on failure.",
    )

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "doctor":
        sys.exit(run_doctor(list_models=args.list_models, probe_all=args.probe))

    if args.command == "spec":
        out_dir = export_spec_files()
        print(f"OK! Exported spec v{SCHEMA_VERSION} to: {out_dir}")
        return

    if args.command == "validate":
        resolved_kind, stats, errors, warnings = validate_file(
            file_path=args.file,
            kind=args.kind,
            raw_dir=args.raw_dir,
        )
        print_report(str(args.file), resolved_kind, stats, errors, warnings)
        if errors or (args.strict and warnings):
            sys.exit(1)
        return

    if args.command == "prompt":
        sys.exit(
            run_prompt(
                course_id=args.course,
                lesson_id=args.lesson,
                pdf_file=args.pdf,
                pages_spec=args.pages,
                title=args.title,
                order=args.order,
                exam_weight=args.exam_weight,
                lang=args.lang,
                depth_note=args.depth,
                question_targets=args.questions,
                custom_notes=args.notes,
                out_path=args.out,
                no_copy=args.no_copy,
            )
        )

    if args.command == "import":
        sys.exit(
            run_import(
                course_id=args.course,
                lesson_id=args.lesson,
                kind=args.kind,
                use_clipboard=args.clipboard,
                file_path=args.file,
                strict=args.strict,
                no_repair_copy=args.no_repair_copy,
            )
        )


if __name__ == "__main__":
    main()