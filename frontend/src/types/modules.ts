/** Hujjatlar, onboarding, bilimlar bazasi, helpdesk, kurslar va ombor tiplari (backend sxemalari). */
import type { Audience, AudienceIn, EmployeeMini, UserMini } from './api'

export type ModuleCode =
  | 'tasks' | 'requests' | 'attendance' | 'bookings' | 'announcements' | 'documents' | 'knowledge' | 'helpdesk'
  | 'assessments' | 'courses' | 'surveys' | 'candidates' | 'onboarding' | 'assets' | 'warehouse'

interface Named {
  id: number
  name_uz: string
  name_ru: string | null
}

// ── Hujjatlar ──
export type DocumentKind = 'order' | 'contract' | 'reference' | 'policy' | 'other'
export type DocumentStatus = 'draft' | 'issued' | 'cancelled'

export interface DocumentTemplateIn {
  name: string
  kind: DocumentKind
  description: string | null
  body: string | null
  number_prefix: string | null
  requires_ack: boolean
  is_active: boolean
}

export interface DocumentTemplate extends DocumentTemplateIn {
  id: number
  file_name: string | null
  fields: string[]
}

export interface DocumentVariable {
  key: string
  label: string
  employee: boolean
}

export interface DocumentCreate {
  template_id: number | null
  kind: DocumentKind
  title: string
  doc_date: string
  body: string | null
  employee_ids: number[]
  values: Record<string, string>
  requires_ack: boolean
  audience: AudienceIn
}

export interface DocumentRow {
  id: number
  kind: DocumentKind
  status: DocumentStatus
  title: string
  number: string | null
  doc_date: string
  requires_ack: boolean
  employee: EmployeeMini | null
  created_at: string
  issued_at: string | null
  is_recipient: boolean
  acknowledged_at: string | null
  recipients_count: number | null
  acknowledged_count: number | null
}

export interface DocumentDetail extends DocumentRow {
  text: string
  body: string | null
  has_pdf: boolean
  unfilled: string[]
  cancel_reason: string | null
  created_by: UserMini | null
  audience: Audience | null
  recipients: { user: UserMini; acknowledged_at: string | null }[]
}

// ── Onboarding ──
export type ProcessKind = 'onboarding' | 'offboarding'
export type ProcessStatus = 'active' | 'completed' | 'cancelled'
export type AssigneeKind = 'employee' | 'manager' | 'initiator' | 'user'
export type StepAction = 'none' | 'return_assets' | 'close_account' | 'course'

export interface TemplateStepIn {
  title: string
  description: string | null
  action: StepAction
  course_id: number | null
  assignee_kind: AssigneeKind
  assignee_id: number | null
  due_days: number
}

interface OnboardingTemplateBase {
  kind: ProcessKind
  name: string
  description: string | null
  is_active: boolean
  auto_start: boolean
}

export interface OnboardingTemplateIn extends OnboardingTemplateBase {
  steps: TemplateStepIn[]
}

export interface OnboardingTemplate extends OnboardingTemplateBase {
  id: number
  steps: (Omit<TemplateStepIn, 'assignee_id'> & { assignee: UserMini | null })[]
}

export interface ProcessStep {
  id: number
  title: string
  description: string | null
  action: StepAction
  course: { id: number; title: string } | null
  assignee: UserMini | null
  due_date: string
  done_at: string | null
  done_by: UserMini | null
  note: string | null
  can_complete: boolean
}

export interface ProcessRow {
  id: number
  kind: ProcessKind
  name: string
  status: ProcessStatus
  employee: EmployeeMini
  start_date: string
  steps_total: number
  steps_done: number
  overdue: number
  completed_at: string | null
}

export interface ProcessDetail extends ProcessRow {
  created_by: UserMini | null
  steps: ProcessStep[]
  assets_left: number
}

export interface MyStep extends ProcessStep {
  process_id: number
  kind: ProcessKind
  employee: EmployeeMini
}

// ── Bilimlar bazasi ──
export interface KnowledgeCategory extends Named {
  sort_order: number
  articles_count: number
}

export interface ArticleIn {
  title: string
  body: string
  category_id: number | null
  is_published: boolean
  is_pinned: boolean
  audience: AudienceIn
  comment: string | null
  base_version: number | null
}

export interface ArticleRow {
  id: number
  title: string
  category: Named | null
  is_published: boolean
  is_pinned: boolean
  version: number
  author: UserMini | null
  created_at: string
  updated_at: string
  snippet: string
}

export interface ArticleDetail extends ArticleRow {
  body: string
  audience: Audience | null
}

