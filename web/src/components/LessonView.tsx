import {
    AlertTriangle,
    ArrowLeft,
    ArrowRight,
    CheckCircle2,
    GitBranch,
    Lightbulb,
    Sparkles,
} from "lucide-react";
import {
    formatOrder,
    getExamWeightLabel,
    getRelationLabel,
} from "../lib/format";
import { lessonPath } from "../lib/router";
import type { CourseProgress, QuizAnswerState } from "../lib/storage";
import type { LessonConnection, LessonPayload } from "../types/course";
import { MarkdownMath, MathBlock } from "./MarkdownMath";
import { QuestionCard } from "./QuestionCard";
import { SourceRefs } from "./SourceRefs";

interface LessonViewProps {
    courseId: string;
    lesson: LessonPayload;
    prevLesson: LessonPayload | null;
    nextLesson: LessonPayload | null;
    allLessonsMap: Map<string, LessonPayload>;
    connections: LessonConnection[];
    pdfBaseUrl: string;
    progress: CourseProgress;
    onToggleComplete: (lessonId: string) => void;
    onUpdateAnswer: (questionId: string, state: QuizAnswerState) => void;
    onResetAnswer: (questionId: string) => void;
}

function jumpToSection(id: string): void {
    const el = document.getElementById(id);
    if (el) {
        el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
}

export function LessonView({
    courseId,
    lesson,
    prevLesson,
    nextLesson,
    allLessonsMap,
    connections,
    pdfBaseUrl,
    progress,
    onToggleComplete,
    onUpdateAnswer,
    onResetAnswer,
}: LessonViewProps) {
    const isDone = progress.completedLessonIds.includes(lesson.id);
    const blocks = lesson.blocks ?? [];
    const formulas = lesson.formulas ?? [];
    const glossary = lesson.glossary ?? [];
    const questions = lesson.questions ?? [];

    const incoming = connections.filter(
        (conn) => conn.to_lesson_id === lesson.id,
    );
    const outgoing = connections.filter(
        (conn) => conn.from_lesson_id === lesson.id,
    );
    const hasRelated = incoming.length > 0 || outgoing.length > 0;

    return (
        <div className="content-stack">
            <header className="lesson-header">
                <div className="lesson-header__top">
                    <div className="badge-row">
                        <span className="order-badge">
                            Lesson {formatOrder(lesson.order)}
                        </span>
                        <span
                            className={`badge badge--weight-${lesson.exam_weight}`}
                        >
                            {getExamWeightLabel(lesson.exam_weight)}
                        </span>
                    </div>
                    <button
                        type="button"
                        className={`btn-chip ${isDone ? "btn-chip--correct" : ""}`}
                        onClick={() => onToggleComplete(lesson.id)}
                    >
                        <CheckCircle2 size={15} aria-hidden="true" />
                        {isDone ? "Completed" : "Mark complete"}
                    </button>
                </div>

                <h1>{lesson.title}</h1>
                <p className="lesson-header__summary">{lesson.summary}</p>
                <SourceRefs refs={lesson.source_refs} pdfBaseUrl={pdfBaseUrl} />

                {formulas.length > 0 ||
                glossary.length > 0 ||
                questions.length > 0 ||
                hasRelated ? (
                    <nav className="jump-row" aria-label="Jump to section">
                        {blocks.length > 0 ? (
                            <button
                                type="button"
                                className="pill-btn"
                                onClick={() => jumpToSection("sec-concepts")}
                            >
                                Concepts ({blocks.length})
                            </button>
                        ) : null}
                        {formulas.length > 0 ? (
                            <button
                                type="button"
                                className="pill-btn"
                                onClick={() => jumpToSection("sec-formulas")}
                            >
                                Formulas ({formulas.length})
                            </button>
                        ) : null}
                        {glossary.length > 0 ? (
                            <button
                                type="button"
                                className="pill-btn"
                                onClick={() => jumpToSection("sec-glossary")}
                            >
                                Glossary ({glossary.length})
                            </button>
                        ) : null}
                        {questions.length > 0 ? (
                            <button
                                type="button"
                                className="pill-btn"
                                onClick={() => jumpToSection("sec-practice")}
                            >
                                Practice ({questions.length})
                            </button>
                        ) : null}
                        {hasRelated ? (
                            <button
                                type="button"
                                className="pill-btn"
                                onClick={() => jumpToSection("sec-connections")}
                            >
                                Connections ({incoming.length + outgoing.length}
                                )
                            </button>
                        ) : null}
                    </nav>
                ) : null}
            </header>

            {blocks.length > 0 ? (
                <section id="sec-concepts" className="section-block">
                    <h2 className="section-title">Core Concepts</h2>
                    <div className="block-stack">
                        {blocks.map((block, idx) => (
                            <article
                                key={`${lesson.id}-block-${idx}`}
                                className="card knowledge-block"
                            >
                                <div className="knowledge-block__head">
                                    <h3>{block.title}</h3>
                                    <span
                                        className={`badge ${
                                            block.origin === "ai_expanded"
                                                ? "badge--purple"
                                                : "badge--neutral"
                                        }`}
                                    >
                                        {block.origin === "ai_expanded" ? (
                                            <>
                                                <Sparkles
                                                    size={11}
                                                    aria-hidden="true"
                                                />
                                                AI expanded
                                            </>
                                        ) : (
                                            "From slide"
                                        )}
                                    </span>
                                </div>

                                <div className="callout callout--intuition">
                                    <Lightbulb size={16} aria-hidden="true" />
                                    <div>
                                        <span className="callout__label">
                                            Intuition
                                        </span>
                                        <MarkdownMath
                                            content={block.intuition}
                                        />
                                    </div>
                                </div>

                                <div className="knowledge-block__body">
                                    <MarkdownMath content={block.summary_md} />
                                </div>

                                {block.worked_example_md?.trim() ? (
                                    <div className="worked-example">
                                        <span className="worked-example__label">
                                            Worked Example
                                        </span>
                                        <MarkdownMath
                                            content={block.worked_example_md}
                                        />
                                    </div>
                                ) : null}

                                {block.exam_pitfall?.trim() ? (
                                    <div className="callout callout--pitfall">
                                        <AlertTriangle
                                            size={16}
                                            aria-hidden="true"
                                        />
                                        <div>
                                            <span className="callout__label">
                                                Exam Pitfall
                                            </span>
                                            <MarkdownMath
                                                content={block.exam_pitfall}
                                            />
                                        </div>
                                    </div>
                                ) : null}

                                <SourceRefs
                                    refs={block.source_refs}
                                    pdfBaseUrl={pdfBaseUrl}
                                    compact
                                />
                            </article>
                        ))}
                    </div>
                </section>
            ) : null}

            {formulas.length > 0 ? (
                <section id="sec-formulas" className="section-block">
                    <h2 className="section-title">Formulas</h2>
                    <div className="formula-grid">
                        {formulas.map((formula) => (
                            <article
                                key={formula.id}
                                className="card formula-card"
                            >
                                <h3 className="formula-card__name">
                                    {formula.name}
                                </h3>
                                <div className="formula-card__latex">
                                    <MathBlock latex={formula.latex} />
                                </div>
                                <div className="formula-card__meta">
                                    <MarkdownMath
                                        content={formula.variables_md}
                                    />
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
                </section>
            ) : null}

            {glossary.length > 0 ? (
                <section id="sec-glossary" className="section-block">
                    <h2 className="section-title">Key Terms</h2>
                    <div className="glossary-grid">
                        {glossary.map((item) => {
                            const showVi =
                                item.term_vi.trim().toLowerCase() !==
                                item.term_en.trim().toLowerCase();
                            return (
                                <article
                                    key={item.id}
                                    className="card glossary-card"
                                >
                                    <div className="glossary-card__head">
                                        <h3>{item.term_en}</h3>
                                        {showVi ? (
                                            <span className="glossary-card__vi">
                                                {item.term_vi}
                                            </span>
                                        ) : null}
                                    </div>
                                    <p className="glossary-card__def">
                                        {item.definition}
                                    </p>
                                    <SourceRefs
                                        refs={item.source_refs}
                                        pdfBaseUrl={pdfBaseUrl}
                                        compact
                                    />
                                </article>
                            );
                        })}
                    </div>
                </section>
            ) : null}

            {questions.length > 0 ? (
                <section id="sec-practice" className="section-block">
                    <h2 className="section-title">Quick Practice</h2>
                    <div className="question-stack">
                        {questions.map((question, idx) => (
                            <QuestionCard
                                key={question.id}
                                question={question}
                                indexLabel={`Q${idx + 1}`}
                                courseId={courseId}
                                pdfBaseUrl={pdfBaseUrl}
                                answerState={progress.quizAnswers[question.id]}
                                onUpdateAnswer={onUpdateAnswer}
                                onResetAnswer={onResetAnswer}
                            />
                        ))}
                    </div>
                </section>
            ) : null}

            {hasRelated ? (
                <section id="sec-connections" className="section-block">
                    <h2 className="section-title">
                        <GitBranch size={18} aria-hidden="true" />
                        Related Lessons
                    </h2>
                    <div className="connection-list">
                        {incoming.map((conn, idx) => {
                            const other = allLessonsMap.get(
                                conn.from_lesson_id,
                            );
                            if (!other) return null;
                            return (
                                <a
                                    key={`in-${idx}-${conn.from_lesson_id}`}
                                    href={lessonPath(courseId, other.id)}
                                    className="card connection-card"
                                >
                                    <span
                                        className={`badge badge--rel-${conn.relation}`}
                                    >
                                        {getRelationLabel(conn.relation)} (from)
                                    </span>
                                    <strong>
                                        {formatOrder(other.order)} ·{" "}
                                        {other.title}
                                    </strong>
                                    <p>{conn.note}</p>
                                </a>
                            );
                        })}
                        {outgoing.map((conn, idx) => {
                            const other = allLessonsMap.get(conn.to_lesson_id);
                            if (!other) return null;
                            return (
                                <a
                                    key={`out-${idx}-${conn.to_lesson_id}`}
                                    href={lessonPath(courseId, other.id)}
                                    className="card connection-card"
                                >
                                    <span
                                        className={`badge badge--rel-${conn.relation}`}
                                    >
                                        {getRelationLabel(conn.relation)} (to)
                                    </span>
                                    <strong>
                                        {formatOrder(other.order)} ·{" "}
                                        {other.title}
                                    </strong>
                                    <p>{conn.note}</p>
                                </a>
                            );
                        })}
                    </div>
                </section>
            ) : null}

            <footer className="lesson-footer">
                {prevLesson ? (
                    <a
                        href={lessonPath(courseId, prevLesson.id)}
                        className="card nav-card"
                    >
                        <span className="nav-card__label">
                            <ArrowLeft size={14} aria-hidden="true" />
                            Previous lesson
                        </span>
                        <strong>
                            {formatOrder(prevLesson.order)} · {prevLesson.title}
                        </strong>
                    </a>
                ) : (
                    <div />
                )}
                {nextLesson ? (
                    <a
                        href={lessonPath(courseId, nextLesson.id)}
                        className="card nav-card nav-card--next"
                    >
                        <span className="nav-card__label">
                            Next lesson
                            <ArrowRight size={14} aria-hidden="true" />
                        </span>
                        <strong>
                            {formatOrder(nextLesson.order)} · {nextLesson.title}
                        </strong>
                    </a>
                ) : (
                    <div />
                )}
            </footer>
        </div>
    );
}
