import json
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator


SCHEMA_VERSION = "1.0"
ExamWeight = Literal["high", "medium", "low"]
Difficulty = Literal["easy", "medium", "hard"]
ContentOrigin = Literal["from_slide", "ai_expanded"]
QuestionKind = Literal["mcq", "calculation"]


class SourceRef(BaseModel):
    file_id: str = Field(
        description="Tên file PDF trong courses/<course>/raw/, ví dụ: slide_02_apriori.pdf"
    )
    pages: list[int] = Field(
        description="Danh sách số trang bắt đầu từ 1, ví dụ: [5, 6]"
    )

    @field_validator("pages")
    @classmethod
    def pages_must_be_positive(cls, value: list[int]) -> list[int]:
        if any(p < 1 for p in value):
            raise ValueError("Số trang trong SourceRef.pages phải từ 1 trở lên")
        return sorted(set(value))


class SkeletonLesson(BaseModel):
    id: str = Field(description="Mã bài học ngắn gọn không dấu, ví dụ: dm-01-intro")
    order: int = Field(description="Thứ tự bài học, bắt đầu từ 1")
    title: str = Field(description="Tiêu đề bài học")
    exam_weight: ExamWeight = Field(
        description="Mức độ trọng tâm thi: high, medium, low"
    )
    pdf_file: str = Field(description="Tên file slide chính của bài học này")
    page_start: int = Field(description="Trang bắt đầu (tính từ 1)")
    page_end: int = Field(description="Trang kết thúc (tính từ 1)")
    key_topics: list[str] = Field(
        default_factory=list,
        description="Các đề mục, thuật toán hoặc khái niệm chính trong phần này",
    )
    slide_gaps: list[str] = Field(
        default_factory=list,
        description="Các chỗ slide ghi quá ngắn, thiếu trực giác hoặc thiếu ví dụ cần AI đào sâu",
    )
    extra_refs: list[SourceRef] = Field(
        default_factory=list,
        description="Tài liệu bổ trợ thêm nếu có, ví dụ: chương giáo trình PDF",
    )

    @model_validator(mode="after")
    def check_page_range(self) -> "SkeletonLesson":
        if self.page_start < 1 or self.page_end < self.page_start:
            raise ValueError(
                f"Khoảng trang không hợp lệ cho {self.id}: {self.page_start}-{self.page_end}"
            )
        return self


class CourseSkeleton(BaseModel):
    schema_version: Literal["1.0"] = Field(
        default=SCHEMA_VERSION,
        description="Phiên bản định dạng dữ liệu Clutched",
    )
    course_id: str = Field(description="Mã khóa học không dấu, ví dụ: data-mining")
    title: str = Field(description="Tên đầy đủ của khóa học")
    language: Literal["vi", "en"] = "vi"
    pdf_files: list[str] = Field(
        default_factory=list,
        description="Toàn bộ file PDF đã quét trong thư mục raw/",
    )
    lessons: list[SkeletonLesson] = Field(default_factory=list)


class KnowledgeBlock(BaseModel):
    title: str = Field(description="Tiêu đề mục kiến thức")
    origin: ContentOrigin = Field(
        description="Ghi from_slide nếu bám sát ý trên slide; ghi ai_expanded nếu AI bổ sung trực giác, ví dụ hoặc giải thích sâu hơn"
    )
    intuition: str = Field(
        description="Giải thích trực giác ngắn gọn, dễ hiểu trước khi đi vào công thức hoặc định nghĩa"
    )
    summary_md: str = Field(
        description="Nội dung chi tiết bằng Markdown, giữ thuật ngữ tiếng Anh trong ngoặc, công thức toán bọc trong $...$ hoặc $$...$$"
    )
    worked_example_md: str | None = Field(
        default=None,
        description="Ví dụ chạy tay từng bước, ưu tiên trình bày bằng bảng Markdown qua từng vòng lặp đối với thuật toán",
    )
    exam_pitfall: str | None = Field(
        default=None,
        description="Lỗi sai phổ biến hoặc bẫy đề thi cần tránh",
    )
    source_refs: list[SourceRef] = Field(
        default_factory=list,
        description="Trích dẫn nguồn gồm file_id và số trang gốc",
    )


