import json
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator

from clutched.config import SPEC_DIR


SCHEMA_VERSION = "1.0"
ExamWeight = Literal["high", "medium", "low"]
Difficulty = Literal["easy", "medium", "hard"]
ContentOrigin = Literal["from_slide", "ai_expanded"]
QuestionKind = Literal["mcq", "calculation"]


class SourceRef(BaseModel):
    file_id: str = Field(
        description="PDF filename inside courses/<course>/raw/, e.g., slide_02_apriori.pdf"
    )
    pages: list[int] = Field(
        description="1-indexed page numbers from the original PDF, e.g., [5, 6]"
    )

    @field_validator("pages")
    @classmethod
    def pages_must_be_positive(cls, value: list[int]) -> list[int]:
        if any(p < 1 for p in value):
            raise ValueError("SourceRef.pages values must be >= 1")
        return sorted(set(value))


class SkeletonLesson(BaseModel):
    id: str = Field(description="Short ASCII lesson slug, e.g., dm-01-intro")
    order: int = Field(description="1-indexed lesson order")
    title: str = Field(description="Lesson title")
    exam_weight: ExamWeight = Field(description="Exam priority: high, medium, or low")
    pdf_file: str = Field(description="Primary PDF filename for this lesson")
    page_start: int = Field(description="1-indexed starting page")
    page_end: int = Field(description="1-indexed ending page")
    key_topics: list[str] = Field(
        default_factory=list,
        description="Core headings, algorithms, or concepts in this lesson",
    )
    slide_gaps: list[str] = Field(
        default_factory=list,
        description="Terse slides, missing intuition, or skipped steps needing expansion",
    )
    extra_refs: list[SourceRef] = Field(
        default_factory=list,
        description="Optional supplementary references such as textbook chapters",
    )

    @model_validator(mode="after")
    def check_page_range(self) -> "SkeletonLesson":
        if self.page_start < 1 or self.page_end < self.page_start:
            raise ValueError(
                f"Invalid page range for {self.id}: {self.page_start}-{self.page_end}"
            )
        return self


class CourseSkeleton(BaseModel):
    schema_version: Literal["1.0"] = Field(
        default=SCHEMA_VERSION,
        description="Clutched data format version",
    )
    course_id: str = Field(description="ASCII course slug, e.g., data-mining")
    title: str = Field(description="Full course title")
    language: Literal["vi", "en"] = "vi"
    pdf_files: list[str] = Field(
        default_factory=list,
        description="All PDF filenames scanned inside raw/",
    )
    lessons: list[SkeletonLesson] = Field(default_factory=list)


class KnowledgeBlock(BaseModel):
    title: str = Field(description="Knowledge block heading")
    origin: ContentOrigin = Field(
        description="Use from_slide for direct slide content; ai_expanded for added intuition, examples, or deeper explanations"
    )
    intuition: str = Field(
        description="Short plain-language intuition before formal definitions or math"
    )
    summary_md: str = Field(
        description="Detailed explanation in Markdown with math wrapped in dollar delimiters"
    )
    worked_example_md: str | None = Field(
        default=None,
        description="Step-by-step worked example (prefer a Markdown iteration table for algorithms)",
    )
    exam_pitfall: str | None = Field(
        default=None,
        description="Common student mistake or exam trap to avoid",
    )
    source_refs: list[SourceRef] = Field(
        default_factory=list,
        description="Original PDF citations with file_id and 1-indexed pages",
    )


class FormulaItem(BaseModel):
    id: str = Field(description="Unique formula ID, e.g., f-dm-01-support")
    lesson_id: str = Field(description="Parent lesson ID")
    name: str = Field(description="Formula name")
    latex: str = Field(description="Pure LaTeX string for KaTeX with no dollar delimiters")
    variables_md: str = Field(description="Concise explanation of each variable")
    when_to_use: str | None = Field(
        default=None,
        description="When to apply this formula during an exam",
    )
    source_refs: list[SourceRef] = Field(default_factory=list)


