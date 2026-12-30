import { CheckCircle2, Eye, RotateCcw, XCircle } from "lucide-react";
import { useState } from "react";
import { getDifficultyLabel, optionLetter } from "../lib/format";
import { lessonPath } from "../lib/router";
import type { QuizAnswerState } from "../lib/storage";
import type { QuestionItem } from "../types/course";
import { MarkdownMath } from "./MarkdownMath";
import { SourceRefs } from "./SourceRefs";

interface QuestionCardProps {
    question: QuestionItem;
    indexLabel?: string;
    courseId: string;
    lessonTitle?: string;
    pdfBaseUrl: string;
    answerState?: QuizAnswerState;
    onUpdateAnswer: (questionId: string, state: QuizAnswerState) => void;
    onResetAnswer: (questionId: string) => void;
}

export function QuestionCard({
    question,
    indexLabel,
    courseId,
    lessonTitle,
    pdfBaseUrl,
    answerState,
    onUpdateAnswer,
    onResetAnswer,
}: QuestionCardProps) {
    const [scratchpad, setScratchpad] = useState("");
    const options = question.options ?? [];
    const isMcq = question.kind === "mcq" && options.length > 0;
    const correctIdx = question.correct_option_index;
    const selectedIdx = answerState?.selectedIndex;
    const isAnswered = isMcq
        ? selectedIdx !== undefined
        : Boolean(answerState?.revealed);
    const isMcqCorrect =
        isMcq &&
        selectedIdx !== undefined &&
        correctIdx !== null &&
        correctIdx !== undefined &&
        selectedIdx === correctIdx;

    const handleSelectOption = (idx: number) => {
        if (isAnswered) return;
        onUpdateAnswer(question.id, {
            selectedIndex: idx,
            revealed: true,
        });
    };

    const handleRevealCalc = () => {
        onUpdateAnswer(question.id, {
            ...answerState,
            revealed: true,
        });
    };

    const handleSelfGrade = (grade: "correct" | "review") => {
        onUpdateAnswer(question.id, {
            ...answerState,
            revealed: true,
            selfGrade: grade,
        });
    };

    return (
        <article className="card question-card">
            <div className="question-card__header">
                <div className="badge-row">
                    {indexLabel ? (
                        <span className="badge badge--neutral">
                            {indexLabel}
                        </span>
                    ) : null}
                    <span
                        className={`badge ${question.kind === "mcq" ? "badge--accent" : "badge--purple"}`}
                    >
                        {question.kind === "mcq" ? "MCQ" : "Calculation"}
                    </span>
                    <span
                        className={`badge badge--diff-${question.difficulty}`}
                    >
                        {getDifficultyLabel(question.difficulty)}
                    </span>
                    {lessonTitle ? (
                        <a
                            href={lessonPath(courseId, question.lesson_id)}
                            className="lesson-chip"
                        >
                            {lessonTitle}
                        </a>
                    ) : null}
                </div>
                {isAnswered ? (
                    <button
                        type="button"
                        className="btn-ghost btn-sm"
                        onClick={() => {
                            setScratchpad("");
                            onResetAnswer(question.id);
                        }}
                    >
                        <RotateCcw size={13} aria-hidden="true" />
                        Try again
                    </button>
                ) : null}
            </div>

            <div className="question-card__prompt">
                <MarkdownMath content={question.prompt_md} />
            </div>

            {isMcq ? (
                <div className="options-list">
                    {options.map((opt, idx) => {
                        const isSelected = selectedIdx === idx;
                        const isRightOption = correctIdx === idx;
                        let stateClass = "";
                        if (isAnswered) {
                            if (isRightOption)
                                stateClass = "option-btn--correct";
                            else if (isSelected && !isRightOption)
                                stateClass = "option-btn--wrong";
                            else stateClass = "option-btn--dim";
                        }
                        return (
                            <button
                                key={`${question.id}-opt-${idx}`}
                                type="button"
                                className={`option-btn ${stateClass}`}
                                onClick={() => handleSelectOption(idx)}
                                disabled={isAnswered}
                            >
                                <span className="option-btn__letter">
                                    {optionLetter(idx)}
                                </span>
                                <span className="option-btn__content">
                                    <MarkdownMath content={opt} inline />
                                </span>
                                {isAnswered && isRightOption ? (
                                    <CheckCircle2
                                        size={17}
                                        className="option-btn__icon"
                                        aria-hidden="true"
                                    />
                                ) : null}
                                {isAnswered && isSelected && !isRightOption ? (
                                    <XCircle
                                        size={17}
                                        className="option-btn__icon"
                                        aria-hidden="true"
                                    />
                                ) : null}
                            </button>
                        );
                    })}
                </div>
            ) : (
                <div className="calc-controls">
                    <input
                        type="text"
                        className="input"
                        placeholder="Optional: jot your answer before checking..."
                        value={scratchpad}
                        onChange={(event) => setScratchpad(event.target.value)}
                        disabled={isAnswered}
                    />
                    {!isAnswered ? (
                        <button
                            type="button"
                            className="btn-primary"
                            onClick={handleRevealCalc}
                        >
                            <Eye size={15} aria-hidden="true" />
                            Show answer &amp; solution
                        </button>
                    ) : null}
                </div>
            )}

            {isAnswered ? (
                <div
                    className={`solution-box ${
                        isMcq
                            ? isMcqCorrect
                                ? "solution-box--correct"
                                : "solution-box--wrong"
                            : answerState?.selfGrade === "correct"
                              ? "solution-box--correct"
                              : answerState?.selfGrade === "review"
                                ? "solution-box--review"
                                : ""
                    }`}
                >
                    <div className="solution-box__top">
                        <span className="solution-box__status">
                            {isMcq
                                ? isMcqCorrect
                                    ? "Correct"
                                    : "Incorrect — review the steps below"
                                : "Final answer & walkthrough"}
                        </span>
                        {!isMcq ? (
                            <div className="self-grade-row">
                                <button
                                    type="button"
                                    className={`btn-chip ${answerState?.selfGrade === "correct" ? "btn-chip--correct" : ""}`}
                                    onClick={() => handleSelfGrade("correct")}
                                >
                                    <CheckCircle2
                                        size={14}
                                        aria-hidden="true"
                                    />
                                    Got it
                                </button>
                                <button
                                    type="button"
                                    className={`btn-chip ${answerState?.selfGrade === "review" ? "btn-chip--warn" : ""}`}
                                    onClick={() => handleSelfGrade("review")}
                                >
                                    Review again
                                </button>
                            </div>
                        ) : null}
                    </div>

                    <div className="solution-box__answer">
                        <strong>Answer:</strong>{" "}
                        <MarkdownMath content={question.answer_md} inline />
                    </div>

                    <div className="solution-box__steps">
                        <MarkdownMath content={question.solution_steps_md} />
                    </div>

                    <SourceRefs
                        refs={question.source_refs}
                        pdfBaseUrl={pdfBaseUrl}
                        compact
                    />
                </div>
            ) : null}
        </article>
    );
}
