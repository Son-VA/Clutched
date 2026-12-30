import {
    BookOpen,
    Check,
    CheckCircle2,
    Copy,
    FileJson,
    FileText,
    FlaskConical,
    FolderUp,
    GitBranch,
    HelpCircle,
    Layers,
    Terminal,
    Wrench,
    X,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import type { IngestTab } from "./IngestModal";

type GuideTab = "pdf" | "json" | "rules" | "dev";

interface GuideModalProps {
    onClose: () => void;
    defaultCourseId?: string;
    onOpenIngest: (tab: IngestTab) => void;
}

function quoteArg(value: string): string {
    const clean = value.trim();
    if (!clean) return '""';
    if (/^[a-zA-Z0-9._/:=-]+$/.test(clean)) return clean;
    return `"${clean.replace(/\\/g, "\\\\").replace(/"/g, '\\"')}"`;
}

interface CommandBoxProps {
    label: string;
    command: string;
    copyKey: string;
    copiedKey: string | null;
    onCopy: (key: string, text: string) => void;
    note?: string;
}

function CommandBox({
    label,
    command,
    copyKey,
    copiedKey,
    onCopy,
    note,
}: CommandBoxProps) {
    const isCopied = copiedKey === copyKey;
    return (
        <div className="guide-cmd">
            <div className="guide-cmd__head">
                <span className="guide-cmd__label">{label}</span>
                <button
                    type="button"
                    className={`btn-ghost btn-sm ${isCopied ? "btn-chip--correct" : ""}`}
                    onClick={() => onCopy(copyKey, command)}
                >
                    {isCopied ? (
                        <>
                            <Check size={13} aria-hidden="true" />
                            Đã copy
                        </>
                    ) : (
                        <>
                            <Copy size={13} aria-hidden="true" />
                            Copy
                        </>
                    )}
                </button>
            </div>
            <pre className="guide-cmd__code">
                <code>{command}</code>
            </pre>
            {note ? <p className="guide-cmd__note">{note}</p> : null}
        </div>
    );
}

export function GuideModal({
    onClose,
    defaultCourseId,
    onOpenIngest,
}: GuideModalProps) {
    const [tab, setTab] = useState<GuideTab>("pdf");
    const [courseId, setCourseId] = useState(defaultCourseId ?? "my-course");
    const [title, setTitle] = useState("Tên môn học");
    const [lang, setLang] = useState<"vi" | "en">("vi");
    const [withConnections, setWithConnections] = useState(true);
    const [lessonId, setLessonId] = useState("lesson-01");
    const [jsonPath, setJsonPath] = useState("path/to/lesson.json");
    const [copiedKey, setCopiedKey] = useState<string | null>(null);
    const timerRef = useRef<number | null>(null);

    useEffect(() => {
        const onKeyDown = (event: KeyboardEvent) => {
            if (event.key === "Escape") onClose();
        };
        window.addEventListener("keydown", onKeyDown);
        return () => {
            window.removeEventListener("keydown", onKeyDown);
            if (timerRef.current !== null) {
                window.clearTimeout(timerRef.current);
            }
        };
    }, [onClose]);

    const handleCopy = (key: string, text: string) => {
        void navigator.clipboard
            .writeText(text)
            .then(() => {
                setCopiedKey(key);
                if (timerRef.current !== null) {
                    window.clearTimeout(timerRef.current);
                }
                timerRef.current = window.setTimeout(() => {
                    setCopiedKey((prev) => (prev === key ? null : prev));
                }, 1800);
            })
            .catch(() => {
                // Ignore clipboard errors on restricted origins
            });
    };

    const safeCourseId = courseId.trim() || "my-course";
    const safeLessonId = lessonId.trim() || "lesson-01";

    const packCommand = useMemo(() => {
        const parts = [
            "uv run clutched pack",
            `--course ${quoteArg(safeCourseId)}`,
            `--title ${quoteArg(title.trim() || safeCourseId)}`,
            `--lang ${lang}`,
        ];
        if (withConnections) parts.push("--with-connections");
        return parts.join(" ");
    }, [safeCourseId, title, lang, withConnections]);

    const importCommand = useMemo(() => {
        return [
            "uv run clutched import",
            `--course ${quoteArg(safeCourseId)}`,
            `--lesson ${quoteArg(safeLessonId)}`,
            `--file ${quoteArg(jsonPath.trim() || "path/to/lesson.json")}`,
        ].join(" ");
    }, [safeCourseId, safeLessonId, jsonPath]);

    const schemaTemplate = useMemo(() => {
        const sample = {
            id: safeLessonId,
            order: 1,
            title: "Lesson Title",
            summary:
                "One or two sentences summarizing what this lesson covers.",
            exam_weight: "high",
            source_refs: [{ file_id: "Tên file gốc.pdf", pages: [1, 2, 3] }],
            blocks: [
                {
                    title: "Core Concept Title",
                    origin: "from_slide",
                    intuition: "Plain-language mental model before formulas.",
                    summary_md:
                        "Markdown + LaTeX inline ($x^2$) or block ($$...$$).",
                    worked_example_md: null,
                    exam_pitfall: null,
                    source_refs: [{ file_id: "Tên file gốc.pdf", pages: [1] }],
                },
            ],
            formulas: [
                {
                    id: `${safeLessonId}-f1`,
                    lesson_id: safeLessonId,
                    name: "Formula Name",
                    latex: "\\frac{a}{b}",
                    variables_md: "- $a$: numerator\n- $b$: denominator",
                    when_to_use: "Cue telling you when to apply this formula.",
                    source_refs: [{ file_id: "Tên file gốc.pdf", pages: [2] }],
                },
            ],
            glossary: [
                {
                    id: `${safeLessonId}-g1`,
                    lesson_id: safeLessonId,
                    term_en: "Term in English",
                    term_vi: "Thuật ngữ tiếng Việt",
                    definition: "Short, exam-ready definition.",
                    source_refs: [{ file_id: "Tên file gốc.pdf", pages: [1] }],
                },
            ],
            questions: [
                {
                    id: `${safeLessonId}-q1`,
                    lesson_id: safeLessonId,
                    kind: "mcq",
                    difficulty: "medium",
                    prompt_md: "Question text supporting Markdown and $LaTeX$?",
                    options: ["Option A", "Option B", "Option C", "Option D"],
                    correct_option_index: 0,
                    answer_md: "Option A",
                    solution_steps_md: "Step-by-step explanation.",
                    source_refs: [{ file_id: "Tên file gốc.pdf", pages: [3] }],
                },
            ],
        };
        return JSON.stringify(sample, null, 4);
    }, [safeLessonId]);

    const sampleCommands = [
        "uv run clutched import --course sample-course --lesson sample-01 --file spec/sample_lesson.json",
        'uv run clutched pack --course sample-course --title "Clutched Sample Course" --lang en',
    ].join("\n");

    return (
        <div className="modal-backdrop" onClick={onClose} role="presentation">
            <div
                className="card modal-card modal-card--wide"
                role="dialog"
                aria-modal="true"
                aria-labelledby="guide-modal-title"
                onClick={(event) => event.stopPropagation()}
            >
                <div className="modal-head">
                    <div>
                        <p className="eyebrow">
                            Hướng dẫn &amp; lệnh tương tác
                        </p>
                        <h2 id="guide-modal-title">Cách dùng Clutched</h2>
                    </div>
                    <button
                        type="button"
                        className="btn-icon"
                        onClick={onClose}
                        aria-label="Đóng hướng dẫn"
                    >
                        <X size={18} aria-hidden="true" />
                    </button>
                </div>

                <div
                    className="guide-tabs"
                    role="tablist"
                    aria-label="Guide sections"
                >
                    <button
                        type="button"
                        role="tab"
                        aria-selected={tab === "pdf"}
                        className={`pill-btn ${tab === "pdf" ? "pill-btn--active" : ""}`}
                        onClick={() => setTab("pdf")}
                    >
                        <FolderUp size={14} aria-hidden="true" />
                        1. Luồng PDF (Mặc định)
                    </button>
                    <button
                        type="button"
                        role="tab"
                        aria-selected={tab === "json"}
                        className={`pill-btn ${tab === "json" ? "pill-btn--active" : ""}`}
                        onClick={() => setTab("json")}
                    >
                        <FileJson size={14} aria-hidden="true" />
                        2. Import JSON (Model ngoài)
                    </button>
                    <button
                        type="button"
                        role="tab"
                        aria-selected={tab === "rules"}
                        className={`pill-btn ${tab === "rules" ? "pill-btn--active" : ""}`}
                        onClick={() => setTab("rules")}
                    >
                        <BookOpen size={14} aria-hidden="true" />
                        Quy tắc &amp; Đọc web
                    </button>
                    <button
                        type="button"
                        role="tab"
                        aria-selected={tab === "dev"}
                        className={`pill-btn ${tab === "dev" ? "pill-btn--active" : ""}`}
                        onClick={() => setTab("dev")}
                    >
                        <Wrench size={14} aria-hidden="true" />
                        Lệnh Web &amp; Test
                    </button>
                </div>

                <div className="modal-body">
                    {tab === "pdf" ? (
                        <>
                            <div className="guide-callout">
                                <strong>Nguyên tắc luồng mặc định:</strong> Chỉ
                                cần đưa thẳng file hoặc folder <code>.pdf</code>{" "}
                                — chấp nhận tên tiếng Việt có dấu, khoảng trắng,
                                thư mục con lồng nhau, PDF text lẫn PDF
                                scan/ảnh. Việc chuẩn hóa tên, đọc nội dung, gộp
                                trang và map link nguồn là trách nhiệm của hệ
                                thống.
                            </div>

                            <div className="hero-actions">
                                <button
                                    type="button"
                                    className="btn-primary btn-sm"
                                    onClick={() => onOpenIngest("pdf")}
                                >
                                    <FolderUp size={14} aria-hidden="true" />
                                    Mở Upload PDF ngay
                                </button>
                            </div>

                            <section className="guide-section">
                                <h3>Bắt buộc vs Hệ thống tự lo</h3>
                                <ul className="guide-list">
                                    <li>
                                        <CheckCircle2
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        <span>
                                            <strong>User bắt buộc:</strong>{" "}
                                            Upload/chọn đúng file{" "}
                                            <code>.pdf</code> vào đầu vào Upload
                                            PDF (tách riêng khỏi ô Import JSON).
                                        </span>
                                    </li>
                                    <li>
                                        <Terminal
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        <span>
                                            <strong>Hệ thống tự lo:</strong>{" "}
                                            Chuẩn hóa Unicode NFC, giữ nguyên
                                            cấu trúc thư mục con &amp; tên gốc
                                            có dấu, tách text/OCR từng trang
                                            (nếu máy có <code>pymupdf</code> /{" "}
                                            <code>tesseract</code>) và cập nhật{" "}
                                            <code>course.json</code> +{" "}
                                            <code>index.json</code>.
                                        </span>
                                    </li>
                                </ul>

                                <CommandBox
                                    label="Bật local API để upload PDF & tự trích xuất text/OCR"
                                    command="uv run python scripts/local_server.py"
                                    copyKey="local-api"
                                    copiedKey={copiedKey}
                                    onCopy={handleCopy}
                                    note="Nếu server báo chưa có engine đọc PDF, cài thêm: uv add pymupdf"
                                />
                            </section>

                            <section className="guide-section">
                                <h3>
                                    Tạo nhanh lệnh đóng gói môn thủ công (CLI
                                    Pack)
                                </h3>
                                <div className="guide-form-grid">
                                    <label className="guide-field">
                                        <span>Course ID</span>
                                        <input
                                            type="text"
                                            className="input"
                                            value={courseId}
                                            onChange={(event) =>
                                                setCourseId(event.target.value)
                                            }
                                            placeholder="data-mining"
                                        />
                                    </label>
                                    <label className="guide-field">
                                        <span>Tên môn hiển thị</span>
                                        <input
                                            type="text"
                                            className="input"
                                            value={title}
                                            onChange={(event) =>
                                                setTitle(event.target.value)
                                            }
                                            placeholder="Khai phá dữ liệu"
                                        />
                                    </label>
                                    <label className="guide-field">
                                        <span>Ngôn ngữ</span>
                                        <select
                                            className="select"
                                            value={lang}
                                            onChange={(event) =>
                                                setLang(
                                                    event.target.value as
                                                        | "vi"
                                                        | "en",
                                                )
                                            }
                                        >
                                            <option value="vi">
                                                vi (Tiếng Việt)
                                            </option>
                                            <option value="en">
                                                en (English)
                                            </option>
                                        </select>
                                    </label>
                                    <label className="guide-checkbox">
                                        <input
                                            type="checkbox"
                                            checked={withConnections}
                                            onChange={(event) =>
                                                setWithConnections(
                                                    event.target.checked,
                                                )
                                            }
                                        />
                                        <span>
                                            Thêm <code>--with-connections</code>
                                        </span>
                                    </label>
                                </div>

                                <CommandBox
                                    label="Đóng gói môn ra web/public/courses/ & cập nhật index.json"
                                    command={packCommand}
                                    copyKey="pdf-pack"
                                    copiedKey={copiedKey}
                                    onCopy={handleCopy}
                                    note="Đóng gói xong chỉ cần F5 trình duyệt là nhận bản mới (cache đang tắt)."
                                />
                            </section>
                        </>
                    ) : null}

                    {tab === "json" ? (
                        <>
                            <div className="guide-callout">
                                <strong>Dành cho model ngoài (BYO LLM):</strong>{" "}
                                Tự do dùng bất kỳ model và prompt nào bên ngoài.
                                Đầu vào ở đây tách riêng khỏi luồng PDF và chỉ
                                cần{" "}
                                <strong>
                                    file JSON đúng schema 1.0 cuối cùng
                                </strong>
                                .
                            </div>

                            <div className="hero-actions">
                                <button
                                    type="button"
                                    className="btn-primary btn-sm"
                                    onClick={() => onOpenIngest("json")}
                                >
                                    <FileJson size={14} aria-hidden="true" />
                                    Mở Import JSON ngay
                                </button>
                            </div>

                            <section className="guide-section">
                                <h3>Tạo nhanh lệnh Import &amp; Pack (CLI)</h3>
                                <div className="guide-form-grid">
                                    <label className="guide-field">
                                        <span>Course ID</span>
                                        <input
                                            type="text"
                                            className="input"
                                            value={courseId}
                                            onChange={(event) =>
                                                setCourseId(event.target.value)
                                            }
                                        />
                                    </label>
                                    <label className="guide-field">
                                        <span>
                                            Lesson ID (giữ cố định khi update)
                                        </span>
                                        <input
                                            type="text"
                                            className="input"
                                            value={lessonId}
                                            onChange={(event) =>
                                                setLessonId(event.target.value)
                                            }
                                        />
                                    </label>
                                    <label className="guide-field guide-field--full">
                                        <span>Đường dẫn file JSON</span>
                                        <input
                                            type="text"
                                            className="input"
                                            value={jsonPath}
                                            onChange={(event) =>
                                                setJsonPath(event.target.value)
                                            }
                                            placeholder="path/to/lesson.json"
                                        />
                                    </label>
                                </div>

                                <CommandBox
                                    label="1. Import 1 bài học từ file JSON"
                                    command={importCommand}
                                    copyKey="json-import"
                                    copiedKey={copiedKey}
                                    onCopy={handleCopy}
                                />
                                <CommandBox
                                    label="2. Pack lại môn học sau khi import"
                                    command={packCommand}
                                    copyKey="json-pack"
                                    copiedKey={copiedKey}
                                    onCopy={handleCopy}
                                />
                            </section>

                            <section className="guide-section">
                                <h3>Ràng buộc bắt buộc của JSON đầu vào</h3>
                                <ul className="guide-list">
                                    <li>
                                        <CheckCircle2
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        <span>
                                            <code>source_refs[].pages</code>{" "}
                                            đánh số từ <code>1</code>;{" "}
                                            <code>file_id</code> phải khớp tên
                                            file PDF nếu gắn nguồn.
                                        </span>
                                    </li>
                                    <li>
                                        <CheckCircle2
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        <span>
                                            <code>correct_option_index</code>{" "}
                                            đánh số từ <code>0</code> (
                                            <code>0</code> = A, <code>1</code> =
                                            B...).
                                        </span>
                                    </li>
                                    <li>
                                        <CheckCircle2
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        <span>
                                            LaTeX trong chuỗi JSON escape gạch
                                            chéo thành <code>\\</code> (vd{" "}
                                            <code>
                                                \\frac&#123;a&#125;&#123;b&#125;
                                            </code>
                                            ).
                                        </span>
                                    </li>
                                    <li>
                                        <CheckCircle2
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        <span>
                                            Giữ nguyên <code>lesson.id</code> và{" "}
                                            <code>question.id</code> giữa các
                                            lần cập nhật để không mất tiến độ đã
                                            lưu.
                                        </span>
                                    </li>
                                </ul>

                                <CommandBox
                                    label="Khung JSON Schema 1.0 (Copy dán kèm prompt cho model ngoài)"
                                    command={schemaTemplate}
                                    copyKey="json-schema"
                                    copiedKey={copiedKey}
                                    onCopy={handleCopy}
                                />
                            </section>
                        </>
                    ) : null}

                    {tab === "rules" ? (
                        <>
                            <section className="guide-section">
                                <h3>Các mục trong mỗi môn học</h3>
                                <ul className="guide-list">
                                    <li>
                                        <BookOpen
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        <span>
                                            <strong>
                                                Overview &amp; Lessons:
                                            </strong>{" "}
                                            Đọc theo block kèm Intuition, ví dụ
                                            có lời giải và cảnh báo Exam
                                            Pitfall.
                                        </span>
                                    </li>
                                    <li>
                                        <FlaskConical
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        <span>
                                            <strong>Formulas:</strong> Lọc công
                                            thức theo bài hoặc tên biến, copy
                                            LaTeX thô 1 click.
                                        </span>
                                    </li>
                                    <li>
                                        <Layers size={15} aria-hidden="true" />
                                        <span>
                                            <strong>Glossary:</strong> Chuyển
                                            giữa danh sách tra cứu và thẻ lật
                                            Flashcards.
                                        </span>
                                    </li>
                                    <li>
                                        <HelpCircle
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        <span>
                                            <strong>Practice:</strong> MCQ chấm
                                            tự động; Calculation có ô nháp và
                                            nút tự đánh giá.
                                        </span>
                                    </li>
                                    <li>
                                        <GitBranch
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        <span>
                                            <strong>Connections:</strong> Nhảy
                                            giữa bài nền tảng, mở rộng và đối
                                            chiếu.
                                        </span>
                                    </li>
                                </ul>
                            </section>

                            <section className="guide-section">
                                <h3>Ý nghĩa chấm màu &amp; nguồn PDF</h3>
                                <div className="guide-legend">
                                    <div className="guide-legend__item">
                                        <span
                                            className="weight-dot weight-dot--high"
                                            aria-hidden="true"
                                        />
                                        <span>Cam: Ưu tiên cao</span>
                                    </div>
                                    <div className="guide-legend__item">
                                        <span
                                            className="weight-dot weight-dot--medium"
                                            aria-hidden="true"
                                        />
                                        <span>Xanh: Trung bình</span>
                                    </div>
                                    <div className="guide-legend__item">
                                        <span
                                            className="weight-dot weight-dot--low"
                                            aria-hidden="true"
                                        />
                                        <span>Xám: Thấp</span>
                                    </div>
                                </div>
                                <p className="guide-note">
                                    <strong>From slide</strong> là nội dung bám
                                    sát tài liệu gốc;{" "}
                                    <strong>AI expanded</strong> là phần giải
                                    thích trực giác/mở rộng. Bấm bất kỳ pill{" "}
                                    <FileText size={12} aria-hidden="true" />{" "}
                                    nguồn PDF nào sẽ mở thẳng file ở trang tham
                                    chiếu đầu tiên.
                                </p>
                            </section>

                            <section className="guide-section">
                                <h3>Lưu tiến độ</h3>
                                <p className="guide-note">
                                    Trạng thái hoàn thành bài học và đáp án làm
                                    bài chỉ lưu trong <code>localStorage</code>{" "}
                                    của <strong>trình duyệt hiện tại</strong>{" "}
                                    (xóa dữ liệu site hoặc đổi trình duyệt sẽ
                                    mất). Khi re-pack mà giữ nguyên ID, tiến độ
                                    cũ vẫn khớp nguyên.
                                </p>
                            </section>
                        </>
                    ) : null}

                    {tab === "dev" ? (
                        <section className="guide-section">
                            <h3>Lệnh chạy, kiểm tra &amp; dữ liệu mẫu</h3>
                            <CommandBox
                                label="Bật local API xử lý upload PDF & import JSON"
                                command="uv run python scripts/local_server.py"
                                copyKey="dev-api"
                                copiedKey={copiedKey}
                                onCopy={handleCopy}
                            />
                            <CommandBox
                                label="Chạy web dev server"
                                command="cd web && npm run dev"
                                copyKey="web-dev"
                                copiedKey={copiedKey}
                                onCopy={handleCopy}
                            />
                            <CommandBox
                                label="Kiểm tra Lint & Build trước khi commit"
                                command="cd web && npm run lint && npm run build"
                                copyKey="web-check"
                                copiedKey={copiedKey}
                                onCopy={handleCopy}
                            />
                            <CommandBox
                                label="Publish tạm môn mẫu để test toàn bộ giao diện"
                                command={sampleCommands}
                                copyKey="sample-add"
                                copiedKey={copiedKey}
                                onCopy={handleCopy}
                            />
                            <CommandBox
                                label="Xóa môn mẫu sau khi test xong"
                                command="rm -rf courses/sample-course web/public/courses/sample-course"
                                copyKey="sample-rm"
                                copiedKey={copiedKey}
                                onCopy={handleCopy}
                            />
                        </section>
                    ) : null}
                </div>
            </div>
        </div>
    );
}
