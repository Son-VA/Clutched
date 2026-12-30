import {
    AlertTriangle,
    CheckCircle2,
    Download,
    FileJson,
    FileText,
    FolderUp,
    Loader2,
    Trash2,
    Upload,
    X,
} from "lucide-react";
import { type DragEvent, useEffect, useMemo, useRef, useState } from "react";
import { coursePath, navigateTo } from "../lib/router";
import { slugifyCourseId, validateImportJson } from "../lib/validate";
import type { Language } from "../types/course";

export type IngestTab = "pdf" | "json";

interface ServerCapabilities {
    pdf_engine: string;
    ocr_ready: boolean;
}

interface SavedPdfResult {
    file_id: string;
    size_bytes: number;
    page_count: number;
    text_pages: number;
    ocr_pages: number;
    needs_ocr_pages: number;
    draft_status: string;
    warnings: string[];
}

interface IngestModalProps {
    initialTab: IngestTab;
    defaultCourseId?: string;
    defaultTitle?: string;
    defaultLanguage?: Language;
    knownPdfFiles?: string[];
    onClose: () => void;
    onSuccess: (courseId: string) => void;
}

interface SelectedPdf {
    file: File;
    relPath: string;
}

async function readDroppedEntries(
    dataTransfer: DataTransfer,
): Promise<SelectedPdf[]> {
    const items = Array.from(dataTransfer.items);
    const entries = items
        .map((item) => item.webkitGetAsEntry())
        .filter((entry): entry is FileSystemEntry => entry !== null);

    if (entries.length === 0) {
        return Array.from(dataTransfer.files).map((file) => ({
            file,
            relPath: file.name,
        }));
    }

    const collected: SelectedPdf[] = [];

    const walk = async (
        entry: FileSystemEntry,
        prefix: string,
    ): Promise<void> => {
        const currentPath = prefix ? `${prefix}/${entry.name}` : entry.name;
        if (entry.isFile) {
            const fileEntry = entry as FileSystemFileEntry;
            const file = await new Promise<File>((resolve, reject) => {
                fileEntry.file(resolve, reject);
            });
            collected.push({ file, relPath: currentPath });
        } else if (entry.isDirectory) {
            const dirEntry = entry as FileSystemDirectoryEntry;
            const reader = dirEntry.createReader();
            let batch: FileSystemEntry[] = [];
            do {
                batch = await new Promise<FileSystemEntry[]>(
                    (resolve, reject) => {
                        reader.readEntries(resolve, reject);
                    },
                );
                for (const child of batch) {
                    await walk(child, currentPath);
                }
            } while (batch.length > 0);
        }
    };

    for (const entry of entries) {
        await walk(entry, "");
    }
    return collected;
}

