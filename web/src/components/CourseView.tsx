import {
    ArrowLeft,
    BookOpen,
    CheckCircle2,
    FlaskConical,
    GitBranch,
    HelpCircle,
    Home,
    Layers,
    Menu,
    X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import type { IngestLaunchOptions } from "../App";
import { formatOrder } from "../lib/format";
import { coursePath, lessonPath, type CourseTab } from "../lib/router";
import {
    getCourseProgress,
    loadProgressStore,
    updateCourseProgress,
    type CourseProgress,
    type QuizAnswerState,
} from "../lib/storage";
import type { CoursePack, LessonPayload } from "../types/course";
import { ConnectionsView } from "./ConnectionsView";
import { CourseOverview } from "./CourseOverview";
import { FormulasView } from "./FormulasView";
import { GlossaryView } from "./GlossaryView";
import type { IngestTab } from "./IngestModal";
import { LessonView } from "./LessonView";
import { PracticeView } from "./PracticeView";

interface CourseViewProps {
    courseId: string;
    activeTab: CourseTab;
    lessonId?: string;
    refreshTick: number;
    onOpenIngest: (opts: IngestLaunchOptions) => void;
}

export function CourseView({
    courseId,
    activeTab,
    lessonId,
    refreshTick,
    onOpenIngest,
}: CourseViewProps) {
    const [course, setCourse] = useState<CoursePack | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [sidebarOpen, setSidebarOpen] = useState(false);
    const [progress, setProgress] = useState<CourseProgress>(() =>
        getCourseProgress(loadProgressStore(), courseId),
    );

    const pdfBaseUrl = `/courses/${encodeURIComponent(courseId)}/pdfs`;

    useEffect(() => {
        void refreshTick;
        const controller = new AbortController();
        const url = `/courses/${encodeURIComponent(courseId)}/course.json`;

        fetch(url, { signal: controller.signal, cache: "no-store" })
            .then(async (resp) => {
                if (!resp.ok) {
                    throw new Error(
                        resp.status === 404
                            ? `Course '${courseId}' was not found in web/public/courses/.`
                            : `HTTP ${resp.status} while loading course data.`,
                    );
                }
                return (await resp.json()) as CoursePack;
            })
            .then((data) => {
                setCourse(data);
                setError(null);
            })
            .catch((err: unknown) => {
                if (err instanceof DOMException && err.name === "AbortError")
                    return;
                setError(
                    err instanceof Error
                        ? err.message
                        : "Unable to load course.",
                );
            })
            .finally(() => {
                if (!controller.signal.aborted) {
                    setLoading(false);
                }
            });

        return () => controller.abort();
    }, [courseId, refreshTick]);

    const lessons = useMemo(() => {
        return [...(course?.lessons ?? [])].sort((a, b) => a.order - b.order);
    }, [course]);

    const lessonsMap = useMemo(() => {
        const map = new Map<string, LessonPayload>();
        for (const lesson of lessons) map.set(lesson.id, lesson);
        return map;
    }, [lessons]);

    const connections = useMemo(() => course?.connections ?? [], [course]);

    const activeLessonIndex = useMemo(() => {
        if (activeTab !== "lesson" || !lessonId) return -1;
        return lessons.findIndex((item) => item.id === lessonId);
    }, [activeTab, lessonId, lessons]);

    const activeLesson =
        activeLessonIndex >= 0 ? lessons[activeLessonIndex] : null;

    useEffect(() => {
        if (!course) return;
        if (activeTab === "lesson" && activeLesson) {
            document.title = `${activeLesson.title} · ${course.title} · Clutched`;
        } else {
            document.title = `${course.title} · Clutched`;
        }
    }, [course, activeTab, activeLesson]);

    useEffect(() => {
        if (!activeLesson) return;
        setProgress((prev) => {
            if (prev.lastLessonId === activeLesson.id) return prev;
            return updateCourseProgress(courseId, (curr) =>
                curr.lastLessonId === activeLesson.id
                    ? curr
                    : { ...curr, lastLessonId: activeLesson.id },
            );
        });
    }, [courseId, activeLesson]);

    useEffect(() => {
        if (!sidebarOpen) return;
        const onKeyDown = (event: KeyboardEvent) => {
            if (event.key === "Escape") setSidebarOpen(false);
        };
        window.addEventListener("keydown", onKeyDown);
        return () => window.removeEventListener("keydown", onKeyDown);
    }, [sidebarOpen]);

    const totals = useMemo(() => {
        let formulas = 0;
        let glossary = 0;
        let questions = 0;
        for (const lesson of lessons) {
            formulas += lesson.formulas?.length ?? 0;
            glossary += lesson.glossary?.length ?? 0;
            questions += lesson.questions?.length ?? 0;
        }
        return { formulas, glossary, questions };
    }, [lessons]);

    const showFormulas = Boolean(
        course?.features.has_formulas && totals.formulas > 0,
    );
    const showGlossary = Boolean(
        course?.features.has_glossary && totals.glossary > 0,
    );
    const showPractice = totals.questions > 0;
    const showConnections = Boolean(
        course?.features.has_connections && connections.length > 0,
    );

    const handleToggleComplete = (targetLessonId: string) => {
        const next = updateCourseProgress(courseId, (curr) => {
            const exists = curr.completedLessonIds.includes(targetLessonId);
            const completedLessonIds = exists
                ? curr.completedLessonIds.filter((id) => id !== targetLessonId)
                : [...curr.completedLessonIds, targetLessonId];
            return { ...curr, completedLessonIds };
        });
        setProgress(next);
    };

    const handleUpdateAnswer = (questionId: string, state: QuizAnswerState) => {
        const next = updateCourseProgress(courseId, (curr) => ({
            ...curr,
            quizAnswers: {
                ...curr.quizAnswers,
                [questionId]: state,
            },
        }));
        setProgress(next);
    };

    const handleResetAnswer = (questionId: string) => {
        const next = updateCourseProgress(courseId, (curr) => {
            const copy = { ...curr.quizAnswers };
            delete copy[questionId];
            return { ...curr, quizAnswers: copy };
        });
        setProgress(next);
    };

    const handleResetAllQuiz = () => {
        const next = updateCourseProgress(courseId, (curr) => ({
            ...curr,
            quizAnswers: {},
        }));
        setProgress(next);
    };

    const closeSidebar = () => setSidebarOpen(false);

    if (loading) {
        return (
            <main className="course-fallback">
                <div
                    className="card skeleton-card skeleton-card--wide"
                    aria-label="Loading course"
                />
            </main>
        );
    }

    if (error || !course) {
        return (
            <main className="course-fallback">
                <div className="card empty-state">
                    <h2>Course unavailable</h2>
                    <p>{error ?? "Unknown error."}</p>
                    <a href="#/" className="btn-primary">
                        <ArrowLeft size={16} aria-hidden="true" />
                        Back to library
                    </a>
                </div>
            </main>
        );
    }

    const completedSet = new Set(progress.completedLessonIds);
    const completedCount = lessons.filter((item) =>
        completedSet.has(item.id),
    ).length;
    const pct =
        lessons.length > 0
            ? Math.round((completedCount / lessons.length) * 100)
            : 0;

    return (
        <div className="course-shell">
            <div className="mobile-course-bar">
                <button
                    type="button"
                    className="btn-ghost btn-sm"
                    onClick={() => setSidebarOpen((open) => !open)}
                    aria-expanded={sidebarOpen}
                    aria-label="Toggle course navigation"
                >
                    <Menu size={17} aria-hidden="true" />
                    Menu
                </button>
                <span className="mobile-course-bar__title">{course.title}</span>
                <span className="mobile-course-bar__pct">{pct}%</span>
            </div>

            {sidebarOpen ? (
                <div
                    className="sidebar-backdrop"
                    onClick={closeSidebar}
                    aria-hidden="true"
                />
            ) : null}

            <aside className={`sidebar ${sidebarOpen ? "sidebar--open" : ""}`}>
                <div className="sidebar__head">
                    <a
                        href="#/"
                        className="sidebar__back"
                        onClick={closeSidebar}
                    >
                        <ArrowLeft size={14} aria-hidden="true" />
                        All courses
                    </a>
                    <button
                        type="button"
                        className="btn-icon sidebar__close"
                        onClick={closeSidebar}
                        aria-label="Close navigation"
                    >
                        <X size={18} aria-hidden="true" />
                    </button>
                </div>

                <div className="sidebar__course">
                    <h2>{course.title}</h2>
                    <div className="progress-block">
                        <div className="progress-block__meta">
                            <span>
                                {completedCount} / {lessons.length} done
                            </span>
                            <span>{pct}%</span>
                        </div>
                        <div className="progress-bar" aria-hidden="true">
                            <div
                                className="progress-bar__fill"
                                style={{ width: `${pct}%` }}
                            />
                        </div>
                    </div>
                </div>

                <nav className="sidebar__nav" aria-label="Course sections">
                    <a
                        href={coursePath(courseId, "overview")}
                        className={`nav-link ${activeTab === "overview" ? "nav-link--active" : ""}`}
                        onClick={closeSidebar}
                    >
                        <Home size={16} aria-hidden="true" />
                        <span>Overview</span>
                    </a>
                    {showFormulas ? (
                        <a
                            href={coursePath(courseId, "formulas")}
                            className={`nav-link ${activeTab === "formulas" ? "nav-link--active" : ""}`}
                            onClick={closeSidebar}
                        >
                            <FlaskConical size={16} aria-hidden="true" />
                            <span>Formulas</span>
                            <span className="nav-count">{totals.formulas}</span>
                        </a>
                    ) : null}
                    {showGlossary ? (
                        <a
                            href={coursePath(courseId, "glossary")}
                            className={`nav-link ${activeTab === "glossary" ? "nav-link--active" : ""}`}
                            onClick={closeSidebar}
                        >
                            <Layers size={16} aria-hidden="true" />
                            <span>Glossary</span>
                            <span className="nav-count">{totals.glossary}</span>
                        </a>
                    ) : null}
                    {showPractice ? (
                        <a
                            href={coursePath(courseId, "practice")}
                            className={`nav-link ${activeTab === "practice" ? "nav-link--active" : ""}`}
                            onClick={closeSidebar}
                        >
                            <HelpCircle size={16} aria-hidden="true" />
                            <span>Practice</span>
                            <span className="nav-count">
                                {totals.questions}
                            </span>
                        </a>
                    ) : null}
                    {showConnections ? (
                        <a
                            href={coursePath(courseId, "connections")}
                            className={`nav-link ${activeTab === "connections" ? "nav-link--active" : ""}`}
                            onClick={closeSidebar}
                        >
                            <GitBranch size={16} aria-hidden="true" />
                            <span>Connections</span>
                            <span className="nav-count">
                                {connections.length}
                            </span>
                        </a>
                    ) : null}
                </nav>

                <div className="sidebar__section-label">
                    <BookOpen size={13} aria-hidden="true" />
                    Lessons
                </div>
                <nav className="sidebar__lessons" aria-label="Course lessons">
                    {lessons.map((lesson) => {
                        const isActive =
                            activeTab === "lesson" && lesson.id === lessonId;
                        const isDone = completedSet.has(lesson.id);
                        return (
                            <a
                                key={lesson.id}
                                href={lessonPath(courseId, lesson.id)}
                                className={`lesson-nav-link ${isActive ? "lesson-nav-link--active" : ""}`}
                                onClick={closeSidebar}
                            >
                                <span
                                    className={`weight-dot weight-dot--${lesson.exam_weight}`}
                                    aria-hidden="true"
                                />
                                <span className="lesson-nav-link__order">
                                    {formatOrder(lesson.order)}
                                </span>
                                <span className="lesson-nav-link__title">
                                    {lesson.title}
                                </span>
                                {isDone ? (
                                    <CheckCircle2
                                        size={14}
                                        className="lesson-nav-link__done"
                                        aria-label="Completed"
                                    />
                                ) : null}
                            </a>
                        );
                    })}
                </nav>
            </aside>

            <main className="course-main">
                {activeTab === "overview" ? (
                    <CourseOverview
                        course={course}
                        lessons={lessons}
                        pdfBaseUrl={pdfBaseUrl}
                        progress={progress}
                        onToggleComplete={handleToggleComplete}
                        onOpenIngest={(tab: IngestTab) =>
                            onOpenIngest({
                                tab,
                                courseId: course.course_id,
                                title: course.title,
                                language: course.language,
                                knownPdfFiles: course.pdf_files,
                            })
                        }
                    />
                ) : null}

                {activeTab === "lesson" ? (
                    activeLesson ? (
                        <LessonView
                            courseId={courseId}
                            lesson={activeLesson}
                            prevLesson={
                                activeLessonIndex > 0
                                    ? lessons[activeLessonIndex - 1]
                                    : null
                            }
                            nextLesson={
                                activeLessonIndex < lessons.length - 1
                                    ? lessons[activeLessonIndex + 1]
                                    : null
                            }
                            allLessonsMap={lessonsMap}
                            connections={connections}
                            pdfBaseUrl={pdfBaseUrl}
                            progress={progress}
                            onToggleComplete={handleToggleComplete}
                            onUpdateAnswer={handleUpdateAnswer}
                            onResetAnswer={handleResetAnswer}
                        />
                    ) : (
                        <div className="card empty-state">
                            <h2>Lesson not found</h2>
                            <p>
                                The lesson ID &ldquo;{lessonId}&rdquo; does not
                                exist in this course.
                            </p>
                            <a
                                href={coursePath(courseId, "overview")}
                                className="btn-primary"
                            >
                                Back to overview
                            </a>
                        </div>
                    )
                ) : null}

                {activeTab === "formulas" ? (
                    <FormulasView
                        courseId={courseId}
                        lessons={lessons}
                        pdfBaseUrl={pdfBaseUrl}
                    />
                ) : null}

                {activeTab === "glossary" ? (
                    <GlossaryView
                        courseId={courseId}
                        lessons={lessons}
                        pdfBaseUrl={pdfBaseUrl}
                    />
                ) : null}

                {activeTab === "practice" ? (
                    <PracticeView
                        courseId={courseId}
                        lessons={lessons}
                        pdfBaseUrl={pdfBaseUrl}
                        progress={progress}
                        onUpdateAnswer={handleUpdateAnswer}
                        onResetAnswer={handleResetAnswer}
                        onResetAllQuiz={handleResetAllQuiz}
                    />
                ) : null}

                {activeTab === "connections" ? (
                    <ConnectionsView
                        courseId={courseId}
                        connections={connections}
                        lessonsMap={lessonsMap}
                    />
                ) : null}
            </main>
        </div>
    );
}
