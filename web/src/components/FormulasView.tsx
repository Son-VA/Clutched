import { Check, Copy, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { formatOrder } from "../lib/format";
import { lessonPath } from "../lib/router";
import type { FormulaItem, LessonPayload } from "../types/course";
import { MarkdownMath, MathBlock } from "./MarkdownMath";
import { SourceRefs } from "./SourceRefs";

interface FormulasViewProps {
    courseId: string;
    lessons: LessonPayload[];
    pdfBaseUrl: string;
}

interface EnrichedFormula extends FormulaItem {
    lessonTitle: string;
    lessonOrder: number;
}

export function FormulasView({
    courseId,
    lessons,
    pdfBaseUrl,
}: FormulasViewProps) {
    const [search, setSearch] = useState("");
    const [lessonFilter, setLessonFilter] = useState("all");
    const [copiedId, setCopiedId] = useState<string | null>(null);

    const allFormulas = useMemo<EnrichedFormula[]>(() => {
        const items: EnrichedFormula[] = [];
        for (const lesson of lessons) {
            for (const formula of lesson.formulas ?? []) {
                items.push({
                    ...formula,
                    lessonTitle: lesson.title,
                    lessonOrder: lesson.order,
                });
            }
        }
        return items;
    }, [lessons]);

    const filtered = useMemo(() => {
        const query = search.trim().toLowerCase();
        return allFormulas.filter((item) => {
            if (lessonFilter !== "all" && item.lesson_id !== lessonFilter)
                return false;
            if (!query) return true;
            return (
                item.name.toLowerCase().includes(query) ||
                item.variables_md.toLowerCase().includes(query) ||
                (item.when_to_use ?? "").toLowerCase().includes(query) ||
                item.lessonTitle.toLowerCase().includes(query)
            );
        });
    }, [allFormulas, search, lessonFilter]);

    const handleCopyLatex = async (formula: EnrichedFormula) => {
        try {
            await navigator.clipboard.writeText(formula.latex);
            setCopiedId(formula.id);
            window.setTimeout(() => {
                setCopiedId((prev) => (prev === formula.id ? null : prev));
            }, 1800);
        } catch {
            // Clipboard API may be unavailable on non-HTTPS origins
        }
    };

    return (
        <div className="content-stack">
            <header className="page-hero">
                <h1>Formula Sheet</h1>
                <p className="page-hero__sub">
                    All equations across this course ({allFormulas.length}{" "}
                    total) with variable guides and exam cues.
                </p>
            </header>

            <div className="toolbar">
                <div className="search-field">
                    <Search size={16} aria-hidden="true" />
                    <input
                        type="search"
                        placeholder="Search formula, variable, or topic..."
                        value={search}
                        onChange={(event) => setSearch(event.target.value)}
                    />
                </div>
                <select
                    className="select"
                    value={lessonFilter}
                    onChange={(event) => setLessonFilter(event.target.value)}
                    aria-label="Filter by lesson"
                >
                    <option value="all">All lessons</option>
                    {lessons
                        .filter((lesson) => (lesson.formulas?.length ?? 0) > 0)
                        .map((lesson) => (
                            <option key={lesson.id} value={lesson.id}>
                                {formatOrder(lesson.order)} · {lesson.title}
                            </option>
                        ))}
                </select>
            </div>

            {filtered.length === 0 ? (
                <div className="card empty-inline">
                    No formulas match your filter.
                </div>
            ) : (
                <div className="formula-grid">
                    {filtered.map((formula) => (
                        <article key={formula.id} className="card formula-card">
                            <div className="formula-card__head">
                                <div>
                                    <h2 className="formula-card__name">
                                        {formula.name}
                                    </h2>
                                    <a
                                        href={lessonPath(
                                            courseId,
                                            formula.lesson_id,
                                        )}
                                        className="lesson-chip"
                                    >
                                        {formatOrder(formula.lessonOrder)} ·{" "}
                                        {formula.lessonTitle}
                                    </a>
                                </div>
                                <button
                                    type="button"
                                    className="btn-ghost btn-sm"
                                    onClick={() =>
                                        void handleCopyLatex(formula)
                                    }
                                    aria-label={`Copy LaTeX for ${formula.name}`}
                                >
                                    {copiedId === formula.id ? (
                                        <>
                                            <Check
                                                size={14}
                                                aria-hidden="true"
                                            />
                                            Copied
                                        </>
                                    ) : (
                                        <>
                                            <Copy
                                                size={14}
                                                aria-hidden="true"
                                            />
                                            LaTeX
                                        </>
                                    )}
                                </button>
                            </div>

                            <div className="formula-card__latex">
                                <MathBlock latex={formula.latex} />
                            </div>

                            <div className="formula-card__meta">
                                <MarkdownMath content={formula.variables_md} />
                            </div>

                            {formula.when_to_use?.trim() ? (
                                <div className="formula-card__when">
                                    <strong>When to use:</strong>{" "}
                                    <MarkdownMath
                                        content={formula.when_to_use}
                                        inline
                                    />
                                </div>
                            ) : null}

                            <SourceRefs
                                refs={formula.source_refs}
                                pdfBaseUrl={pdfBaseUrl}
                                compact
                            />
                        </article>
                    ))}
                </div>
            )}
        </div>
    );
}
