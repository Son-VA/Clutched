import { Layers, List, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { formatOrder } from "../lib/format";
import { lessonPath } from "../lib/router";
import type { GlossaryItem, LessonPayload } from "../types/course";
import { SourceRefs } from "./SourceRefs";

interface GlossaryViewProps {
    courseId: string;
    lessons: LessonPayload[];
    pdfBaseUrl: string;
}

interface EnrichedGlossary extends GlossaryItem {
    lessonTitle: string;
    lessonOrder: number;
}

export function GlossaryView({
    courseId,
    lessons,
    pdfBaseUrl,
}: GlossaryViewProps) {
    const [search, setSearch] = useState("");
    const [lessonFilter, setLessonFilter] = useState("all");
    const [flashcardMode, setFlashcardMode] = useState(false);
    const [flippedIds, setFlippedIds] = useState<Record<string, boolean>>({});

    const allTerms = useMemo<EnrichedGlossary[]>(() => {
        const items: EnrichedGlossary[] = [];
        for (const lesson of lessons) {
            for (const term of lesson.glossary ?? []) {
                items.push({
                    ...term,
                    lessonTitle: lesson.title,
                    lessonOrder: lesson.order,
                });
            }
        }
        return items;
    }, [lessons]);

    const filtered = useMemo(() => {
        const query = search.trim().toLowerCase();
        return allTerms.filter((item) => {
            if (lessonFilter !== "all" && item.lesson_id !== lessonFilter)
                return false;
            if (!query) return true;
            return (
                item.term_en.toLowerCase().includes(query) ||
                item.term_vi.toLowerCase().includes(query) ||
                item.definition.toLowerCase().includes(query) ||
                item.lessonTitle.toLowerCase().includes(query)
            );
        });
    }, [allTerms, search, lessonFilter]);

    const toggleFlip = (id: string) => {
        setFlippedIds((prev) => ({ ...prev, [id]: !prev[id] }));
    };

    return (
        <div className="content-stack">
            <header className="page-hero">
                <h1>Glossary</h1>
                <p className="page-hero__sub">
                    {allTerms.length} core definitions for quick lookup or
                    flip-card recall.
                </p>
            </header>

            <div className="toolbar toolbar--wrap">
                <div className="search-field">
                    <Search size={16} aria-hidden="true" />
                    <input
                        type="search"
                        placeholder="Search term or definition..."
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
                        .filter((lesson) => (lesson.glossary?.length ?? 0) > 0)
                        .map((lesson) => (
                            <option key={lesson.id} value={lesson.id}>
                                {formatOrder(lesson.order)} · {lesson.title}
                            </option>
                        ))}
                </select>
                <div
                    className="mode-toggle"
                    role="group"
                    aria-label="View mode"
                >
                    <button
                        type="button"
                        className={`pill-btn ${!flashcardMode ? "pill-btn--active" : ""}`}
                        onClick={() => setFlashcardMode(false)}
                    >
                        <List size={14} aria-hidden="true" />
                        List
                    </button>
                    <button
                        type="button"
                        className={`pill-btn ${flashcardMode ? "pill-btn--active" : ""}`}
                        onClick={() => setFlashcardMode(true)}
                    >
                        <Layers size={14} aria-hidden="true" />
                        Flashcards
                    </button>
                </div>
            </div>

            {filtered.length === 0 ? (
                <div className="card empty-inline">
                    No glossary terms match your filter.
                </div>
            ) : flashcardMode ? (
                <div className="glossary-grid">
                    {filtered.map((item) => {
                        const isFlipped = Boolean(flippedIds[item.id]);
                        const showVi =
                            item.term_vi.trim().toLowerCase() !==
                            item.term_en.trim().toLowerCase();
                        return (
                            <button
                                key={item.id}
                                type="button"
                                className={`card flashcard ${isFlipped ? "flashcard--flipped" : ""}`}
                                onClick={() => toggleFlip(item.id)}
                            >
                                <span className="flashcard__label">
                                    {isFlipped
                                        ? "Definition"
                                        : "Term · click to reveal"}
                                </span>
                                {isFlipped ? (
                                    <p className="flashcard__def">
                                        {item.definition}
                                    </p>
                                ) : (
                                    <div>
                                        <h2 className="flashcard__term">
                                            {item.term_en}
                                        </h2>
                                        {showVi ? (
                                            <p className="flashcard__vi">
                                                {item.term_vi}
                                            </p>
                                        ) : null}
                                    </div>
                                )}
                                <span className="flashcard__footer">
                                    {formatOrder(item.lessonOrder)} ·{" "}
                                    {item.lessonTitle}
                                </span>
                            </button>
                        );
                    })}
                </div>
            ) : (
                <div className="glossary-grid">
                    {filtered.map((item) => {
                        const showVi =
                            item.term_vi.trim().toLowerCase() !==
                            item.term_en.trim().toLowerCase();
                        return (
                            <article
                                key={item.id}
                                className="card glossary-card"
                            >
                                <div className="glossary-card__head">
                                    <h2>{item.term_en}</h2>
                                    {showVi ? (
                                        <span className="glossary-card__vi">
                                            {item.term_vi}
                                        </span>
                                    ) : null}
                                </div>
                                <p className="glossary-card__def">
                                    {item.definition}
                                </p>
                                <div className="glossary-card__foot">
                                    <a
                                        href={lessonPath(
                                            courseId,
                                            item.lesson_id,
                                        )}
                                        className="lesson-chip"
                                    >
                                        {formatOrder(item.lessonOrder)} ·{" "}
                                        {item.lessonTitle}
                                    </a>
                                    <SourceRefs
                                        refs={item.source_refs}
                                        pdfBaseUrl={pdfBaseUrl}
                                        compact
                                    />
                                </div>
                            </article>
                        );
                    })}
                </div>
            )}
        </div>
    );
}
