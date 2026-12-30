export type Language = 'vi' | 'en'
export type ExamWeight = 'high' | 'medium' | 'low'
export type BlockOrigin = 'from_slide' | 'ai_expanded'
export type QuestionKind = 'mcq' | 'calculation'
export type Difficulty = 'easy' | 'medium' | 'hard'
export type ConnectionRelation = 'prerequisite' | 'extends' | 'contrasts_with'

export interface SourceRef {
  file_id: string
  pages: number[]
}

export interface CourseFeatures {
  has_formulas: boolean
  has_glossary: boolean
  has_calculations: boolean
  has_connections: boolean
}

export interface KnowledgeBlock {
  title: string
  origin: BlockOrigin
  intuition: string
  summary_md: string
  worked_example_md?: string | null
  exam_pitfall?: string | null
  source_refs?: SourceRef[]
}

export interface FormulaItem {
  id: string
  lesson_id: string
  name: string
  latex: string
  variables_md: string
  when_to_use?: string | null
  source_refs?: SourceRef[]
}

export interface GlossaryItem {
  id: string
  lesson_id: string
  term_en: string
  term_vi: string
  definition: string
  source_refs?: SourceRef[]
}

export interface QuestionItem {
  id: string
  lesson_id: string
  kind: QuestionKind
  difficulty: Difficulty
  prompt_md: string
  options?: string[]
  correct_option_index?: number | null
  answer_md: string
  solution_steps_md: string
  source_refs?: SourceRef[]
}

export interface LessonPayload {
  id: string
  order: number
  title: string
  summary: string
  exam_weight: ExamWeight
  source_refs?: SourceRef[]
  blocks?: KnowledgeBlock[]
  formulas?: FormulaItem[]
  glossary?: GlossaryItem[]
  questions?: QuestionItem[]
}

export interface LessonConnection {
  from_lesson_id: string
  to_lesson_id: string
  relation: ConnectionRelation
  note: string
}

export interface CoursePack {
  schema_version: '1.0'
  course_id: string
  title: string
  subtitle?: string | null
  language: Language
  features: CourseFeatures
  pdf_files?: string[]
  connections?: LessonConnection[]
  lessons?: LessonPayload[]
}

export interface CourseManifestEntry {
  course_id: string
  title: string
  subtitle?: string | null
  language: Language
  lesson_count: number
  formula_count: number
  glossary_count: number
  question_count: number
  connection_count: number
  pdf_count: number
  features: CourseFeatures
  course_url: string
  pdf_base_url: string
}

export interface CourseManifest {
  schema_version: string
  courses: CourseManifestEntry[]
}