class FormulaItem(BaseModel):
    id: str = Field(description="Mã công thức duy nhất, ví dụ: f-dm-01-support")
    lesson_id: str = Field(description="Mã bài học chứa công thức này")
    name: str = Field(description="Tên công thức, giữ thuật ngữ tiếng Anh nếu có")
    latex: str = Field(description="Chuỗi LaTeX thuần cho KaTeX, không kèm dấu $$ hoặc $")
    variables_md: str = Field(description="Giải thích ngắn gọn từng biến số trong công thức")
    when_to_use: str | None = Field(
        default=None,
        description="Khi nào nên áp dụng công thức này khi làm bài thi",
    )
    source_refs: list[SourceRef] = Field(default_factory=list)


class GlossaryItem(BaseModel):
    id: str = Field(description="Mã thuật ngữ duy nhất, ví dụ: g-dm-01-itemset")
    lesson_id: str = Field(description="Mã bài học liên quan")
    term_en: str = Field(description="Thuật ngữ tiếng Anh gốc")
    term_vi: str = Field(description="Tên tiếng Việt dễ hiểu")
    definition: str = Field(description="Định nghĩa ngắn gọn 1 đến 2 câu để học thuộc nhanh")
    source_refs: list[SourceRef] = Field(default_factory=list)


class QuestionItem(BaseModel):
    id: str = Field(description="Mã câu hỏi duy nhất, ví dụ: q-dm-01-01")
    lesson_id: str = Field(description="Mã bài học liên quan")
    kind: QuestionKind = Field(description="Chọn mcq cho trắc nghiệm hoặc calculation cho bài tính toán")
    difficulty: Difficulty = Field(description="Độ khó: easy, medium, hard")
    prompt_md: str = Field(description="Đề bài, hỗ trợ Markdown và LaTeX $...$")
    options: list[str] = Field(
        default_factory=list,
        description="Đúng 4 lựa chọn nếu kind='mcq'; để mảng rỗng [] nếu kind='calculation'",
    )
    correct_option_index: int | None = Field(
        default=None,
        description="Chỉ số đáp án đúng từ 0 đến 3 nếu kind='mcq'; để null nếu kind='calculation'",
    )
    answer_md: str = Field(
        description="Đáp án cuối cùng ngắn gọn để đối chiếu nhanh"
    )
    solution_steps_md: str = Field(
        description="Lời giải chi tiết từng bước, hỗ trợ Markdown và LaTeX"
    )
    source_refs: list[SourceRef] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_question_shape(self) -> "QuestionItem":
        if self.kind == "mcq":
            if len(self.options) != 4:
                raise ValueError(
                    f"Câu trắc nghiệm {self.id} phải có đúng 4 lựa chọn (hiện có {len(self.options)})"
                )
            if self.correct_option_index is None or not (0 <= self.correct_option_index <= 3):
                raise ValueError(
                    f"Câu trắc nghiệm {self.id} phải có correct_option_index trong khoảng 0 đến 3"
                )
        return self


class LessonPayload(BaseModel):
    id: str = Field(description="Khớp với SkeletonLesson.id")
    order: int
    title: str
    summary: str = Field(description="Tóm tắt mục tiêu bài học trong 2 đến 3 câu")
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
    note: str = Field(description="Giải thích ngắn vì sao hai bài học này liên kết với nhau")


class CourseFeatures(BaseModel):
    has_formulas: bool = True
    has_glossary: bool = True
    has_calculations: bool = True
    has_connections: bool = True


class CoursePack(BaseModel):
    schema_version: Literal["1.0"] = Field(
        default=SCHEMA_VERSION,
        description="Phiên bản định dạng dữ liệu Clutched",
    )
    course_id: str
    title: str
    subtitle: str | None = None
    language: Literal["vi", "en"] = "vi"
    features: CourseFeatures = Field(default_factory=CourseFeatures)
    pdf_files: list[str] = Field(default_factory=list)
    connections: list[LessonConnection] = Field(default_factory=list)
    lessons: list[LessonPayload] = Field(default_factory=list)


