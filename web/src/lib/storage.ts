export type ThemeMode = 'light' | 'dark'

export interface QuizAnswerState {
  selectedIndex?: number
  revealed?: boolean
  selfGrade?: 'correct' | 'review'
}

export interface CourseProgress {
  completedLessonIds: string[]
  quizAnswers: Record<string, QuizAnswerState>
  lastLessonId?: string
}

type ProgressStore = Record<string, CourseProgress>

const PROGRESS_KEY = 'clutched:progress:v1'
const THEME_KEY = 'clutched:theme:v1'

export function emptyCourseProgress(): CourseProgress {
  return {
    completedLessonIds: [],
    quizAnswers: {},
  }
}

export function loadProgressStore(): ProgressStore {
  try {
    const raw = window.localStorage.getItem(PROGRESS_KEY)
    if (!raw) return {}
    const parsed: unknown = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return {}
    return parsed as ProgressStore
  } catch {
    return {}
  }
}

function saveProgressStore(store: ProgressStore): void {
  try {
    window.localStorage.setItem(PROGRESS_KEY, JSON.stringify(store))
  } catch {
    // Ignore storage quota or privacy mode errors
  }
}

export function getCourseProgress(store: ProgressStore, courseId: string): CourseProgress {
  const entry = store[courseId]
  if (!entry) return emptyCourseProgress()
  return {
    completedLessonIds: Array.isArray(entry.completedLessonIds) ? entry.completedLessonIds : [],
    quizAnswers: entry.quizAnswers && typeof entry.quizAnswers === 'object' ? entry.quizAnswers : {},
    lastLessonId: entry.lastLessonId,
  }
}

export function updateCourseProgress(
  courseId: string,
  updater: (current: CourseProgress) => CourseProgress,
): CourseProgress {
  const store = loadProgressStore()
  const next = updater(getCourseProgress(store, courseId))
  store[courseId] = next
  saveProgressStore(store)
  return next
}

export function clearCourseProgress(courseId: string): CourseProgress {
  const store = loadProgressStore()
  delete store[courseId]
  saveProgressStore(store)
  return emptyCourseProgress()
}

export function loadTheme(): ThemeMode {
  try {
    const saved = window.localStorage.getItem(THEME_KEY)
    if (saved === 'light' || saved === 'dark') return saved
  } catch {
    // Fall through to system preference
  }
  if (typeof window !== 'undefined' && window.matchMedia('(prefers-color-scheme: dark)').matches) {
    return 'dark'
  }
  return 'light'
}

export function saveTheme(theme: ThemeMode): void {
  try {
    window.localStorage.setItem(THEME_KEY, theme)
  } catch {
    // Ignore storage errors
  }
}