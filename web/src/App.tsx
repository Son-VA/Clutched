import { GraduationCap, HelpCircle, Moon, Sun } from "lucide-react";
import { useEffect, useState } from "react";
import { CourseView } from "./components/CourseView";
import { GuideModal } from "./components/GuideModal";
import { IngestModal, type IngestTab } from "./components/IngestModal";
import { LibraryView } from "./components/LibraryView";
import { useHashRoute } from "./lib/router";
import { loadTheme, saveTheme, type ThemeMode } from "./lib/storage";
import type { Language } from "./types/course";

export interface IngestLaunchOptions {
    tab: IngestTab;
    courseId?: string;
    title?: string;
    language?: Language;
    knownPdfFiles?: string[];
}

export default function App() {
    const route = useHashRoute();
    const [theme, setTheme] = useState<ThemeMode>(() => loadTheme());
    const [guideOpen, setGuideOpen] = useState(false);
    const [ingest, setIngest] = useState<IngestLaunchOptions | null>(null);
    const [refreshTick, setRefreshTick] = useState(0);

    useEffect(() => {
        document.documentElement.setAttribute("data-theme", theme);
        saveTheme(theme);
    }, [theme]);

    const toggleTheme = () => {
        setTheme((prev) => (prev === "light" ? "dark" : "light"));
    };

    const handleOpenIngest = (opts: IngestLaunchOptions) => {
        setGuideOpen(false);
        setIngest(opts);
    };

    const handleIngestSuccess = () => {
        setRefreshTick((prev) => prev + 1);
    };

    return (
        <div className="app-shell">
            <header className="topbar">
                <a href="#/" className="brand">
                    <span className="brand__icon">
                        <GraduationCap size={18} aria-hidden="true" />
                    </span>
                    <span className="brand__name">Clutched</span>
                </a>

                <div className="topbar__actions">
                    <button
                        type="button"
                        className="btn-icon"
                        onClick={() => setGuideOpen(true)}
                        aria-label="Open study guide"
                        title="Hướng dẫn & lệnh tương tác"
                    >
                        <HelpCircle size={17} aria-hidden="true" />
                    </button>
                    <button
                        type="button"
                        className="btn-icon"
                        onClick={toggleTheme}
                        aria-label={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
                        title={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
                    >
                        {theme === "light" ? (
                            <Moon size={17} aria-hidden="true" />
                        ) : (
                            <Sun size={17} aria-hidden="true" />
                        )}
                    </button>
                </div>
            </header>

            {route.page === "library" ? (
                <LibraryView
                    refreshTick={refreshTick}
                    onOpenIngest={(tab) => handleOpenIngest({ tab })}
                />
            ) : (
                <CourseView
                    key={route.courseId}
                    courseId={route.courseId}
                    activeTab={route.tab}
                    lessonId={
                        route.tab === "lesson" ? route.lessonId : undefined
                    }
                    refreshTick={refreshTick}
                    onOpenIngest={handleOpenIngest}
                />
            )}

            {guideOpen ? (
                <GuideModal
                    onClose={() => setGuideOpen(false)}
                    defaultCourseId={
                        route.page === "course" ? route.courseId : undefined
                    }
                    onOpenIngest={(tab) =>
                        handleOpenIngest({
                            tab,
                            courseId:
                                route.page === "course"
                                    ? route.courseId
                                    : undefined,
                        })
                    }
                />
            ) : null}

            {ingest ? (
                <IngestModal
                    initialTab={ingest.tab}
                    defaultCourseId={ingest.courseId}
                    defaultTitle={ingest.title}
                    defaultLanguage={ingest.language}
                    knownPdfFiles={ingest.knownPdfFiles}
                    onClose={() => setIngest(null)}
                    onSuccess={handleIngestSuccess}
                />
            ) : null}
        </div>
    );
}