class GlossaryItem(BaseModel):
    id: str = Field(description="Unique glossary ID, e.g., g-dm-01-itemset")
    lesson_id: str = Field(description="Parent lesson ID")
    term_en: str = Field(description="Original English term")
    term_vi: str = Field(description="Clear Vietnamese equivalent")
    definition: str = Field(description="Concise 1-2 sentence definition for quick recall")
    source_refs: list[SourceRef] = Field(default_factory=list)


class QuestionItem(BaseModel):
    id: str = Field(description="Unique question ID, e.g., q-dm-01-01")
    lesson_id: str = Field(description="Parent lesson ID")
    kind: QuestionKind = Field(description="mcq for multiple choice or calculation for numeric problems")
    difficulty: Difficulty = Field(description="Difficulty: easy, medium, or hard")
    prompt_md: str = Field(description="Question prompt supporting Markdown and LaTeX")
    options: list[str] = Field(
        default_factory=list,
        description="Exactly 4 choices when kind='mcq'; empty list [] when kind='calculation'",
    )
    correct_option_index: int | None = Field(
        default=None,
        description="0-based index (0..3) when kind='mcq'; null when kind='calculation'",
    )
    answer_md: str = Field(description="Short final answer for quick checking")
    solution_steps_md: str = Field(
        description="Step-by-step solution supporting Markdown and LaTeX"
    )
    source_refs: list[SourceRef] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_question_shape(self) -> "QuestionItem":
        if self.kind == "mcq":
            if len(self.options) != 4:
                raise ValueError(
                    f"MCQ question {self.id} must have exactly 4 options (got {len(self.options)})"
                )
            if self.correct_option_index is None or not (0 <= self.correct_option_index <= 3):
                raise ValueError(
                    f"MCQ question {self.id} must have correct_option_index between 0 and 3"
                )
        return self


class LessonPayload(BaseModel):
    id: str = Field(description="Matches SkeletonLesson.id")
    order: int
    title: str
    summary: str = Field(description="2-3 sentence summary of lesson objectives")
    exam_weight: ExamWeight
    source_refs: list[SourceRef] = Field(default_factory=list)
    blocks: list[KnowledgeBlock] = Field(default_factory=list)
    formulas: list[FormulaItem] = Field(default_factory=list)
    glossary: list[GlossaryItem] = Field(default_factory=list)
    questions: list[QuestionItem] = Field(default_factory=list)


class LessonConnection(BaseModel):
    from_lesson_id: str
    to_lesson_id: str
    relation: Literal["prerequisite", "extends", "contrasts_with"]
    note: str = Field(description="Brief explanation of how the two lessons relate")


class CourseFeatures(BaseModel):
    has_formulas: bool = True
    has_glossary: bool = True
    has_calculations: bool = True
    has_connections: bool = True


class CoursePack(BaseModel):
    schema_version: Literal["1.0"] = Field(
        default=SCHEMA_VERSION,
        description="Clutched data format version",
    )
    course_id: str
    title: str
    subtitle: str | None = None
    language: Literal["vi", "en"] = "vi"
    features: CourseFeatures = Field(default_factory=CourseFeatures)
    pdf_files: list[str] = Field(default_factory=list)
    connections: list[LessonConnection] = Field(default_factory=list)
    lessons: list[LessonPayload] = Field(default_factory=list)


