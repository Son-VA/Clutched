import {
    BookOpen,
    FileJson,
    FileText,
    FlaskConical,
    FolderUp,
    HelpCircle,
    Layers,
    Search,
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
        document.title = "Clutched — Thư viện môn học";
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
                    throw new Error("Không thể tải danh sách môn học lúc này.");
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
                        : "Không thể tải danh sách môn học.",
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
                (course.subtitle ?? "").toLowerCase().includes(query),
        );
    }, [courses, search]);

    return (
        <main className="library-page">
            <section className="library-hero">
                <div>
                    <p className="eyebrow">Ôn tập nhanh từ tài liệu gốc</p>
                    <h1>Thư viện môn học</h1>
                    <p className="library-hero__sub">
                        Tải lên file hoặc cả thư mục PDF để tạo bài học, công
                        thức, từ vựng và câu hỏi luyện tập.
                    </p>
                </div>

                <div className="hero-actions">
                    {courses.length > 0 ? (
                        <div className="search-field">
                            <Search size={16} aria-hidden="true" />
                            <input
                                type="search"
                                placeholder="Tìm môn học..."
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
                    <h2>Không tải được môn học</h2>
                    <p>{error}</p>
                </div>
            ) : courses.length === 0 ? (
                <div className="empty-state card">
                    <div className="empty-state__icon">
                        <FolderUp size={24} aria-hidden="true" />
                    </div>
                    <h2>Chưa có môn học nào</h2>
                    <p>
                        Kéo thả file hoặc cả thư mục PDF để bắt đầu ngay, hoặc
                        chọn file JSON đã soạn sẵn.
                    </p>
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
                </div>
            ) : filtered.length === 0 ? (
                <div className="empty-state card">
                    <h2>Không tìm thấy môn học phù hợp</h2>
                    <p>Thử nhập từ khóa khác.</p>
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
                                        {course.lesson_count} bài
                                    </span>
                                    <span>
                                        <FlaskConical
                                            size={14}
                                            aria-hidden="true"
                                        />
                                        {course.formula_count} công thức
                                    </span>
                                    <span>
                                        <Layers size={14} aria-hidden="true" />
                                        {course.glossary_count} thuật ngữ
                                    </span>
                                    <span>
                                        <HelpCircle
                                            size={14}
                                            aria-hidden="true"
                                        />
                                        {course.question_count} câu hỏi
                                    </span>
                                    {course.pdf_count > 0 ? (
                                        <span>
                                            <FileText
                                                size={14}
                                                aria-hidden="true"
                                            />
                                            {course.pdf_count} PDF
                                        </span>
                                    ) : null}
                                </div>

                                <div className="progress-block">
                                    <div className="progress-block__meta">
                                        <span>
                                            {doneCount} / {course.lesson_count}{" "}
                                            đã học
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
