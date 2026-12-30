import type {
    ConnectionRelation,
    Difficulty,
    ExamWeight,
} from "../types/course";

export function formatPageNumbers(pages: number[]): string {
    const unique = [...new Set(pages)]
        .filter((page) => Number.isFinite(page) && page > 0)
        .sort((a, b) => a - b);

    if (unique.length === 0) return "";

    const ranges: string[] = [];
    let start = unique[0];
    let end = unique[0];

    for (let i = 1; i < unique.length; i += 1) {
        const current = unique[i];
        if (current === end + 1) {
            end = current;
        } else {
            ranges.push(start === end ? `${start}` : `${start}–${end}`);
            start = current;
            end = current;
        }
    }
    ranges.push(start === end ? `${start}` : `${start}–${end}`);
    return `p. ${ranges.join(", ")}`;
}

export function formatOrder(order: number): string {
    return String(order).padStart(2, "0");
}

export function getExamWeightLabel(weight: ExamWeight): string {
    switch (weight) {
        case "high":
            return "High priority";
        case "medium":
            return "Medium";
        case "low":
            return "Low";
    }
}

export function getDifficultyLabel(difficulty: Difficulty): string {
    switch (difficulty) {
        case "easy":
            return "Easy";
        case "medium":
            return "Medium";
        case "hard":
            return "Hard";
    }
}

export function getRelationLabel(relation: ConnectionRelation): string {
    switch (relation) {
        case "prerequisite":
            return "Prerequisite";
        case "extends":
            return "Extends";
        case "contrasts_with":
            return "Contrasts with";
    }
}

export function optionLetter(index: number): string {
    return String.fromCharCode(65 + index);
}

export function buildPdfUrl(
    pdfBaseUrl: string,
    fileId: string,
    page?: number,
): string {
    const base = pdfBaseUrl.replace(/\/+$/, "");
    const encoded = fileId
        .split("/")
        .filter((segment) => segment && segment !== ".")
        .map((segment) => encodeURIComponent(segment))
        .join("/");
    if (page && page >= 1) {
        return `${base}/${encoded}#page=${page}`;
    }
    return `${base}/${encoded}`;
}
