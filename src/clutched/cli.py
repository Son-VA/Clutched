import argparse
import sys
from pathlib import Path

from clutched.commands.doctor import run_doctor
from clutched.commands.expand import run_expand
from clutched.commands.import_cmd import run_import
from clutched.commands.pack import run_pack
from clutched.commands.prompt import run_prompt
from clutched.commands.skeleton import run_skeleton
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

    skeleton_parser = subparsers.add_parser(
        "skeleton",
        help="Scan all PDFs in raw/ via Gemini API and build a cached skeleton.json outline.",
    )
    skeleton_parser.add_argument("--course", required=True, help="Course ID under courses/.")
    skeleton_parser.add_argument("--title", default=None, help="Course title override.")
    skeleton_parser.add_argument("--lang", choices=["vi", "en"], default=None, help="Output language for outline text.")
    skeleton_parser.add_argument(
        "--chunk-pages",
        type=int,
        default=20,
        help="Maximum pages per PDF chunk sent to the model (default: 20).",
    )
    skeleton_parser.add_argument(
        "--mode",
        choices=["fast", "deep"],
        default="fast",
        help="Model tier to use (default: fast).",
    )
    skeleton_parser.add_argument("--force", action="store_true", help="Ignore chunk cache and regenerate.")
    skeleton_parser.add_argument("--dry-run", action="store_true", help="Show chunk plan without calling Gemini API.")

    expand_parser = subparsers.add_parser(
        "expand",
        help="Generate cached LessonPayload JSON files from skeleton.json via Gemini API.",
    )
    expand_parser.add_argument("--course", required=True, help="Course ID under courses/.")
    expand_parser.add_argument("--lesson", default=None, help="Expand only a single lesson ID.")
    expand_parser.add_argument("--limit", type=int, default=None, help="Max pending lessons to call in this run.")
    expand_parser.add_argument(
        "--mode",
        choices=["deep", "fast"],
        default="deep",
        help="Model tier to use (default: deep).",
    )
    expand_parser.add_argument("--lang", choices=["vi", "en"], default=None, help="Override output language.")
    expand_parser.add_argument("--depth", default=None, help="Override explanation depth guidance.")
    expand_parser.add_argument("--questions", default=None, help="Override minimum question target note.")
    expand_parser.add_argument("--notes", default=None, help="Additional instructions for lessons.")
    expand_parser.add_argument("--force", action="store_true", help="Regenerate even if cached and valid.")
    expand_parser.add_argument("--strict", action="store_true", help="Treat validation warnings as failures.")
    expand_parser.add_argument("--dry-run", action="store_true", help="Show pending plan without calling Gemini API.")

    pack_parser = subparsers.add_parser(
        "pack",
        help="Assemble cached lessons into course.json, validate, and publish to web/public/courses/.",
    )
    pack_parser.add_argument("--course", required=True, help="Course ID under courses/.")
    pack_parser.add_argument("--title", default=None, help="Course title override.")
    pack_parser.add_argument("--subtitle", default=None, help="Optional course subtitle.")
    pack_parser.add_argument("--lang", choices=["vi", "en"], default=None, help="Course language override.")
    pack_parser.add_argument(
        "--with-connections",
        action="store_true",
        help="Generate or load cached cross-lesson connections via Gemini API.",
    )
    pack_parser.add_argument(
        "--force-connections",
        action="store_true",
        help="Regenerate connections even if cache/connections.json exists.",
    )
    pack_parser.add_argument(
        "--connections-mode",
        choices=["fast", "deep"],
        default="fast",
        help="Model tier for connections generation (default: fast).",
    )
    pack_parser.add_argument(
        "--require-complete",
        action="store_true",
        help="Fail if any lesson in skeleton.json is missing from cache.",
    )
    pack_parser.add_argument("--strict", action="store_true", help="Fail if validation emits warnings.")
    pack_parser.add_argument(
        "--no-publish",
        action="store_true",
        help="Write courses/<id>/course.json only without copying to web/public/courses/.",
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

    if args.command == "skeleton":
        sys.exit(
            run_skeleton(
                course_id=args.course,
                title=args.title,
                lang=args.lang,
                chunk_pages=args.chunk_pages,
                mode=args.mode,
                force=args.force,
                dry_run=args.dry_run,
            )
        )

    if args.command == "expand":
        sys.exit(
            run_expand(
                course_id=args.course,
                lesson_id=args.lesson,
                limit=args.limit,
                mode=args.mode,
                lang=args.lang,
                depth_note=args.depth,
                question_targets=args.questions,
                custom_notes=args.notes,
                force=args.force,
                strict=args.strict,
                dry_run=args.dry_run,
            )
        )

    if args.command == "pack":
        sys.exit(
            run_pack(
                course_id=args.course,
                title=args.title,
                subtitle=args.subtitle,
                lang=args.lang,
                with_connections=args.with_connections,
                force_connections=args.force_connections,
                connections_mode=args.connections_mode,
                require_complete=args.require_complete,
                strict=args.strict,
                no_publish=args.no_publish,
            )
        )


if __name__ == "__main__":
    main()