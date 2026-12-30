import type { CoursePack, LessonPayload } from "../types/course";

export interface JsonValidationResult {
    ok: boolean;
    kind: "lesson" | "course" | "unknown";
    errors: string[];
    warnings: string[];
    stats: {
        lessons: number;
        blocks: number;
        formulas: number;
        glossary: number;
        questions: number;
    };
    parsed?: LessonPayload | CoursePack;
}

const CONTROL_LATEX_RE = /[\u0008\u000b\u000c]/;

export function slugifyCourseId(input: string): string {
    return input
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/đ/g, "d")
        .replace(/Đ/g, "d")
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-+|-+$/g, "")
        .slice(0, 64);
}

function isRecord(value: unknown): value is Record<string, unknown> {
    return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function checkSourceRefs(
    refs: unknown,
    path: string,
    errors: string[],
    warnings: string[],
    knownPdfs?: Set<string>,
): void {
    if (refs === undefined || refs === null) return;
    if (!Array.isArray(refs)) {
        errors.push(`${path}: phải là mảng source_refs.`);
        return;
    }
    refs.forEach((ref, idx) => {
        const loc = `${path}[${idx}]`;
        if (!isRecord(ref)) {
            errors.push(`${loc}: phải là object.`);
            return;
        }
        const fileId = ref.file_id;
        if (typeof fileId !== "string" || !fileId.trim()) {
            errors.push(`${loc}.file_id: bắt buộc là chuỗi không rỗng.`);
        } else if (
            knownPdfs &&
            knownPdfs.size > 0 &&
            !knownPdfs.has(fileId.normalize("NFC"))
        ) {
            warnings.push(
                `${loc}.file_id ("${fileId}") chưa tồn tại trong thư mục pdfs/ của môn này.`,
            );
        }
        const pages = ref.pages;
        if (!Array.isArray(pages) || pages.length === 0) {
            errors.push(`${loc}.pages: phải là mảng số trang (>= 1).`);
        } else {
            pages.forEach((page, pIdx) => {
                if (
                    typeof page !== "number" ||
                    !Number.isInteger(page) ||
                    page < 1
                ) {
                    errors.push(
                        `${loc}.pages[${pIdx}]: số trang phải là số nguyên >= 1.`,
                    );
                }
            });
        }
    });
}

function checkLesson(
    lesson: unknown,
    path: string,
    errors: string[],
    warnings: string[],
    stats: JsonValidationResult["stats"],
    knownPdfs?: Set<string>,
): void {
    if (!isRecord(lesson)) {
        errors.push(`${path}: phải là object bài học.`);
        return;
    }
    stats.lessons += 1;

    if (typeof lesson.id !== "string" || !lesson.id.trim()) {
        errors.push(`${path}.id: bắt buộc là chuỗi không rỗng.`);
    }
    if (
        typeof lesson.order !== "number" ||
        !Number.isInteger(lesson.order) ||
        lesson.order < 1
    ) {
        errors.push(`${path}.order: bắt buộc là số nguyên >= 1.`);
    }
    if (typeof lesson.title !== "string" || !lesson.title.trim()) {
        errors.push(`${path}.title: bắt buộc là chuỗi không rỗng.`);
    }
    if (typeof lesson.summary !== "string") {
        errors.push(`${path}.summary: bắt buộc là chuỗi.`);
    }
    if (
        lesson.exam_weight !== "high" &&
        lesson.exam_weight !== "medium" &&
        lesson.exam_weight !== "low"
    ) {
        errors.push(
            `${path}.exam_weight: chỉ nhận 'high', 'medium' hoặc 'low'.`,
        );
    }

    checkSourceRefs(
        lesson.source_refs,
        `${path}.source_refs`,
        errors,
        warnings,
        knownPdfs,
    );

    if (lesson.blocks !== undefined) {
        if (!Array.isArray(lesson.blocks)) {
            errors.push(`${path}.blocks: phải là mảng.`);
        } else {
            lesson.blocks.forEach((block, i) => {
                const loc = `${path}.blocks[${i}]`;
                if (!isRecord(block)) {
                    errors.push(`${loc}: phải là object.`);
                    return;
                }
                stats.blocks += 1;
                if (typeof block.title !== "string")
                    errors.push(`${loc}.title: bắt buộc là chuỗi.`);
                if (
                    block.origin !== "from_slide" &&
                    block.origin !== "ai_expanded"
                ) {
                    errors.push(
                        `${loc}.origin: chỉ nhận 'from_slide' hoặc 'ai_expanded'.`,
                    );
                }
                if (typeof block.intuition !== "string")
                    errors.push(`${loc}.intuition: bắt buộc là chuỗi.`);
                if (typeof block.summary_md !== "string") {
                    errors.push(`${loc}.summary_md: bắt buộc là chuỗi.`);
                } else if (CONTROL_LATEX_RE.test(block.summary_md)) {
                    warnings.push(
                        `${loc}.summary_md: phát hiện ký tự điều khiển lạ (thường do escape thiếu \\\\ trong LaTeX).`,
                    );
                }
                checkSourceRefs(
                    block.source_refs,
                    `${loc}.source_refs`,
                    errors,
                    warnings,
                    knownPdfs,
                );
            });
        }
    }

    if (lesson.formulas !== undefined) {
        if (!Array.isArray(lesson.formulas)) {
            errors.push(`${path}.formulas: phải là mảng.`);
        } else {
            lesson.formulas.forEach((formula, i) => {
                const loc = `${path}.formulas[${i}]`;
                if (!isRecord(formula)) {
                    errors.push(`${loc}: phải là object.`);
                    return;
                }
                stats.formulas += 1;
                for (const key of [
                    "id",
                    "lesson_id",
                    "name",
                    "latex",
                    "variables_md",
                ]) {
                    if (typeof formula[key] !== "string") {
                        errors.push(`${loc}.${key}: bắt buộc là chuỗi.`);
                    }
                }
                if (
                    typeof formula.latex === "string" &&
                    CONTROL_LATEX_RE.test(formula.latex)
                ) {
                    warnings.push(
                        `${loc}.latex: phát hiện ký tự điều khiển lạ (kiểm tra escape \\\\).`,
                    );
                }
                checkSourceRefs(
                    formula.source_refs,
                    `${loc}.source_refs`,
                    errors,
                    warnings,
                    knownPdfs,
                );
            });
        }
    }

    if (lesson.glossary !== undefined) {
        if (!Array.isArray(lesson.glossary)) {
            errors.push(`${path}.glossary: phải là mảng.`);
        } else {
            lesson.glossary.forEach((term, i) => {
                const loc = `${path}.glossary[${i}]`;
                if (!isRecord(term)) {
                    errors.push(`${loc}: phải là object.`);
                    return;
                }
                stats.glossary += 1;
                for (const key of [
                    "id",
                    "lesson_id",
                    "term_en",
                    "term_vi",
                    "definition",
                ]) {
                    if (typeof term[key] !== "string") {
                        errors.push(`${loc}.${key}: bắt buộc là chuỗi.`);
                    }
                }
                checkSourceRefs(
                    term.source_refs,
                    `${loc}.source_refs`,
                    errors,
                    warnings,
                    knownPdfs,
                );
            });
        }
    }

    if (lesson.questions !== undefined) {
        if (!Array.isArray(lesson.questions)) {
            errors.push(`${path}.questions: phải là mảng.`);
        } else {
            const seenQIds = new Set<string>();
            lesson.questions.forEach((q, i) => {
                const loc = `${path}.questions[${i}]`;
                if (!isRecord(q)) {
                    errors.push(`${loc}: phải là object.`);
                    return;
                }
                stats.questions += 1;
                for (const key of [
                    "id",
                    "lesson_id",
                    "prompt_md",
                    "answer_md",
                    "solution_steps_md",
                ]) {
                    if (typeof q[key] !== "string") {
                        errors.push(`${loc}.${key}: bắt buộc là chuỗi.`);
                    }
                }
                if (typeof q.id === "string") {
                    if (seenQIds.has(q.id)) {
                        warnings.push(
                            `${loc}.id ("${q.id}") bị trùng trong bài học.`,
                        );
                    }
                    seenQIds.add(q.id);
                }
                if (q.kind !== "mcq" && q.kind !== "calculation") {
                    errors.push(
                        `${loc}.kind: chỉ nhận 'mcq' hoặc 'calculation'.`,
                    );
                }
                if (
                    q.difficulty !== "easy" &&
                    q.difficulty !== "medium" &&
                    q.difficulty !== "hard"
                ) {
                    errors.push(
                        `${loc}.difficulty: chỉ nhận 'easy', 'medium' hoặc 'hard'.`,
                    );
                }
                if (q.kind === "mcq") {
                    if (!Array.isArray(q.options) || q.options.length < 2) {
                        errors.push(
                            `${loc}.options: câu MCQ cần ít nhất 2 phương án.`,
                        );
                    } else {
                        const idx = q.correct_option_index;
                        if (
                            typeof idx !== "number" ||
                            !Number.isInteger(idx) ||
                            idx < 0 ||
                            idx >= q.options.length
                        ) {
                            errors.push(
                                `${loc}.correct_option_index: phải là số nguyên 0-based trong [0, ${q.options.length - 1}].`,
                            );
                        }
                    }
                }
                checkSourceRefs(
                    q.source_refs,
                    `${loc}.source_refs`,
                    errors,
                    warnings,
                    knownPdfs,
                );
            });
        }
    }
}

export function validateImportJson(
    rawText: string,
    knownPdfFiles?: string[],
): JsonValidationResult {
    const emptyStats = {
        lessons: 0,
        blocks: 0,
        formulas: 0,
        glossary: 0,
        questions: 0,
    };
    if (!rawText.trim()) {
        return {
            ok: false,
            kind: "unknown",
            errors: ["Chưa có nội dung JSON."],
            warnings: [],
            stats: emptyStats,
        };
    }

    let parsed: unknown;
    try {
        parsed = JSON.parse(rawText);
    } catch (err) {
        return {
            ok: false,
            kind: "unknown",
            errors: [
                `JSON lỗi cú pháp: ${err instanceof Error ? err.message : "không thể parse"}`,
            ],
            warnings: [],
            stats: emptyStats,
        };
    }

    if (!isRecord(parsed)) {
        return {
            ok: false,
            kind: "unknown",
            errors: [
                "Root JSON phải là object ({ ... }), không phải mảng hoặc chuỗi.",
            ],
            warnings: [],
            stats: emptyStats,
        };
    }

    const errors: string[] = [];
    const warnings: string[] = [];
    const stats = { ...emptyStats };
    const knownSet = knownPdfFiles
        ? new Set(knownPdfFiles.map((f) => f.normalize("NFC")))
        : undefined;

    const isCourse = "lessons" in parsed || "schema_version" in parsed;
    if (isCourse) {
        if (
            parsed.language !== undefined &&
            parsed.language !== "vi" &&
            parsed.language !== "en"
        ) {
            errors.push("language: chỉ nhận 'vi' hoặc 'en'.");
        }
        const lessons = parsed.lessons;
        const seenLessonIds = new Set<string>();
        if (!Array.isArray(lessons)) {
            errors.push("lessons: phải là mảng.");
        } else {
            lessons.forEach((lesson, idx) => {
                checkLesson(
                    lesson,
                    `lessons[${idx}]`,
                    errors,
                    warnings,
                    stats,
                    knownSet,
                );
                if (isRecord(lesson) && typeof lesson.id === "string") {
                    if (seenLessonIds.has(lesson.id)) {
                        errors.push(
                            `lessons[${idx}].id ("${lesson.id}") bị trùng.`,
                        );
                    }
                    seenLessonIds.add(lesson.id);
                }
            });
        }
        if (parsed.connections !== undefined) {
            if (!Array.isArray(parsed.connections)) {
                errors.push("connections: phải là mảng.");
            } else {
                parsed.connections.forEach((conn, idx) => {
                    const loc = `connections[${idx}]`;
                    if (!isRecord(conn)) {
                        errors.push(`${loc}: phải là object.`);
                        return;
                    }
                    if (
                        conn.relation !== "prerequisite" &&
                        conn.relation !== "extends" &&
                        conn.relation !== "contrasts_with"
                    ) {
                        errors.push(
                            `${loc}.relation: chỉ nhận 'prerequisite', 'extends' hoặc 'contrasts_with'.`,
                        );
                    }
                    if (
                        typeof conn.from_lesson_id === "string" &&
                        seenLessonIds.size > 0 &&
                        !seenLessonIds.has(conn.from_lesson_id)
                    ) {
                        warnings.push(
                            `${loc}.from_lesson_id ("${conn.from_lesson_id}") không có trong lessons.`,
                        );
                    }
                    if (
                        typeof conn.to_lesson_id === "string" &&
                        seenLessonIds.size > 0 &&
                        !seenLessonIds.has(conn.to_lesson_id)
                    ) {
                        warnings.push(
                            `${loc}.to_lesson_id ("${conn.to_lesson_id}") không có trong lessons.`,
                        );
                    }
                });
            }
        }
        return {
            ok: errors.length === 0,
            kind: "course",
            errors,
            warnings,
            stats,
            parsed:
                errors.length === 0
                    ? (parsed as unknown as CoursePack)
                    : undefined,
        };
    }

    checkLesson(parsed, "lesson", errors, warnings, stats, knownSet);
    return {
        ok: errors.length === 0,
        kind: "lesson",
        errors,
        warnings,
        stats,
        parsed:
            errors.length === 0
                ? (parsed as unknown as LessonPayload)
                : undefined,
    };
}