function formatBytes(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

const IMPORT_MODE_LABELS: Record<string, string> = {
    course_pack: "đã cập nhật toàn bộ môn",
    lesson_updated: "đã cập nhật bài học",
    lesson_added: "đã thêm bài học mới",
};

export function IngestModal({
    initialTab,
    defaultCourseId,
    defaultTitle,
    defaultLanguage = "vi",
    knownPdfFiles,
    onClose,
    onSuccess,
}: IngestModalProps) {
    const [tab, setTab] = useState<IngestTab>(initialTab);
    const [courseTitle, setCourseTitle] = useState(defaultTitle ?? "");
    const [courseId, setCourseId] = useState(defaultCourseId ?? "");
    const [idTouched, setIdTouched] = useState(Boolean(defaultCourseId));
    const [lang, setLang] = useState<Language>(defaultLanguage);
    const [createDrafts, setCreateDrafts] = useState(true);

    const [serverStatus, setServerStatus] = useState<
        "checking" | "online" | "offline"
    >("checking");
    const [caps, setCaps] = useState<ServerCapabilities | null>(null);

    const [pdfs, setPdfs] = useState<SelectedPdf[]>([]);
    const [dropNotice, setDropNotice] = useState<string | null>(null);
    const [isDragging, setIsDragging] = useState(false);
    const [submitting, setSubmitting] = useState(false);
    const [submitError, setSubmitError] = useState<string | null>(null);
    const [uploadReport, setUploadReport] = useState<{
        courseId: string;
        saved: SavedPdfResult[];
        skipped: string[];
    } | null>(null);

    const [jsonText, setJsonText] = useState("");
    const [jsonSuccess, setJsonSuccess] = useState<{
        courseId: string;
        mode: string;
        warnings: string[];
    } | null>(null);

    const folderInputRef = useRef<HTMLInputElement | null>(null);
    const fileInputRef = useRef<HTMLInputElement | null>(null);
    const jsonInputRef = useRef<HTMLInputElement | null>(null);

    useEffect(() => {
        if (folderInputRef.current) {
            folderInputRef.current.setAttribute("webkitdirectory", "");
            folderInputRef.current.setAttribute("directory", "");
        }
    }, [tab]);

    useEffect(() => {
        const onKeyDown = (event: KeyboardEvent) => {
            if (event.key === "Escape") onClose();
        };
        window.addEventListener("keydown", onKeyDown);
        return () => window.removeEventListener("keydown", onKeyDown);
    }, [onClose]);

    useEffect(() => {
        const controller = new AbortController();
        fetch("/api/health", { signal: controller.signal, cache: "no-store" })
            .then(async (resp) => {
                if (!resp.ok) throw new Error("offline");
                const data = (await resp.json()) as {
                    ok?: boolean;
                    capabilities?: ServerCapabilities;
                };
                if (!data.ok) throw new Error("offline");
                setCaps(data.capabilities ?? null);
                setServerStatus("online");
            })
            .catch(() => {
                if (!controller.signal.aborted) {
                    setServerStatus("offline");
                }
            });
        return () => controller.abort();
    }, []);

    const validation = useMemo(
        () => validateImportJson(jsonText, knownPdfFiles),
        [jsonText, knownPdfFiles],
    );

    const handleTitleChange = (value: string) => {
        setCourseTitle(value);
        if (!idTouched) {
            setCourseId(slugifyCourseId(value));
        }
    };

    const addSelectedFiles = (incoming: SelectedPdf[]) => {
        const onlyPdf = incoming.filter((item) =>
            item.relPath.toLowerCase().endsWith(".pdf"),
        );
        const ignored = incoming.length - onlyPdf.length;
        setDropNotice(
            ignored > 0 ? `Đã bỏ qua ${ignored} file không phải .pdf.` : null,
        );
        setUploadReport(null);
        setSubmitError(null);

        if (onlyPdf.length > 0 && !courseTitle.trim()) {
            const firstRel = onlyPdf[0].relPath.normalize("NFC");
            const inferred = firstRel.includes("/")
                ? firstRel.split("/")[0]
                : firstRel.replace(/\.pdf$/i, "");
            if (inferred) {
                setCourseTitle(inferred);
                if (!idTouched) {
                    setCourseId(slugifyCourseId(inferred));
                }
            }
        }

        setPdfs((prev) => {
            const map = new Map<string, SelectedPdf>();
            for (const item of prev)
                map.set(item.relPath.normalize("NFC"), item);
            for (const item of onlyPdf) {
                const key = item.relPath.normalize("NFC");
                map.set(key, { file: item.file, relPath: key });
            }
            return Array.from(map.values());
        });
    };

    const handleDropPdf = async (event: DragEvent<HTMLDivElement>) => {
        event.preventDefault();
        setIsDragging(false);
        const dropped = await readDroppedEntries(event.dataTransfer);
        addSelectedFiles(dropped);
    };

    const handlePickJson = (file: File | undefined) => {
        if (!file) return;
        setJsonSuccess(null);
        setSubmitError(null);
        file.text()
            .then((text) => setJsonText(text))
            .catch(() => setSubmitError("Không đọc được file JSON."));
    };

    const handleUploadSubmit = async () => {
        const finalId =
            slugifyCourseId(courseId) || slugifyCourseId(courseTitle);
        if (!finalId) {
            setSubmitError("Nhập tên môn học trước khi tải lên.");
            return;
        }
        if (pdfs.length === 0) {
            setSubmitError("Chưa chọn file PDF nào.");
            return;
        }
        setSubmitting(true);
        setSubmitError(null);
        setUploadReport(null);

        try {
            const form = new FormData();
            form.append("course_id", finalId);
            form.append("title", courseTitle.trim() || finalId);
            form.append("language", lang);
            form.append(
                "create_draft_lessons",
                createDrafts ? "true" : "false",
            );
            for (const item of pdfs) {
                form.append("files", item.file, item.file.name);
                form.append("relpaths", item.relPath);
            }

            const resp = await fetch("/api/upload-pdfs", {
                method: "POST",
                body: form,
            });
            const data = (await resp.json()) as {
                ok?: boolean;
                error?: string;
                course_id?: string;
                saved_files?: SavedPdfResult[];
                skipped?: string[];
            };
            if (!resp.ok || !data.ok) {
                throw new Error(data.error ?? "Tải file lên không thành công.");
            }
            const targetId = data.course_id ?? finalId;
            setUploadReport({
                courseId: targetId,
                saved: data.saved_files ?? [],
                skipped: data.skipped ?? [],
            });
            setPdfs([]);
            onSuccess(targetId);
        } catch (err) {
            setSubmitError(
                err instanceof Error
                    ? err.message
                    : "Tải file lên không thành công.",
            );
        } finally {
            setSubmitting(false);
        }
    };

    const handleImportSubmit = async () => {
        const finalId =
            slugifyCourseId(courseId) || slugifyCourseId(courseTitle);
        if (!finalId) {
            setSubmitError("Nhập tên môn học trước khi lưu.");
            return;
        }
        if (!validation.ok || !validation.parsed) {
            setSubmitError("Sửa hết các lỗi được báo bên dưới trước khi lưu.");
            return;
        }

        setSubmitting(true);
        setSubmitError(null);
        setJsonSuccess(null);

        try {
            const resp = await fetch("/api/import-json", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    course_id: finalId,
                    title: courseTitle.trim() || undefined,
                    language: lang,
                    payload: validation.parsed,
                }),
            });
            const data = (await resp.json()) as {
                ok?: boolean;
                error?: string;
                errors?: string[];
                warnings?: string[];
                course_id?: string;
                mode?: string;
            };
            if (!resp.ok || !data.ok) {
                const detail = data.errors?.length
                    ? data.errors.join(" | ")
                    : data.error;
                throw new Error(detail ?? "Không thể lưu file JSON.");
            }
            const targetId = data.course_id ?? finalId;
            setJsonSuccess({
                courseId: targetId,
                mode: data.mode ?? "imported",
                warnings: data.warnings ?? [],
            });
            onSuccess(targetId);
        } catch (err) {
            setSubmitError(
                err instanceof Error ? err.message : "Không thể lưu file JSON.",
            );
        } finally {
            setSubmitting(false);
        }
    };

    const handleDownloadJson = () => {
        if (!validation.parsed) return;
        const blob = new Blob([JSON.stringify(validation.parsed, null, 4)], {
            type: "application/json",
        });
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = `${validation.kind === "course" ? "course" : "lesson"}.checked.json`;
        anchor.click();
        URL.revokeObjectURL(url);
    };

    const openTargetCourse = (targetId: string) => {
        navigateTo(coursePath(targetId, "overview"));
        onClose();
    };

    return (
        <div className="modal-backdrop" onClick={onClose} role="presentation">
            <div
                className="card modal-card modal-card--wide"
                role="dialog"
                aria-modal="true"
                aria-labelledby="ingest-modal-title"
                onClick={(event) => event.stopPropagation()}
            >
                <div className="modal-head">
                    <div>
                        <p className="eyebrow">Tải lên tài liệu</p>
                        <h2 id="ingest-modal-title">
                            Thêm tài liệu vào Clutched
                        </h2>
                    </div>
                    <button
                        type="button"
                        className="btn-icon"
                        onClick={onClose}
                        aria-label="Đóng"
                    >
                        <X size={18} aria-hidden="true" />
                    </button>
                </div>

                <div
                    className="guide-tabs"
                    role="tablist"
                    aria-label="Cách thêm tài liệu"
                >
                    <button
                        type="button"
                        role="tab"
                        aria-selected={tab === "pdf"}
                        className={`pill-btn ${tab === "pdf" ? "pill-btn--active" : ""}`}
                        onClick={() => {
                            setTab("pdf");
                            setSubmitError(null);
                        }}
                    >
                        <FolderUp size={14} aria-hidden="true" />
                        Upload PDF
                    </button>
                    <button
                        type="button"
                        role="tab"
                        aria-selected={tab === "json"}
                        className={`pill-btn ${tab === "json" ? "pill-btn--active" : ""}`}
                        onClick={() => {
                            setTab("json");
                            setSubmitError(null);
                        }}
                    >
                        <FileJson size={14} aria-hidden="true" />
                        Import JSON
                    </button>
                </div>

                <div className="modal-body">
                    {serverStatus === "offline" ? (
                        <div className="ingest-banner ingest-banner--warn">
                            <AlertTriangle size={16} aria-hidden="true" />
                            <div className="ingest-banner__body">
                                <strong>
                                    Chưa kết nối được dịch vụ xử lý tài liệu.
                                </strong>{" "}
                                {tab === "pdf"
                                    ? "Vui lòng thử lại sau ít phút hoặc báo người quản trị bật dịch vụ tải lên."
                                    : "Bạn vẫn có thể kiểm tra lỗi và tải file JSON về máy ngay lúc này."}
                            </div>
                        </div>
                    ) : serverStatus === "online" && caps && tab === "pdf" ? (
                        <div className="ingest-banner ingest-banner--info">
                            <CheckCircle2 size={16} aria-hidden="true" />
                            <div className="ingest-banner__body">
                                {caps.ocr_ready
                                    ? "Sẵn sàng nhận file PDF (hỗ trợ cả file có chữ và file scan)."
                                    : caps.pdf_engine !== "none"
                                      ? "Sẵn sàng nhận file PDF. Hệ thống tự giữ tên gốc, thư mục con và tách nội dung chữ."
                                      : "Sẵn sàng lưu file PDF gốc để mở xem trực tiếp trên web."}
                            </div>
                        </div>
                    ) : null}

                    <div className="guide-form-grid">
                        <label className="guide-field">
                            <span>Tên môn học</span>
                            <input
                                type="text"
                                className="input"
                                value={courseTitle}
                                onChange={(event) =>
                                    handleTitleChange(event.target.value)
                                }
                                placeholder="Ví dụ: Khai phá dữ liệu"
                            />
                        </label>
                        <label className="guide-field">
                            <span>Ngôn ngữ</span>
                            <select
                                className="select"
                                value={lang}
                                onChange={(event) =>
                                    setLang(event.target.value as Language)
                                }
                            >
                                <option value="vi">Tiếng Việt</option>
                                <option value="en">English</option>
                            </select>
                        </label>
                        {tab === "pdf" ? (
                            <label className="guide-checkbox">
                                <input
                                    type="checkbox"
                                    checked={createDrafts}
                                    onChange={(event) =>
                                        setCreateDrafts(event.target.checked)
                                    }
                                />
                                <span>Tạo bài học nháp từ nội dung PDF</span>
                            </label>
                        ) : null}
                    </div>

                    <details className="guide-note">
                        <summary>Tùy chọn nâng cao (mã môn học)</summary>
                        <label
                            className="guide-field"
                            style={{ marginTop: "0.5rem" }}
                        >
                            <span>Mã môn (để trống hệ thống tự tạo)</span>
                            <input
                                type="text"
                                className="input"
                                value={courseId}
                                onChange={(event) => {
                                    setIdTouched(true);
                                    setCourseId(event.target.value);
                                }}
                                placeholder="khai-pha-du-lieu"
                            />
                        </label>
                    </details>

                    {tab === "pdf" ? (
                        <section className="guide-section">
                            <div
                                className={`dropzone ${isDragging ? "dropzone--active" : ""}`}
                                onDragOver={(event) => {
                                    event.preventDefault();
                                    setIsDragging(true);
                                }}
                                onDragLeave={() => setIsDragging(false)}
                                onDrop={(event) => void handleDropPdf(event)}
                            >
                                <Upload size={22} aria-hidden="true" />
                                <p>
                                    <strong>
                                        Kéo thả file hoặc cả thư mục PDF vào đây
                                    </strong>
                                </p>
                                <p className="dropzone__hint">
                                    Nhận mọi tên tiếng Việt có dấu, khoảng
                                    trắng, thư mục con, PDF có chữ lẫn PDF scan.
                                </p>
                                <div className="dropzone__buttons">
                                    <button
                                        type="button"
                                        className="btn-ghost btn-sm"
                                        onClick={() =>
                                            fileInputRef.current?.click()
                                        }
                                    >
                                        Chọn file PDF
                                    </button>
                                    <button
                                        type="button"
                                        className="btn-ghost btn-sm"
                                        onClick={() =>
                                            folderInputRef.current?.click()
                                        }
                                    >
                                        Chọn cả thư mục
                                    </button>
                                </div>
                                <input
                                    ref={fileInputRef}
                                    type="file"
                                    accept=".pdf,application/pdf"
                                    multiple
                                    hidden
                                    onChange={(event) => {
                                        const list = Array.from(
                                            event.target.files ?? [],
                                        ).map((file) => ({
                                            file,
                                            relPath: file.name,
                                        }));
                                        addSelectedFiles(list);
                                        event.target.value = "";
                                    }}
                                />
                                <input
                                    ref={folderInputRef}
                                    type="file"
                                    multiple
                                    hidden
                                    onChange={(event) => {
                                        const list = Array.from(
                                            event.target.files ?? [],
                                        ).map((file) => ({
                                            file,
                                            relPath:
                                                (
                                                    file as File & {
                                                        webkitRelativePath?: string;
                                                    }
                                                ).webkitRelativePath ||
                                                file.name,
                                        }));
                                        addSelectedFiles(list);
                                        event.target.value = "";
                                    }}
                                />
                            </div>

                            {dropNotice ? (
                                <p className="guide-note">{dropNotice}</p>
                            ) : null}

                            {pdfs.length > 0 ? (
                                <div className="file-queue">
                                    <div className="file-queue__head">
                                        <span>
                                            {pdfs.length} file PDF đã chọn
                                        </span>
                                        <button
                                            type="button"
                                            className="btn-ghost btn-sm"
                                            onClick={() => setPdfs([])}
                                        >
                                            Xóa danh sách
                                        </button>
                                    </div>
                                    <ul className="file-queue__list">
                                        {pdfs.map((item) => (
                                            <li key={item.relPath}>
                                                <FileText
                                                    size={14}
                                                    aria-hidden="true"
                                                />
                                                <span className="file-queue__name">
                                                    {item.relPath}
                                                </span>
                                                <span className="file-queue__size">
                                                    {formatBytes(
                                                        item.file.size,
                                                    )}
                                                </span>
                                                <button
                                                    type="button"
                                                    className="btn-icon file-queue__rm"
                                                    aria-label={`Bỏ ${item.relPath}`}
                                                    onClick={() =>
                                                        setPdfs((prev) =>
                                                            prev.filter(
                                                                (p) =>
                                                                    p.relPath !==
                                                                    item.relPath,
                                                            ),
                                                        )
                                                    }
                                                >
                                                    <Trash2
                                                        size={13}
                                                        aria-hidden="true"
                                                    />
                                                </button>
                                            </li>
                                        ))}
                                    </ul>
                                </div>
                            ) : null}

                            {submitError ? (
                                <div className="ingest-error">
                                    {submitError}
                                </div>
                            ) : null}

                            {uploadReport ? (
                                <div className="ingest-report">
                                    <div className="ingest-report__head">
                                        <strong>
                                            <CheckCircle2
                                                size={15}
                                                aria-hidden="true"
                                            />
                                            Đã lưu {uploadReport.saved.length}{" "}
                                            PDF
                                        </strong>
                                        <button
                                            type="button"
                                            className="btn-primary btn-sm"
                                            onClick={() =>
                                                openTargetCourse(
                                                    uploadReport.courseId,
                                                )
                                            }
                                        >
                                            Mở môn học
                                        </button>
                                    </div>
                                    <ul className="ingest-report__list">
                                        {uploadReport.saved.map((item) => (
                                            <li key={item.file_id}>
                                                <strong>{item.file_id}</strong>{" "}
                                                — {item.page_count} trang
                                                {item.text_pages > 0
                                                    ? `, ${item.text_pages} trang có chữ`
                                                    : ""}
                                                {item.ocr_pages > 0
                                                    ? `, ${item.ocr_pages} trang đã đọc từ ảnh`
                                                    : ""}
                                                {item.needs_ocr_pages > 0
                                                    ? `, ${item.needs_ocr_pages} trang scan`
                                                    : ""}
                                                {item.warnings.map((w, i) => (
                                                    <span
                                                        key={i}
                                                        className="ingest-report__warn"
                                                    >
                                                        {w}
                                                    </span>
                                                ))}
                                            </li>
                                        ))}
                                        {uploadReport.skipped.map((msg, i) => (
                                            <li
                                                key={`skip-${i}`}
                                                className="ingest-report__warn"
                                            >
                                                {msg}
                                            </li>
                                        ))}
                                    </ul>
                                </div>
                            ) : null}

                            <div className="modal-actions">
                                <button
                                    type="button"
                                    className="btn-primary"
                                    disabled={
                                        submitting ||
                                        pdfs.length === 0 ||
                                        serverStatus !== "online"
                                    }
                                    onClick={() => void handleUploadSubmit()}
                                >
                                    {submitting ? (
                                        <>
                                            <Loader2
                                                size={15}
                                                className="spin"
                                                aria-hidden="true"
                                            />
                                            Đang tải lên &amp; xử lý...
                                        </>
                                    ) : (
                                        <>
                                            <Upload
                                                size={15}
                                                aria-hidden="true"
                                            />
                                            Tải lên &amp; xử lý{" "}
                                            {pdfs.length > 0
                                                ? `${pdfs.length} PDF`
                                                : "PDF"}
                                        </>
                                    )}
                                </button>
                            </div>
                        </section>
                    ) : (
                        <section className="guide-section">
                            <div className="ingest-json-bar">
                                <button
                                    type="button"
                                    className="btn-ghost btn-sm"
                                    onClick={() =>
                                        jsonInputRef.current?.click()
                                    }
                                >
                                    <FileJson size={14} aria-hidden="true" />
                                    Chọn file .json
                                </button>
                                <input
                                    ref={jsonInputRef}
                                    type="file"
                                    accept=".json,application/json"
                                    hidden
                                    onChange={(event) => {
                                        handlePickJson(event.target.files?.[0]);
                                        event.target.value = "";
                                    }}
                                />
                                <span className="guide-note">
                                    Nhận file <code>.json</code> chứa 1 bài học
                                    hoặc toàn bộ môn học đã soạn sẵn.
                                </span>
                            </div>

                            <textarea
                                className="input json-textarea"
                                rows={10}
                                value={jsonText}
                                onChange={(event) => {
                                    setJsonText(event.target.value);
                                    setJsonSuccess(null);
                                    setSubmitError(null);
                                }}
                                placeholder="Dán nội dung file .json vào đây hoặc bấm Chọn file .json..."
                            />

                            {jsonText.trim() ? (
                                <div
                                    className={`validation-box ${validation.ok ? "validation-box--ok" : "validation-box--err"}`}
                                >
                                    <div className="validation-box__head">
                                        {validation.ok ? (
                                            <>
                                                <CheckCircle2
                                                    size={15}
                                                    aria-hidden="true"
                                                />
                                                <span>
                                                    Hợp lệ (
                                                    {validation.kind ===
                                                    "course"
                                                        ? "Toàn bộ môn"
                                                        : "1 bài học"}
                                                    ) —{" "}
                                                    {validation.stats.lessons}{" "}
                                                    bài ·{" "}
                                                    {validation.stats.blocks}{" "}
                                                    mục ·{" "}
                                                    {validation.stats.formulas}{" "}
                                                    công thức ·{" "}
                                                    {validation.stats.glossary}{" "}
                                                    thuật ngữ ·{" "}
                                                    {validation.stats.questions}{" "}
                                                    câu hỏi
                                                </span>
                                            </>
                                        ) : (
                                            <>
                                                <AlertTriangle
                                                    size={15}
                                                    aria-hidden="true"
                                                />
                                                <span>
                                                    File JSON có{" "}
                                                    {validation.errors.length}{" "}
                                                    lỗi cần sửa
                                                </span>
                                            </>
                                        )}
                                    </div>
                                    {validation.errors.length > 0 ? (
                                        <ul>
                                            {validation.errors
                                                .slice(0, 12)
                                                .map((err, i) => (
                                                    <li key={`err-${i}`}>
                                                        {err}
                                                    </li>
                                                ))}
                                        </ul>
                                    ) : null}
                                    {validation.warnings.length > 0 ? (
                                        <ul className="validation-box__warns">
                                            {validation.warnings
                                                .slice(0, 8)
                                                .map((warn, i) => (
                                                    <li key={`warn-${i}`}>
                                                        {warn}
                                                    </li>
                                                ))}
                                        </ul>
                                    ) : null}
                                </div>
                            ) : null}

                            {submitError ? (
                                <div className="ingest-error">
                                    {submitError}
                                </div>
                            ) : null}

                            {jsonSuccess ? (
                                <div className="ingest-report">
                                    <div className="ingest-report__head">
                                        <strong>
                                            <CheckCircle2
                                                size={15}
                                                aria-hidden="true"
                                            />
                                            Lưu thành công (
                                            {IMPORT_MODE_LABELS[
                                                jsonSuccess.mode
                                            ] ?? "đã cập nhật dữ liệu"}
                                            )
                                        </strong>
                                        <button
                                            type="button"
                                            className="btn-primary btn-sm"
                                            onClick={() =>
                                                openTargetCourse(
                                                    jsonSuccess.courseId,
                                                )
                                            }
                                        >
                                            Mở môn học
                                        </button>
                                    </div>
                                </div>
                            ) : null}

                            <div className="modal-actions">
                                {validation.ok ? (
                                    <button
                                        type="button"
                                        className="btn-ghost"
                                        onClick={handleDownloadJson}
                                    >
                                        <Download
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        Tải file đã kiểm tra
                                    </button>
                                ) : null}
                                <button
                                    type="button"
                                    className="btn-primary"
                                    disabled={
                                        submitting ||
                                        !validation.ok ||
                                        serverStatus !== "online"
                                    }
                                    onClick={() => void handleImportSubmit()}
                                >
                                    {submitting ? (
                                        <>
                                            <Loader2
                                                size={15}
                                                className="spin"
                                                aria-hidden="true"
                                            />
                                            Đang lưu...
                                        </>
                                    ) : (
                                        <>
                                            <FileJson
                                                size={15}
                                                aria-hidden="true"
                                            />
                                            Lưu vào thư viện
                                        </>
                                    )}
                                </button>
                            </div>
                        </section>
                    )}
                </div>
            </div>
        </div>
    );
}
