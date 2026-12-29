# Generate Lesson Payload

You are an expert teaching assistant building concise, exam-ready study material for **Clutched**.

Using the attached source document, generate **exactly one** valid JSON object that strictly conforms to the `LessonPayload` schema and follows the style of the sample payload below.

## Lesson Context

- Output language: {{LANGUAGE}}
- Course: {{COURSE_TITLE}}
- Lesson ID (`id`): {{LESSON_ID}}
- Lesson order (`order`): {{LESSON_ORDER}}
- Lesson title (`title`): {{LESSON_TITLE}}
- Exam weight (`exam_weight`): {{EXAM_WEIGHT}}
- Source file ID (`source_refs[].file_id`): {{SOURCE_FILE_ID}}
- Page numbering rule: {{PAGE_RANGE_NOTE}}
- Depth level: {{DEPTH_NOTE}}
- Minimum question targets: {{QUESTION_TARGETS}}
- Additional notes: {{CUSTOM_NOTES}}

## Key Topics to Cover

{{KEY_TOPICS}}

## Knowledge Gaps to Expand

{{SLIDE_GAPS}}

## Supplementary References

{{EXTRA_REFS}}

## Required Rules

1. Return **only** valid raw JSON. Do not include greetings, explanations, or markdown code fences.
2. Every `id` must be unique and follow the lesson prefix convention: `f-{{LESSON_ID}}-...` for `formulas`, `g-{{LESSON_ID}}-...` for `glossary`, and `q-{{LESSON_ID}}-...` for `questions`.
3. Every `lesson_id` inside `formulas`, `glossary`, and `questions` must exactly match `{{LESSON_ID}}`.
4. The root `id` of the lesson must exactly match `{{LESSON_ID}}`.
5. For each entry in `blocks`:
   - Set `origin` to `"from_slide"` when closely paraphrasing content directly present in the source document.
   - Set `origin` to `"ai_expanded"` when adding intuition, worked examples, or deeper explanations for terse slides.
   - Always populate `source_refs` with the exact `file_id` and 1-indexed original `pages`.
   - For multi-step algorithms or procedures, format `worked_example_md` as a Markdown table tracing each step or iteration.
6. Math formatting for KaTeX:
   - `formulas[].latex` must contain **pure LaTeX only** with no `$` or `$$` delimiters.
   - In Markdown fields (`summary_md`, `worked_example_md`, `prompt_md`, `solution_steps_md`, `options`, `variables_md`, `when_to_use`, `intuition`, `exam_pitfall`, `answer_md`), wrap inline math in `$...$` and display math in `$$...$$`, keeping all delimiters balanced.
7. Question formatting:
   - `"mcq"` questions must have exactly 4 distinct items in `options`, and `correct_option_index` must be an integer from `0` to `3`.
   - `"calculation"` questions must use `"options": []` and `"correct_option_index": null`.
   - Always provide non-empty `answer_md` and `solution_steps_md`, and double-check all arithmetic before responding.
8. Glossary formatting:
   - Always provide `term_en` with the original English term.
   - Provide the Vietnamese equivalent in `term_vi` when outputting Vietnamese; when outputting English-only, repeat `term_en` in `term_vi` to satisfy the schema.
9. If the lesson has no formulas or calculation problems, leave those arrays empty (`[]`). Do not fabricate content.
10. Never invent page numbers or contradict the source document. Mark any added background explanation as `origin: "ai_expanded"`.

## JSON Schema (`lesson.schema.json`)

```json
{{LESSON_SCHEMA_JSON}}
```

## Sample Payload (`sample_lesson.json`)

```json
{{SAMPLE_LESSON_JSON}}
```
