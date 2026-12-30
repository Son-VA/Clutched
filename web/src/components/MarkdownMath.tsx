import katex from "katex";
import { useMemo } from "react";
import ReactMarkdown from "react-markdown";
import type { Components } from "react-markdown";
import rehypeKatex from "rehype-katex";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";

interface MarkdownMathProps {
    content: string;
    inline?: boolean;
    className?: string;
}

const blockComponents: Components = {
    table: ({ children }) => (
        <div className="table-wrap">
            <table>{children}</table>
        </div>
    ),
    a: ({ href, children }) => (
        <a href={href} target="_blank" rel="noopener noreferrer">
            {children}
        </a>
    ),
};

const inlineComponents: Components = {
    p: ({ children }) => <span>{children}</span>,
    a: ({ href, children }) => (
        <a href={href} target="_blank" rel="noopener noreferrer">
            {children}
        </a>
    ),
};

const katexOptions = {
    throwOnError: false,
    strict: "ignore" as const,
    trust: false,
};

export function MarkdownMath({
    content,
    inline = false,
    className = "",
}: MarkdownMathProps) {
    const classes = inline
        ? `md-inline ${className}`.trim()
        : `md-block ${className}`.trim();
    const rendered = (
        <ReactMarkdown
            remarkPlugins={[remarkGfm, remarkMath]}
            rehypePlugins={[[rehypeKatex, katexOptions]]}
            components={inline ? inlineComponents : blockComponents}
        >
            {content}
        </ReactMarkdown>
    );

    if (inline) {
        return <span className={classes}>{rendered}</span>;
    }
    return <div className={classes}>{rendered}</div>;
}

interface MathBlockProps {
    latex: string;
    displayMode?: boolean;
    className?: string;
}

export function MathBlock({
    latex,
    displayMode = true,
    className = "",
}: MathBlockProps) {
    const html = useMemo(() => {
        try {
            return katex.renderToString(latex, {
                displayMode,
                throwOnError: false,
                strict: "ignore",
                trust: false,
            });
        } catch {
            return "";
        }
    }, [latex, displayMode]);

    if (!html) {
        return (
            <code className={`math-fallback ${className}`.trim()}>{latex}</code>
        );
    }

    return (
        <div
            className={`math-block ${className}`.trim()}
            dangerouslySetInnerHTML={{ __html: html }}
        />
    );
}
