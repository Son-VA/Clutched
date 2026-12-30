import {
    ArrowRight,
    BookOpen,
    CheckCircle2,
    FileJson,
    FileText,
    FlaskConical,
    FolderUp,
    HelpCircle,
    Layers,
} from "lucide-react";
import { useMemo, useState } from "react";
import { buildPdfUrl, formatOrder, getExamWeightLabel } from "../lib/format";
import { lessonPath } from "../lib/router";
import type { CourseProgress } from "../lib/storage";
import type { CoursePack, ExamWeight, LessonPayload } from "../types/course";
import type { IngestTab } from "./IngestModal";
import { SourceRefs } from "./SourceRefs";

interface CourseOverviewProps {
    course: CoursePack;
    lessons: LessonPayload[];
    pdfBaseUrl: string;
    progress: CourseProgress;
    onToggleComplete: (lessonId: string) => void;
    onOpenIngest: (tab: IngestTab) => void;
}

export function CourseOverview({
    course,
    lessons,
    pdfBaseUrl,
    progress,
    onToggleComplete,
    onOpenIngest,
}: CourseOverviewProps) {
    const [weightFilter, setWeightFilter] = useState<"all" | ExamWeight>("all");

    const completedSet = useMemo(
        () => new Set(progress.completedLessonIds),
        [progress.completedLessonIds],
    );
    const totalFormulas = useMemo(
        () =>
            lessons.reduce(
                (sum, lesson) => sum + (lesson.formulas?.length ?? 0),
                0,
            ),
        [lessons],
    );
    const totalGlossary = useMemo(
        () =>
            lessons.reduce(
                (sum, lesson) => sum + (lesson.glossary?.length ?? 0),
                0,
            ),
        [lessons],
    );
    const totalQuestions = useMemo(
        () =>
            lessons.reduce(
                (sum, lesson) => sum + (lesson.questions?.length ?? 0),
                0,
            ),
        [lessons],
    );
    const answeredCount = useMemo(
        () =>
            Object.values(progress.quizAnswers).filter(
                (ans) => ans.selectedIndex !== undefined || ans.revealed,
            ).length,
        [progress.quizAnswers],
    );

    const nextLesson = useMemo(() => {
        if (lessons.length === 0) return null;
        if (progress.lastLessonId) {
            const found = lessons.find(
                (item) =>
                    item.id === progress.lastLessonId &&
                    !completedSet.has(item.id),
            );
            if (found) return found;
        }
        return lessons.find((item) => !completedSet.has(item.id)) ?? lessons[0];
    }, [lessons, completedSet, progress.lastLessonId]);

    const filteredLessons = useMemo(() => {
        if (weightFilter === "all") return lessons;
        return lessons.filter((item) => item.exam_weight === weightFilter);
    }, [lessons, weightFilter]);

    const pdfFiles = course.pdf_files ?? [];
    const completionPct =
        lessons.length > 0
            ? Math.round((completedSet.size / lessons.length) * 100)
            : 0;

    return (
        <div className="content-stack">
            <header className="page-hero">
                <div className="badge-row">
                    <span className="badge badge--accent">
                        {course.language.toUpperCase()}
                    </span>
                    <span className="badge badge--neutral">
                        Schema v{course.schema_version}
                    </span>
                </div>
                <h1>{course.title}</h1>
                {course.subtitle ? (
                    <p className="page-hero__sub">{course.subtitle}</p>
                ) : null}

                <div className="page-hero__actions">
                    {nextLesson ? (
                        <a
                            href={lessonPath(course.course_id, nextLesson.id)}
                            className="btn-primary"
                        >
                            {completedSet.size === 0
                                ? "Start learning"
                                : completedSet.size === lessons.length
                                  ? "Review first lesson"
                                  : `Continue: Lesson ${formatOrder(nextLesson.order)}`}
                            <ArrowRight size={16} aria-hidden="true" />
                        </a>
                    ) : null}
                    <button
                        type="button"
                        className="btn-ghost"
                        onClick={() => onOpenIngest("pdf")}
                    >
                        <FolderUp size={15} aria-hidden="true" />
                        Thêm PDF
                    </button>
                    <button
                        type="button"
                        className="btn-ghost"
                        onClick={() => onOpenIngest("json")}
                    >
                        <FileJson size={15} aria-hidden="true" />
                        Import JSON
                    </button>
                </div>
            </header>

            <section className="kpi-grid">
                <div className="card kpi-card">
                    <span className="kpi-card__label">
                        <BookOpen size={15} aria-hidden="true" />
                        Lessons done
                    </span>
                    <strong className="kpi-card__value">
                        {completedSet.size} / {lessons.length}
                    </strong>
                    <div className="progress-bar" aria-hidden="true">
                        <div
                            className="progress-bar__fill"
                            style={{ width: `${completionPct}%` }}
                        />
                    </div>
                </div>
                <div className="card kpi-card">
                    <span className="kpi-card__label">
                        <HelpCircle size={15} aria-hidden="true" />
                        Practice progress
                    </span>
                    <strong className="kpi-card__value">
                        {answeredCount} / {totalQuestions}
                    </strong>
                    <span className="kpi-card__hint">questions attempted</span>
                </div>
                <div className="card kpi-card">
                    <span className="kpi-card__label">
                        <FlaskConical size={15} aria-hidden="true" />
                        Formulas
                    </span>
                    <strong className="kpi-card__value">{totalFormulas}</strong>
                    <span className="kpi-card__hint">ready in cheat sheet</span>
                </div>
                <div className="card kpi-card">
                    <span className="kpi-card__label">
                        <Layers size={15} aria-hidden="true" />
                        Glossary
                    </span>
                    <strong className="kpi-card__value">{totalGlossary}</strong>
                    <span className="kpi-card__hint">key exam terms</span>
                </div>
            </section>

            <section className="section-block">
                <div className="section-header">
                    <h2>Lessons</h2>
                    <div className="filter-pills">
                        {(["all", "high", "medium", "low"] as const).map(
                            (level) => (
                                <button
                                    key={level}
                                    type="button"
                                    className={`pill-btn ${weightFilter === level ? "pill-btn--active" : ""}`}
                                    onClick={() => setWeightFilter(level)}
                                >
                                    {level === "all"
                                        ? "All"
                                        : getExamWeightLabel(level)}
                                </button>
                            ),
                        )}
                    </div>
                </div>

                {filteredLessons.length === 0 ? (
                    <div className="card empty-inline">
                        {lessons.length === 0
                            ? "Chưa có bài học nào trong môn này. Bấm Thêm PDF hoặc Import JSON ở trên để bắt đầu."
                            : "No lessons match this priority filter."}
                    </div>
                ) : (
                    <div className="lesson-list">
                        {filteredLessons.map((lesson) => {
                            const isDone = completedSet.has(lesson.id);
                            const blockCount = lesson.blocks?.length ?? 0;
                            const formulaCount = lesson.formulas?.length ?? 0;
                            const questionCount = lesson.questions?.length ?? 0;

                            return (
                                <article
                                    key={lesson.id}
                                    className={`card lesson-row ${isDone ? "lesson-row--done" : ""}`}
                                >
                                    <div className="lesson-row__main">
                                        <div className="lesson-row__head">
                                            <span className="order-badge">
                                                {formatOrder(lesson.order)}
                                            </span>
                                            <a
                                                href={lessonPath(
                                                    course.course_id,
                                                    lesson.id,
                                                )}
                                                className="lesson-row__title"
                                            >
                                                {lesson.title}
                                            </a>
                                            <span
                                                className={`badge badge--weight-${lesson.exam_weight}`}
                                            >
                                                {getExamWeightLabel(
                                                    lesson.exam_weight,
                                                )}
                                            </span>
                                        </div>
                                        <p className="lesson-row__summary">
                                            {lesson.summary}
                                        </p>
                                        <div className="lesson-row__meta">
                                            <span>{blockCount} blocks</span>
                                            {formulaCount > 0 ? (
                                                <span>
                                                    {formulaCount} formulas
                                                </span>
                                            ) : null}
                                            {questionCount > 0 ? (
                                                <span>
                                                    {questionCount} questions
                                                </span>
                                            ) : null}
                                        </div>
                                        <SourceRefs
                                            refs={lesson.source_refs}
                                            pdfBaseUrl={pdfBaseUrl}
                                            compact
                                        />
                                    </div>

                                    <div className="lesson-row__actions">
                                        <button
                                            type="button"
                                            className={`btn-chip ${isDone ? "btn-chip--correct" : ""}`}
                                            onClick={() =>
                                                onToggleComplete(lesson.id)
                                            }
                                            aria-label={
                                                isDone
                                                    ? `Mark ${lesson.title} incomplete`
                                                    : `Mark ${lesson.title} complete`
                                            }
                                        >
                                            <CheckCircle2
                                                size={15}
                                                aria-hidden="true"
                                            />
                                            {isDone ? "Done" : "Mark done"}
                                        </button>
                                        <a
                                            href={lessonPath(
                                                course.course_id,
                                                lesson.id,
                                            )}
                                            className="btn-ghost btn-sm"
                                        >
                                            Open
                                            <ArrowRight
                                                size={14}
                                                aria-hidden="true"
                                            />
                                        </a>
                                    </div>
                                </article>
                            );
                        })}
                    </div>
                )}
            </section>

            {pdfFiles.length > 0 ? (
                <section className="section-block">
                    <div className="section-header">
                        <h2>Source PDFs</h2>
                    </div>
                    <div className="pdf-list">
                        {pdfFiles.map((file) => (
                            <a
                                key={file}
                                href={buildPdfUrl(pdfBaseUrl, file)}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="card pdf-item"
                            >
                                <FileText size={16} aria-hidden="true" />
                                <span>{file}</span>
                            </a>
                        ))}
                    </div>
                </section>
            ) : null}
        </div>
    );
}
