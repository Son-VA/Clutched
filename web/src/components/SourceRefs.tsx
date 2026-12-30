import { FileText } from "lucide-react";
import { buildPdfUrl, formatPageNumbers } from "../lib/format";
import type { SourceRef } from "../types/course";

interface SourceRefsProps {
    refs?: SourceRef[];
    pdfBaseUrl: string;
    compact?: boolean;
}

export function SourceRefs({
    refs,
    pdfBaseUrl,
    compact = false,
}: SourceRefsProps) {
    if (!refs || refs.length === 0) return null;

    return (
        <div className={`source-refs ${compact ? "source-refs--compact" : ""}`}>
            {refs.map((ref, idx) => {
                const validPages = ref.pages.filter(
                    (page) => Number.isFinite(page) && page > 0,
                );
                const firstPage =
                    validPages.length > 0 ? Math.min(...validPages) : undefined;
                const pageLabel = formatPageNumbers(ref.pages);
                const href = buildPdfUrl(pdfBaseUrl, ref.file_id, firstPage);
                return (
                    <a
                        key={`${ref.file_id}-${ref.pages.join("-")}-${idx}`}
                        href={href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="source-pill"
                        title={`Open ${ref.file_id}${pageLabel ? ` (${pageLabel})` : ""}`}
                    >
                        <FileText size={12} aria-hidden="true" />
                        <span className="source-pill__file">{ref.file_id}</span>
                        {pageLabel ? (
                            <span className="source-pill__pages">
                                {pageLabel}
                            </span>
                        ) : null}
                    </a>
                );
            })}
        </div>
    );
}
