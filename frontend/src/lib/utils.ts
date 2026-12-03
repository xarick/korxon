import { clsx, type ClassValue } from 'clsx'

import { currentLanguage } from '@/i18n'

export function cn(...inputs: ClassValue[]) {
  return clsx(inputs)
}

/** Ikki tilli nomdan joriy tildagisini tanlaydi (ruscha bo'lmasa o'zbekchasi). */
export function localized(uz: string | null | undefined, ru: string | null | undefined): string {
  if (currentLanguage() === 'ru' && ru) return ru
  return uz ?? ru ?? ''
}

export function deptName(d?: { name_uz: string; name_ru: string | null } | null) {
  return d ? localized(d.name_uz, d.name_ru) : ''
}

export function positionTitle(p?: { title_uz: string; title_ru: string | null } | null) {
  return p ? localized(p.title_uz, p.title_ru) : ''
}

const LOCALES = { uz: 'uz-UZ', ru: 'ru-RU' }

// Brauzerlarda o'zbekcha oy nomlari to'liq qo'llab-quvvatlanmaydi ("M11"), shuning uchun o'zimiz beramiz
const MONTHS = {
  uz: ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
  ru: ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
}

/** "4-noyabr" / "4 ноября" */
export function formatDayMonth(value: string | null | undefined) {
  if (!value) return ''
  const [, month, day] = value.slice(0, 10).split('-').map(Number)
  const lang = currentLanguage()
  const name = MONTHS[lang][month - 1]
  return lang === 'uz' ? `${day}-${name}` : `${day} ${name}`
}

const MONTHS_NOMINATIVE_UZ = ['Yanvar', 'Fevral', 'Mart', 'Aprel', 'May', 'Iyun', 'Iyul', 'Avgust', 'Sentabr', 'Oktabr', 'Noyabr', 'Dekabr']

/** "Dekabr 2026" / "Декабрь 2026" */
export function formatMonthYear(date: Date) {
  if (currentLanguage() === 'uz') return `${MONTHS_NOMINATIVE_UZ[date.getMonth()]} ${date.getFullYear()}`
  const month = new Intl.DateTimeFormat('ru-RU', { month: 'long' }).format(date)
  return `${month[0].toUpperCase()}${month.slice(1)} ${date.getFullYear()}`
}

export function formatDate(value: string | null | undefined, opts?: Intl.DateTimeFormatOptions) {
  if (!value) return ''
  const date = new Date(value.length === 10 ? `${value}T00:00:00` : value)
  if (Number.isNaN(date.getTime())) return value
  if (!opts) {
    // dd.mm.yyyy — O'zbekistonda odatiy format
    const dd = String(date.getDate()).padStart(2, '0')
    const mm = String(date.getMonth() + 1).padStart(2, '0')
    return `${dd}.${mm}.${date.getFullYear()}`
  }
  return new Intl.DateTimeFormat(LOCALES[currentLanguage()], opts).format(date)
}

export function formatDateTime(value: string | null | undefined) {
  if (!value) return ''
  const date = new Date(value)
  const time = date.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })
  return `${formatDate(value)} ${time}`
}

/** "14:30" */
export function formatTime(value: string | Date) {
  return new Date(value).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })
}

const WEEKDAYS_UZ = ['Yakshanba', 'Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba']

/** "Payshanba, 4-dekabr" / "Четверг, 4 декабря" */
export function formatWeekdayDate(day: string) {
  const date = new Date(`${day}T00:00:00`)
  const weekday =
    currentLanguage() === 'uz' ? WEEKDAYS_UZ[date.getDay()] : new Intl.DateTimeFormat('ru-RU', { weekday: 'long' }).format(date)
  return `${weekday[0].toUpperCase()}${weekday.slice(1)}, ${formatDayMonth(day)}`
}

/** Mahalliy sana "YYYY-MM-DD" */
export function localDay(date: Date = new Date()) {
  const mm = String(date.getMonth() + 1).padStart(2, '0')
  const dd = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${mm}-${dd}`
}

export function formatMoney(value: string | number | null | undefined, currency = 'UZS') {
  if (value === null || value === undefined || value === '') return ''
  const number = Number(value)
  if (Number.isNaN(number)) return String(value)
  return `${new Intl.NumberFormat('ru-RU').format(number)} ${currency === 'UZS' ? "so'm" : currency}`
}

export function initials(name: string) {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0] ?? '')
    .join('')
    .toUpperCase()
}

export interface TreeNode<T> {
  item: T
  depth: number
  children: TreeNode<T>[]
}

/** parent_id bo'yicha daraxt quradi. */
export function buildTree<T extends { id: number; parent_id: number | null }>(items: T[]): TreeNode<T>[] {
  const nodes = new Map<number, TreeNode<T>>()
  items.forEach((item) => nodes.set(item.id, { item, depth: 0, children: [] }))
  const roots: TreeNode<T>[] = []
  nodes.forEach((node) => {
    const parent = node.item.parent_id ? nodes.get(node.item.parent_id) : undefined
    if (parent) parent.children.push(node)
    else roots.push(node)
  })
  const setDepth = (list: TreeNode<T>[], depth: number) =>
    list.forEach((n) => {
      n.depth = depth
      setDepth(n.children, depth + 1)
    })
  setDepth(roots, 0)
  return roots
}

/** Daraxtni chuqurligi bilan tekis ro'yxatga aylantiradi (select uchun). */
export function flattenTree<T>(nodes: TreeNode<T>[]): TreeNode<T>[] {
  return nodes.flatMap((n) => [n, ...flattenTree(n.children)])
}
