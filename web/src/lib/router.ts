import { useEffect, useState } from 'react'

export type CourseTab = 'overview' | 'lesson' | 'formulas' | 'glossary' | 'practice' | 'connections'

export type Route =
  | { page: 'library' }
  | { page: 'course'; courseId: string; tab: Exclude<CourseTab, 'lesson'> }
  | { page: 'course'; courseId: string; tab: 'lesson'; lessonId: string }

function safeDecode(segment: string): string {
  try {
    return decodeURIComponent(segment)
  } catch {
    return segment
  }
}

export function parseHash(rawHash: string): Route {
  const cleaned = rawHash.replace(/^#/, '').replace(/^\/+/, '').replace(/\/+$/, '')
  if (!cleaned) return { page: 'library' }

  const parts = cleaned.split('/').map(safeDecode)
  if (parts[0] !== 'course' || !parts[1]) {
    return { page: 'library' }
  }

  const courseId = parts[1]
  const section = parts[2] ?? 'overview'

  if (section === 'lesson' && parts[3]) {
    return { page: 'course', courseId, tab: 'lesson', lessonId: parts[3] }
  }
  if (section === 'formulas' || section === 'glossary' || section === 'practice' || section === 'connections') {
    return { page: 'course', courseId, tab: section }
  }
  return { page: 'course', courseId, tab: 'overview' }
}

export function coursePath(courseId: string, tab: Exclude<CourseTab, 'lesson'> = 'overview'): string {
  const id = encodeURIComponent(courseId)
  return tab === 'overview' ? `#/course/${id}` : `#/course/${id}/${tab}`
}

export function lessonPath(courseId: string, lessonId: string): string {
  return `#/course/${encodeURIComponent(courseId)}/lesson/${encodeURIComponent(lessonId)}`
}

export function navigateTo(hash: string): void {
  if (window.location.hash !== hash) {
    window.location.hash = hash
  }
}

export function useHashRoute(): Route {
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash))

  useEffect(() => {
    const onHashChange = () => {
      setRoute(parseHash(window.location.hash))
      window.scrollTo({ top: 0, behavior: 'auto' })
    }
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])

  return route
}