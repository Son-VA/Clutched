import { RotateCcw } from "lucide-react";
import { useMemo, useState } from "react";
import { formatOrder } from "../lib/format";
import type { CourseProgress, QuizAnswerState } from "../lib/storage";
import type {
    Difficulty,
    LessonPayload,
    QuestionItem,
    QuestionKind,
} from "../types/course";
import { QuestionCard } from "./QuestionCard";

interface PracticeViewProps {
    courseId: string;
    lessons: LessonPayload[];
    pdfBaseUrl: string;
    progress: CourseProgress;
    onUpdateAnswer: (questionId: string, state: QuizAnswerState) => void;
    onResetAnswer: (questionId: string) => void;
    onResetAllQuiz: () => void;
}

interface EnrichedQuestion extends QuestionItem {
    lessonTitle: string;
    lessonOrder: number;
}

export function PracticeView({
    courseId,
    lessons,
    pdfBaseUrl,
    progress,
    onUpdateAnswer,
    onResetAnswer,
    onResetAllQuiz,
}: PracticeViewProps) {
    const [lessonFilter, setLessonFilter] = useState("all");
    const [kindFilter, setKindFilter] = useState<"all" | QuestionKind>("all");
    const [diffFilter, setDiffFilter] = useState<"all" | Difficulty>("all");
    const [statusFilter, setStatusFilter] = useState<
        "all" | "unanswered" | "review"
    >("all");
    const [confirmReset, setConfirmReset] = useState(false);

    const allQuestions = useMemo<EnrichedQuestion[]>(() => {
        const items: EnrichedQuestion[] = [];
        for (const lesson of lessons) {
            for (const question of lesson.questions ?? []) {
                items.push({
                    ...question,
                    lessonTitle: lesson.title,
                    lessonOrder: lesson.order,
                });
            }
        }
        return items;
    }, [lessons]);

    const hasCalc = useMemo(
        () => allQuestions.some((q) => q.kind === "calculation"),
        [allQuestions],
    );

    const stats = useMemo(() => {
        let attempted = 0;
        let correct = 0;
        let review = 0;

        for (const q of allQuestions) {
            const ans = progress.quizAnswers[q.id];
            if (!ans) continue;
            if (q.kind === "mcq" && ans.selectedIndex !== undefined) {
                attempted += 1;
                if (ans.selectedIndex === q.correct_option_index) correct += 1;
                else review += 1;
            } else if (q.kind === "calculation" && ans.revealed) {
                attempted += 1;
                if (ans.selfGrade === "correct") correct += 1;
                else if (ans.selfGrade === "review") review += 1;
            }
        }
        return { attempted, correct, review };
    }, [allQuestions, progress.quizAnswers]);

    const filtered = useMemo(() => {
        return allQuestions.filter((q) => {
            if (lessonFilter !== "all" && q.lesson_id !== lessonFilter)
                return false;
            if (kindFilter !== "all" && q.kind !== kindFilter) return false;
            if (diffFilter !== "all" && q.difficulty !== diffFilter)
                return false;

            if (statusFilter !== "all") {
                const ans = progress.quizAnswers[q.id];
                const isAttempted =
                    q.kind === "mcq"
                        ? ans?.selectedIndex !== undefined
                        : Boolean(ans?.revealed);
                if (statusFilter === "unanswered" && isAttempted) return false;
                if (statusFilter === "review") {
                    const needsReview =
                        (q.kind === "mcq" &&
                            ans?.selectedIndex !== undefined &&
                            ans.selectedIndex !== q.correct_option_index) ||
                        (q.kind === "calculation" &&
                            ans?.selfGrade === "review");
                    if (!needsReview) return false;
                }
            }
            return true;
        });
    }, [
        allQuestions,
        lessonFilter,
        kindFilter,
        diffFilter,
        statusFilter,
        progress.quizAnswers,
    ]);

    return (
        <div className="content-stack">
            <header className="page-hero">
                <h1>Practice Bank</h1>
                <p className="page-hero__sub">
                    {allQuestions.length} exam-style questions across this
                    course. Your answers save automatically in this browser.
                </p>
            </header>

            <section className="card practice-summary">
                <div className="practice-summary__metrics">
                    <div>
                        <span>Attempted</span>
                        <strong>
                            {stats.attempted} / {allQuestions.length}
                        </strong>
                    </div>
                    <div>
                        <span>Correct / Got it</span>
                        <strong className="text-success">
                            {stats.correct}
                        </strong>
                    </div>
                    <div>
                        <span>Needs review</span>
                        <strong className="text-warn">{stats.review}</strong>
                    </div>
                </div>
                {stats.attempted > 0 ? (
                    <div className="reset-control">
                        {confirmReset ? (
                            <>
                                <span className="reset-control__text">
                                    Clear all quiz answers?
                                </span>
                                <button
                                    type="button"
                                    className="btn-danger btn-sm"
                                    onClick={() => {
                                        onResetAllQuiz();
                                        setConfirmReset(false);
                                    }}
                                >
                                    Confirm
                                </button>
                                <button
                                    type="button"
                                    className="btn-ghost btn-sm"
                                    onClick={() => setConfirmReset(false)}
                                >
                                    Cancel
                                </button>
                            </>
                        ) : (
                            <button
                                type="button"
                                className="btn-ghost btn-sm"
                                onClick={() => setConfirmReset(true)}
                            >
                                <RotateCcw size={14} aria-hidden="true" />
                                Reset quiz progress
                            </button>
                        )}
                    </div>
                ) : null}
            </section>

            <div className="toolbar toolbar--wrap">
                <select
                    className="select"
                    value={lessonFilter}
                    onChange={(event) => setLessonFilter(event.target.value)}
                    aria-label="Filter by lesson"
                >
                    <option value="all">All lessons</option>
                    {lessons
                        .filter((lesson) => (lesson.questions?.length ?? 0) > 0)
                        .map((lesson) => (
                            <option key={lesson.id} value={lesson.id}>
                                {formatOrder(lesson.order)} · {lesson.title}
                            </option>
                        ))}
                </select>

                {hasCalc ? (
                    <select
                        className="select"
                        value={kindFilter}
                        onChange={(event) =>
                            setKindFilter(
                                event.target.value as "all" | QuestionKind,
                            )
                        }
                        aria-label="Filter by question type"
                    >
                        <option value="all">All types</option>
                        <option value="mcq">MCQ only</option>
                        <option value="calculation">Calculation only</option>
                    </select>
                ) : null}

                <select
                    className="select"
                    value={diffFilter}
                    onChange={(event) =>
                        setDiffFilter(event.target.value as "all" | Difficulty)
                    }
                    aria-label="Filter by difficulty"
                >
                    <option value="all">All difficulties</option>
                    <option value="easy">Easy</option>
                    <option value="medium">Medium</option>
                    <option value="hard">Hard</option>
                </select>

                <select
                    className="select"
                    value={statusFilter}
                    onChange={(event) =>
                        setStatusFilter(
                            event.target.value as
                                | "all"
                                | "unanswered"
                                | "review",
                        )
                    }
                    aria-label="Filter by status"
                >
                    <option value="all">All status</option>
                    <option value="unanswered">Unanswered</option>
                    <option value="review">Needs review</option>
                </select>
            </div>

            {filtered.length === 0 ? (
                <div className="card empty-inline">
                    No questions match your current filters.
                </div>
            ) : (
                <div className="question-stack">
                    {filtered.map((question, idx) => (
                        <QuestionCard
                            key={question.id}
                            question={question}
                            indexLabel={`Q${idx + 1}`}
                            courseId={courseId}
                            lessonTitle={`${formatOrder(question.lessonOrder)} · ${question.lessonTitle}`}
                            pdfBaseUrl={pdfBaseUrl}
                            answerState={progress.quizAnswers[question.id]}
                            onUpdateAnswer={onUpdateAnswer}
                            onResetAnswer={onResetAnswer}
                        />
                    ))}
                </div>
            )}
        </div>
    );
}
