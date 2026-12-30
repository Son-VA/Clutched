import {
    BookOpen,
    FileJson,
    FileText,
    FlaskConical,
    FolderUp,
    HelpCircle,
    Layers,
    Search,
    Terminal,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { coursePath } from "../lib/router";
import { getCourseProgress, loadProgressStore } from "../lib/storage";
import type { CourseManifest, CourseManifestEntry } from "../types/course";
import type { IngestTab } from "./IngestModal";

interface LibraryViewProps {
    refreshTick: number;
    onOpenIngest: (tab: IngestTab) => void;
}

export function LibraryView({ refreshTick, onOpenIngest }: LibraryViewProps) {
    const [courses, setCourses] = useState<CourseManifestEntry[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [search, setSearch] = useState("");

    useEffect(() => {
        void refreshTick;
        document.title = "Clutched — Study Packs";
        const controller = new AbortController();

        fetch("/courses/index.json", {
            signal: controller.signal,
            cache: "no-store",
        })
            .then(async (resp) => {
                if (resp.status === 404) {
                    return {
                        schema_version: "1.0",
                        courses: [],
                    } as CourseManifest;
                }
                if (!resp.ok) {
                    throw new Error(
                        `HTTP ${resp.status} while loading course manifest.`,
                    );
                }
                return (await resp.json()) as CourseManifest;
            })
            .then((manifest) => {
                setCourses(
                    Array.isArray(manifest.courses) ? manifest.courses : [],
                );
                setError(null);
            })
            .catch((err: unknown) => {
                if (err instanceof DOMException && err.name === "AbortError")
                    return;
                setError(
                    err instanceof Error
                        ? err.message
                        : "Unable to load courses.",
                );
            })
            .finally(() => {
                if (!controller.signal.aborted) {
                    setLoading(false);
                }
            });

        return () => controller.abort();
    }, [refreshTick]);

    const progressStore = useMemo(() => loadProgressStore(), []);

    const filtered = useMemo(() => {
        const query = search.trim().toLowerCase();
        if (!query) return courses;
        return courses.filter(
            (course) =>
                course.title.toLowerCase().includes(query) ||
                (course.subtitle ?? "").toLowerCase().includes(query) ||
                course.course_id.toLowerCase().includes(query),
        );
    }, [courses, search]);

    return (
        <main className="library-page">
            <section className="library-hero">
                <div>
                    <p className="eyebrow">Exam-focused study packs</p>
                    <h1>Course Library</h1>
                    <p className="library-hero__sub">
                        Structured lessons, formulas, glossary recall, and
                        graded practice generated straight from your course
                        PDFs.
                    </p>
                </div>

                <div className="hero-actions">
                    {courses.length > 0 ? (
                        <div className="search-field">
                            <Search size={16} aria-hidden="true" />
                            <input
                                type="search"
                                placeholder="Filter courses..."
                                value={search}
                                onChange={(event) =>
                                    setSearch(event.target.value)
                                }
                            />
                        </div>
                    ) : null}
                    <button
                        type="button"
                        className="btn-primary"
                        onClick={() => onOpenIngest("pdf")}
                    >
                        <FolderUp size={16} aria-hidden="true" />
                        Upload PDF
                    </button>
                    <button
                        type="button"
                        className="btn-ghost"
                        onClick={() => onOpenIngest("json")}
                    >
                        <FileJson size={16} aria-hidden="true" />
                        Import JSON
                    </button>
                </div>
            </section>

            {loading ? (
                <div className="course-grid">
                    {[1, 2, 3].map((item) => (
                        <div
                            key={item}
                            className="card skeleton-card"
                            aria-hidden="true"
                        />
                    ))}
                </div>
            ) : error ? (
                <div className="empty-state card">
                    <h2>Could not load courses</h2>
                    <p>{error}</p>
                </div>
            ) : courses.length === 0 ? (
                <div className="empty-state card">
                    <div className="empty-state__icon">
                        <Terminal size={24} aria-hidden="true" />
                    </div>
                    <h2>No published courses yet</h2>
                    <div className="hero-actions">
                        <button
                            type="button"
                            className="btn-primary"
                            onClick={() => onOpenIngest("pdf")}
                        >
                            <FolderUp size={16} aria-hidden="true" />
                            Upload PDF
                        </button>
                        <button
                            type="button"
                            className="btn-ghost"
                            onClick={() => onOpenIngest("json")}
                        >
                            <FileJson size={16} aria-hidden="true" />
                            Import JSON
                        </button>
                    </div>
                    <p>
                        Để upload PDF hoặc lưu JSON trực tiếp từ web, bật local
                        API trước:
                    </p>
                    <pre className="code-snippet">
                        {`uv run python scripts/local_server.py`}
                    </pre>
                    <p className="empty-state__hint">
                        Hoặc publish thử môn mẫu bằng CLI:
                    </p>
                    <pre className="code-snippet">
                        {`uv run clutched import --course sample-course --lesson sample-01 --file spec/sample_lesson.json
uv run clutched pack --course sample-course --title "Clutched Sample Course" --lang en`}
                    </pre>
                </div>
            ) : filtered.length === 0 ? (
                <div className="empty-state card">
                    <h2>No matching courses</h2>
                    <p>Try a different search term.</p>
                </div>
            ) : (
                <div className="course-grid">
                    {filtered.map((course) => {
                        const progress = getCourseProgress(
                            progressStore,
                            course.course_id,
                        );
                        const doneCount = progress.completedLessonIds.length;
                        const pct =
                            course.lesson_count > 0
                                ? Math.min(
                                      100,
                                      Math.round(
                                          (doneCount / course.lesson_count) *
                                              100,
                                      ),
                                  )
                                : 0;

                        return (
                            <a
                                key={course.course_id}
                                href={coursePath(course.course_id)}
                                className="card course-card"
                            >
                                <div className="course-card__top">
                                    <span className="badge badge--accent">
                                        {course.language.toUpperCase()}
                                    </span>
                                    <span className="course-card__id">
                                        {course.course_id}
                                    </span>
                                </div>

                                <h2 className="course-card__title">
                                    {course.title}
                                </h2>
                                {course.subtitle ? (
                                    <p className="course-card__subtitle">
                                        {course.subtitle}
                                    </p>
                                ) : null}

                                <div className="course-card__stats">
                                    <span>
                                        <BookOpen
                                            size={14}
                                            aria-hidden="true"
                                        />
                                        {course.lesson_count}{" "}
                                        {course.lesson_count === 1
                                            ? "lesson"
                                            : "lessons"}
                                    </span>
                                    <span>
                                        <FlaskConical
                                            size={14}
                                            aria-hidden="true"
                                        />
                                        {course.formula_count} formulas
                                    </span>
                                    <span>
                                        <Layers size={14} aria-hidden="true" />
                                        {course.glossary_count} terms
                                    </span>
                                    <span>
                                        <HelpCircle
                                            size={14}
                                            aria-hidden="true"
                                        />
                                        {course.question_count} questions
                                    </span>
                                    {course.pdf_count > 0 ? (
                                        <span>
                                            <FileText
                                                size={14}
                                                aria-hidden="true"
                                            />
                                            {course.pdf_count} PDFs
                                        </span>
                                    ) : null}
                                </div>

                                <div className="progress-block">
                                    <div className="progress-block__meta">
                                        <span>
                                            {doneCount} / {course.lesson_count}{" "}
                                            done
                                        </span>
                                        <span>{pct}%</span>
                                    </div>
                                    <div
                                        className="progress-bar"
                                        aria-hidden="true"
                                    >
                                        <div
                                            className="progress-bar__fill"
                                            style={{ width: `${pct}%` }}
                                        />
                                    </div>
                                </div>
                            </a>
                        );
                    })}
                </div>
            )}
        </main>
    );
}