export interface ArticleVersion {
  version: number
  title: string
  comment: string | null
  editor: UserMini | null
  created_at: string
}

// ── Helpdesk ──
export type TicketPriority = 'low' | 'normal' | 'high' | 'urgent'
export type TicketStatus = 'new' | 'in_progress' | 'waiting' | 'resolved' | 'closed'

export interface HelpdeskCategory extends Named {
  department: Named | null
  sla_hours: number | null
  is_active: boolean
}

export interface HelpdeskCategoryIn {
  name_uz: string
  name_ru: string | null
  department_id: number
  sla_hours: number | null
  is_active: boolean
}

export interface TicketCreate {
  category_id: number
  title: string
  description: string | null
  location: string | null
  priority: TicketPriority
  asset_id: number | null
}

export interface TicketRow {
  id: number
  title: string
  category: Named
  priority: TicketPriority
  status: TicketStatus
  requester: UserMini | null
  assignee: UserMini | null
  due_at: string | null
  created_at: string
  updated_at: string
  resolved_at: string | null
  rating: number | null
  is_overdue: boolean
}

export interface TicketEvent {
  id: number
  kind: 'comment' | 'internal' | 'status' | 'assigned'
  author: UserMini | null
  body: string
  created_at: string
}

export interface TicketDetail extends TicketRow {
  description: string | null
  location: string | null
  asset: { id: number; name: string; inventory_number: string } | null
  rating_comment: string | null
  events: TicketEvent[]
  is_agent: boolean
  can_rate: boolean
}

export interface HelpdeskStats {
  open: number
  unassigned: number
  overdue: number
  resolved_30d: number
  avg_hours: number | null
  avg_rating: number | null
}

// ── Kurslar ──
export type CourseStatus = 'draft' | 'published' | 'archived'

export interface CourseIn {
  title: string
  description: string | null
  is_open: boolean
  is_sequential: boolean
  has_certificate: boolean
  assessment_id: number | null
  lessons: { id: number | null; title: string; body: string | null; video_url: string | null; duration_minutes: number | null }[]
}

export interface Course {
  id: number
  title: string
  description: string | null
  status: CourseStatus
  is_open: boolean
  is_sequential: boolean
  has_certificate: boolean
  assessment: { id: number; title: string } | null
  lessons_count: number
  duration_minutes: number
  enrolled: boolean
  lessons_done: number
  due_date: string | null
  completed_at: string | null
  certificate_code: string | null
  enrolled_count: number | null
  completed_count: number | null
}

export interface Lesson {
  id: number
  title: string
  body: string | null
  video_url: string | null
  duration_minutes: number | null
  done: boolean
  locked: boolean
}

export interface CourseDetail extends Course {
  lessons: Lesson[]
  test_pending: boolean
}

export interface EnrollmentRow {
  id: number
  user: UserMini
  due_date: string | null
  created_at: string
  lessons_done: number
  completed_at: string | null
  test_percent: number | null
}

export interface CertificateCheck {
  full_name: string
  course: string
  completed_at: string
  organization: string | null
}

// ── Ombor (sonlar aniqlik uchun satr ko'rinishida keladi) ──
export type MovementKind = 'in' | 'out' | 'transfer' | 'adjust'

export interface WarehouseIn {
  name: string
  address: string | null
  is_active: boolean
}

export interface Warehouse extends WarehouseIn {
  id: number
}

export interface ProductIn {
  name: string
  sku: string | null
  category: string | null
  unit: string
  price: string | null
  min_quantity: string | null
  notes: string | null
  is_active: boolean
}

export interface Product extends ProductIn {
  id: number
  sku: string
  quantity: string
  is_low: boolean
}

export interface ProductDetail extends Product {
  balances: { warehouse: { id: number; name: string }; quantity: string }[]
}

export interface MovementIn {
  kind: MovementKind
  product_id: number
  warehouse_id: number
  to_warehouse_id: number | null
  quantity: string
  price: string | null
  partner: string | null
  document_no: string | null
  employee_id: number | null
  department_id: number | null
  note: string | null
}

export interface Movement {
  id: number
  kind: MovementKind
  product: { id: number; name: string; sku: string; unit: string }
  warehouse: { id: number; name: string }
  to_warehouse: { id: number; name: string } | null
  quantity: string
  balance_after: string
  price: string | null
  partner: string | null
  document_no: string | null
  employee: EmployeeMini | null
  department: Named | null
  note: string | null
  actor: UserMini | null
  created_at: string
}

export interface WarehouseSummary {
  products: number
  low: number
  value: string
  categories: string[]
  units: string[]
}

export interface ProductLabel {
  id: number
  sku: string
  name: string
  svg: string
}
