import {
    BookOpen,
    CheckCircle2,
    FileJson,
    FileText,
    FlaskConical,
    FolderUp,
    GitBranch,
    HelpCircle,
    Layers,
    X,
} from "lucide-react";
import { useEffect, useState } from "react";
import type { IngestTab } from "./IngestModal";

type GuideTab = "pdf" | "json" | "read";

interface GuideModalProps {
    onClose: () => void;
    defaultCourseId?: string;
    onOpenIngest: (tab: IngestTab) => void;
}

export function GuideModal({ onClose, onOpenIngest }: GuideModalProps) {
    const [tab, setTab] = useState<GuideTab>("pdf");

    useEffect(() => {
        const onKeyDown = (event: KeyboardEvent) => {
            if (event.key === "Escape") onClose();
        };
        window.addEventListener("keydown", onKeyDown);
        return () => window.removeEventListener("keydown", onKeyDown);
    }, [onClose]);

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
                        <p className="eyebrow">Hướng dẫn nhanh</p>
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
                    aria-label="Hướng dẫn"
                >
                    <button
                        type="button"
                        role="tab"
                        aria-selected={tab === "pdf"}
                        className={`pill-btn ${tab === "pdf" ? "pill-btn--active" : ""}`}
                        onClick={() => setTab("pdf")}
                    >
                        <FolderUp size={14} aria-hidden="true" />
                        Upload PDF
                    </button>
                    <button
                        type="button"
                        role="tab"
                        aria-selected={tab === "json"}
                        className={`pill-btn ${tab === "json" ? "pill-btn--active" : ""}`}
                        onClick={() => setTab("json")}
                    >
                        <FileJson size={14} aria-hidden="true" />
                        Import JSON
                    </button>
                    <button
                        type="button"
                        role="tab"
                        aria-selected={tab === "read"}
                        className={`pill-btn ${tab === "read" ? "pill-btn--active" : ""}`}
                        onClick={() => setTab("read")}
                    >
                        <BookOpen size={14} aria-hidden="true" />
                        Cách học trên web
                    </button>
                </div>

                <div className="modal-body">
                    {tab === "pdf" ? (
                        <section className="guide-section">
                            <div className="guide-callout">
                                Bạn chỉ cần kéo thả file hoặc cả thư mục{" "}
                                <code>.pdf</code> — hỗ trợ tên tiếng Việt có
                                dấu, khoảng trắng, thư mục con, PDF có chữ lẫn
                                PDF scan.
                            </div>

                            <ul className="guide-list">
                                <li>
                                    <CheckCircle2
                                        size={15}
                                        aria-hidden="true"
                                    />
                                    <span>
                                        <strong>Bước 1:</strong> Bấm{" "}
                                        <strong>Upload PDF</strong> và chọn file
                                        hoặc kéo thả cả thư mục môn học vào.
                                    </span>
                                </li>
                                <li>
                                    <CheckCircle2
                                        size={15}
                                        aria-hidden="true"
                                    />
                                    <span>
                                        <strong>Bước 2:</strong> Nhập tên môn
                                        (hoặc để hệ thống tự lấy theo tên thư
                                        mục / file).
                                    </span>
                                </li>
                                <li>
                                    <CheckCircle2
                                        size={15}
                                        aria-hidden="true"
                                    />
                                    <span>
                                        <strong>Bước 3:</strong> Bấm{" "}
                                        <strong>Tải lên &amp; xử lý</strong>. Hệ
                                        thống tự giữ tên gốc, tách nội dung theo
                                        trang và gắn link mở thẳng về PDF gốc.
                                    </span>
                                </li>
                            </ul>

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
                        </section>
                    ) : null}

                    {tab === "json" ? (
                        <section className="guide-section">
                            <div className="guide-callout">
                                Dùng khi bạn đã có sẵn file <code>.json</code>{" "}
                                chứa bài học hoặc toàn bộ môn học (ví dụ soạn từ
                                công cụ AI khác).
                            </div>

                            <ul className="guide-list">
                                <li>
                                    <CheckCircle2
                                        size={15}
                                        aria-hidden="true"
                                    />
                                    <span>
                                        Chọn file <code>.json</code> hoặc dán
                                        trực tiếp nội dung vào ô.
                                    </span>
                                </li>
                                <li>
                                    <CheckCircle2
                                        size={15}
                                        aria-hidden="true"
                                    />
                                    <span>
                                        Hệ thống tự kiểm tra lỗi định dạng và
                                        cho phép tải lại bản đã kiểm tra trước
                                        khi lưu.
                                    </span>
                                </li>
                                <li>
                                    <CheckCircle2
                                        size={15}
                                        aria-hidden="true"
                                    />
                                    <span>
                                        Lưu ý nhỏ nếu tự tạo file: số trang tính
                                        từ <code>1</code>, đáp án trắc nghiệm
                                        tính từ <code>0</code> (A = 0, B =
                                        1...), công thức toán escape dấu{" "}
                                        <code>\</code> đúng chuẩn JSON.
                                    </span>
                                </li>
                            </ul>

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
                        </section>
                    ) : null}

                    {tab === "read" ? (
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
                                                Tổng quan &amp; Bài học:
                                            </strong>{" "}
                                            Đọc theo từng ý ngắn gọn kèm trực
                                            giác, ví dụ và lưu ý dễ sai khi thi.
                                        </span>
                                    </li>
                                    <li>
                                        <FlaskConical
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        <span>
                                            <strong>Công thức:</strong> Tìm
                                            nhanh theo tên bài hoặc ký hiệu
                                            biến, sao chép 1 click.
                                        </span>
                                    </li>
                                    <li>
                                        <Layers size={15} aria-hidden="true" />
                                        <span>
                                            <strong>Thuật ngữ:</strong> Xem dạng
                                            danh sách tra cứu hoặc lật thẻ học
                                            nhanh.
                                        </span>
                                    </li>
                                    <li>
                                        <HelpCircle
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        <span>
                                            <strong>Luyện tập:</strong> Câu trắc
                                            nghiệm tự chấm điểm; câu tính toán
                                            có ô nháp và lời giải từng bước.
                                        </span>
                                    </li>
                                    <li>
                                        <GitBranch
                                            size={15}
                                            aria-hidden="true"
                                        />
                                        <span>
                                            <strong>Liên kết bài học:</strong>{" "}
                                            Xem bài nào là nền tảng, mở rộng
                                            hoặc đối chiếu với nhau.
                                        </span>
                                    </li>
                                </ul>
                            </section>

                            <section className="guide-section">
                                <h3>Chấm màu ưu tiên &amp; nguồn PDF</h3>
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
                                    Bấm nút nguồn{" "}
                                    <FileText size={12} aria-hidden="true" />{" "}
                                    dưới mỗi mục sẽ mở thẳng file PDF gốc ở đúng
                                    trang tham chiếu. Tiến độ học và đáp án được
                                    lưu trực tiếp trên trình duyệt hiện tại.
                                </p>
                            </section>
                        </>
                    ) : null}
                </div>
            </div>
        </div>
    );
}
