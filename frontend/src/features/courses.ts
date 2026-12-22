import type { Tone } from '@/components/ui'
import type { CourseStatus } from '@/types/modules'

export const COURSE_TONE: Record<CourseStatus, Tone> = { draft: 'amber', published: 'green', archived: 'gray' }

/** YouTube havolasini sahifa ichida ko'rsatish manzili. Boshqa havolalar yangi oynada ochiladi. */
export function videoEmbed(url: string): string | null {
  const id = /(?:youtu\.be\/|youtube\.com\/(?:watch\?(?:.*&)?v=|embed\/|shorts\/))([\w-]{11})/.exec(url)?.[1]
  return id ? `https://www.youtube-nocookie.com/embed/${id}` : null
}