def export_spec_files() -> Path:
    spec_dir = Path(__file__).resolve().parent.parent / "spec"
    spec_dir.mkdir(parents=True, exist_ok=True)

    sample_ref = SourceRef(file_id="slide_01_sample.pdf", pages=[2, 3])

    sample_lesson = LessonPayload(
        id="sample-01",
        order=1,
        title="Độ hỗ trợ trong khai phá luật kết hợp",
        summary="Giới thiệu khái niệm tập mục phổ biến và cách tính độ hỗ trợ (Support) trên dữ liệu giao dịch.",
        exam_weight="high",
        source_refs=[sample_ref],
        blocks=[
            KnowledgeBlock(
                title="Khái niệm độ hỗ trợ (Support)",
                origin="ai_expanded",
                intuition="Đo xem một món hoặc combo xuất hiện thường xuyên đến đâu trong toàn bộ hóa đơn.",
                summary_md="Cho tập dữ liệu giao dịch $D$ và tập mục $A$. **Support** là tỷ lệ giao dịch chứa đồng thời mọi phần tử trong $A$.",
                worked_example_md="| Hóa đơn | Mặt hàng |\n| --- | --- |\n| T1 | Sữa, Bánh |\n| T2 | Sữa |\n| T3 | Bánh |\n| T4 | Sữa, Bánh |\n\nTập $\\{\\text{Sữa}, \\text{Bánh}\\}$ xuất hiện ở 2/4 hóa đơn nên $\\text{Support} = 0.5$.",
                exam_pitfall="Đừng nhầm Support (chia cho tổng số giao dịch $|D|$) với Confidence (chỉ chia cho số giao dịch chứa vế trái).",
                source_refs=[sample_ref],
            )
        ],
        formulas=[
            FormulaItem(
                id="f-sample-01-support",
                lesson_id="sample-01",
                name="Độ hỗ trợ (Support)",
                latex=r"\text{Support}(A) = \frac{|\{t \in D : A \subseteq t\}|}{|D|}",
                variables_md="$D$: tập toàn bộ giao dịch; $A$: tập mục cần xét; $|D|$: tổng số giao dịch.",
                when_to_use="Dùng để lọc bỏ các tập mục hiếm trước khi sinh luật kết hợp.",
                source_refs=[sample_ref],
            )
        ],
        glossary=[
            GlossaryItem(
                id="g-sample-01-itemset",
                lesson_id="sample-01",
                term_en="Itemset",
                term_vi="Tập mục",
                definition="Một tập hợp gồm một hoặc nhiều mặt hàng xuất hiện cùng nhau trong giao dịch.",
                source_refs=[sample_ref],
            )
        ],
        questions=[
            QuestionItem(
                id="q-sample-01-mcq",
                lesson_id="sample-01",
                kind="mcq",
                difficulty="easy",
                prompt_md="Giá trị của $\\text{Support}(A)$ luôn nằm trong đoạn nào?",
                options=["$[0, 1]$", "$[-1, 1]$", "$[0, +\\infty)$", "$(1, 100]$"],
                correct_option_index=0,
                answer_md="$[0, 1]$",
                solution_steps_md="Tử số là số giao dịch chứa $A$ (từ $0$ đến $|D|$), mẫu số là $|D|$ nên tỷ lệ luôn thuộc $[0, 1]$.",
                source_refs=[sample_ref],
            ),
            QuestionItem(
                id="q-sample-01-calc",
                lesson_id="sample-01",
                kind="calculation",
                difficulty="medium",
                prompt_md="Trong 5 hóa đơn có 2 hóa đơn chứa cả cà phê và bánh ngọt. Tính $\\text{Support}(\\{\\text{cà phê}, \\text{bánh ngọt}\\})$.",
                options=[],
                correct_option_index=None,
                answer_md="0.4 (tức 40%)",
                solution_steps_md="Bước 1: Xác định $|D| = 5$. Bước 2: Số giao dịch chứa cả hai món là $2$. Bước 3: $\\text{Support} = \\frac{2}{5} = 0.4$.",
                source_refs=[sample_ref],
            ),
        ],
    )

    sample_course = CoursePack(
        course_id="sample-course",
        title="Khóa học mẫu Clutched",
        subtitle="Ví dụ chuẩn để tham khảo định dạng đầu vào",
        language="vi",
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
        target = spec_dir / file_name
        target.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return spec_dir


if __name__ == "__main__":
    out_dir = export_spec_files()
    print(f"OK! Đã cập nhật schema v{SCHEMA_VERSION} và xuất bộ spec vào: {out_dir}")