def build_sample_lesson() -> LessonPayload:
    sample_ref = SourceRef(file_id="slide_01_sample.pdf", pages=[2, 3])
    inline_math = chr(36)
    return LessonPayload(
        id="sample-01",
        order=1,
        title="Support in Association Rule Mining",
        summary="Introduces frequent itemsets and how to compute Support over a transaction dataset.",
        exam_weight="high",
        source_refs=[sample_ref],
        blocks=[
            KnowledgeBlock(
                title="Support Concept",
                origin="ai_expanded",
                intuition="Measures how frequently an item or bundle appears across all receipts.",
                summary_md=(
                    f"Given a transaction dataset {inline_math}D{inline_math} and an itemset "
                    f"{inline_math}A{inline_math}, **Support** is the fraction of transactions containing every item in "
                    f"{inline_math}A{inline_math}."
                ),
                worked_example_md=(
                    "| Transaction | Items |\n| --- | --- |\n"
                    "| T1 | Milk, Bread |\n| T2 | Milk |\n| T3 | Bread |\n| T4 | Milk, Bread |\n\n"
                    f"The itemset {inline_math}\\{{ \\text{{Milk}}, \\text{{Bread}} \\}}{inline_math} appears in 2 of 4 transactions, so "
                    f"{inline_math}\\text{{Support}} = 0.5{inline_math}."
                ),
                exam_pitfall=(
                    f"Do not confuse Support (divided by total transactions {inline_math}|D|{inline_math}) "
                    "with Confidence (divided only by transactions containing the antecedent)."
                ),
                source_refs=[sample_ref],
            )
        ],
        formulas=[
            FormulaItem(
                id="f-sample-01-support",
                lesson_id="sample-01",
                name="Support",
                latex=r"\text{Support}(A) = \frac{|\{t \in D : A \subseteq t\}|}{|D|}",
                variables_md=(
                    f"{inline_math}D{inline_math}: full transaction dataset; "
                    f"{inline_math}A{inline_math}: target itemset; "
                    f"{inline_math}|D|{inline_math}: total number of transactions."
                ),
                when_to_use="Use to prune rare itemsets before generating association rules.",
                source_refs=[sample_ref],
            )
        ],
        glossary=[
            GlossaryItem(
                id="g-sample-01-itemset",
                lesson_id="sample-01",
                term_en="Itemset",
                term_vi="Tập mục",
                definition="A set of one or more items occurring together in a transaction.",
                source_refs=[sample_ref],
            )
        ],
        questions=[
            QuestionItem(
                id="q-sample-01-mcq",
                lesson_id="sample-01",
                kind="mcq",
                difficulty="easy",
                prompt_md=f"Which interval always contains {inline_math}\\text{{Support}}(A){inline_math}?",
                options=[
                    f"{inline_math}[0, 1]{inline_math}",
                    f"{inline_math}[-1, 1]{inline_math}",
                    f"{inline_math}[0, +\\infty){inline_math}",
                    f"{inline_math}(1, 100]{inline_math}",
                ],
                correct_option_index=0,
                answer_md=f"{inline_math}[0, 1]{inline_math}",
                solution_steps_md=(
                    f"The numerator counts transactions containing {inline_math}A{inline_math} "
                    f"(from {inline_math}0{inline_math} to {inline_math}|D|{inline_math}), "
                    f"and the denominator is {inline_math}|D|{inline_math}, so the ratio always lies in {inline_math}[0, 1]{inline_math}."
                ),
                source_refs=[sample_ref],
            ),
            QuestionItem(
                id="q-sample-01-calc",
                lesson_id="sample-01",
                kind="calculation",
                difficulty="medium",
                prompt_md=(
                    "Out of 5 receipts, 2 contain both coffee and pastry. "
                    f"Compute {inline_math}\\text{{Support}}(\\{{\\text{{coffee}}, \\text{{pastry}}\\}}){inline_math}."
                ),
                options=[],
                correct_option_index=None,
                answer_md="0.4 (40%)",
                solution_steps_md=(
                    f"Step 1: {inline_math}|D| = 5{inline_math}. "
                    f"Step 2: Transactions containing both items = {inline_math}2{inline_math}. "
                    f"Step 3: {inline_math}\\text{{Support}} = \\frac{{2}}{{5}} = 0.4{inline_math}."
                ),
                source_refs=[sample_ref],
            ),
        ],
    )


def export_spec_files() -> Path:
    SPEC_DIR.mkdir(parents=True, exist_ok=True)
    sample_lesson = build_sample_lesson()
    sample_course = CoursePack(
        course_id="sample-course",
        title="Clutched Sample Course",
        subtitle="Canonical reference format for course packs",
        language="en",
        features=CourseFeatures(),
        pdf_files=["slide_01_sample.pdf"],
        connections=[],
        lessons=[sample_lesson],
    )
    outputs = {
        "course.schema.json": CoursePack.model_json_schema(),
        "lesson.schema.json": LessonPayload.model_json_schema(),
        "sample_lesson.json": sample_lesson.model_dump(),
        "sample_course.json": sample_course.model_dump(),
    }
    for file_name, payload in outputs.items():
        target = SPEC_DIR / file_name
        target.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return SPEC_DIR