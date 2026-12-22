// Backend API tiplari (backend/app/modules/*/schemas.py bilan mos)

import type { ModuleCode } from './modules'

export type Language = 'uz' | 'ru'

/** Tizim rollari. Admin o'zi yangi rollar yaratishi mumkin, shuning uchun foydalanuvchi roli — `string`. */
export type SystemRole = 'super_admin' | 'admin' | 'director' | 'manager' | 'moderator' | 'employee'
export type Role = string

export type Permission =
  | 'employees.read_all'
  | 'employees.read_department'
  | 'employees.write'
  | 'employees.delete'
  | 'employees.import'
  | 'structure.manage'
  | 'organization.manage'
  | 'users.manage'
  | 'dashboard.org'
  | 'tasks.manage_all'
  | 'announcements.manage'
  | 'assessments.manage'
  | 'candidates.manage'
  | 'surveys.manage'
  | 'requests.manage'
  | 'requests.finance'
  | 'assets.manage'
  | 'bookings.manage'
  | 'attendance.manage'
  | 'documents.manage'
  | 'onboarding.manage'
  | 'knowledge.manage'
  | 'helpdesk.manage'
  | 'courses.manage'
  | 'warehouse.manage'
  | 'audit.read'
  | 'access.manage'

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface ApiErrorBody {
  detail?: {
    code: string
    message: string
    errors?: { field: string; message: string }[]
  }
}

export interface TokenResponse {
  access_token: string
  token_type: string
  expires_in: number
}

export interface User {
  id: number
  email: string | null
  phone: string | null
  full_name: string
  role: Role
  language: Language
  is_active: boolean
  telegram_linked: boolean
  email_notifications: boolean
  totp_enabled: boolean
  telegram_username: string | null
  employee_id: number | null
  last_login_at: string | null
  created_at: string
}

export interface EmployeeBrief {
  id: number
  employee_number: string | null
  full_name: string
  photo_url: string | null
  department_id: number | null
  position_id: number | null
}

export interface Me {
  user: User
  role: { code: string; name_uz: string; name_ru: string | null } | null
  permissions: Permission[]
  employee: EmployeeBrief | null
}

export interface Meta {
  app_name: string
  version: string
  organization_name: string | null
  organization_name_ru: string | null
  logo_url: string | null
  languages: Language[]
  default_language: Language
  demo_mode: boolean
  demo_accounts: { login: string; password: string; role: Role }[]
  telegram_enabled: boolean
  email_enabled: boolean
  telegram_bot_username: string | null
  password_reset_enabled: boolean
  /** Yoqilgan modullar */
  modules: ModuleCode[]
}

export interface LoginSession {
  id: string
  user_agent: string | null
  ip_address: string | null
  started_at: string
  last_used_at: string
  is_current: boolean
}

export interface ReminderSettings {
  enabled: boolean
  hour: number
}

// ── Tuzilma ──

export interface EmployeeMini {
  id: number
  full_name: string
  employee_number?: string | null
}

export interface Organization {
  id: number | null
  name_uz: string | null
  name_ru: string | null
  short_name: string | null
  legal_form: string | null
  description: string | null
  logo_url: string | null
  inn: string | null
  oked: string | null
  registration_number: string | null
  registration_date: string | null
  vat_number: string | null
  bank_name: string | null
  bank_account: string | null
  bank_mfo: string | null
  director_name: string | null
  accountant_name: string | null
  region: string | null
  district: string | null
  address_legal: string | null
  address_actual: string | null
  phone: string | null
  email: string | null
  website: string | null
  timezone: string
  default_language: Language
  work_week: string | null
  work_hours: string | null
}

export interface Branch {
  id: number
  name_uz: string
  name_ru: string | null
  code: string | null
  region: string | null
  district: string | null
  address: string | null
  phone: string | null
  email: string | null
  head_employee_id: number | null
  head: EmployeeMini | null
  is_main: boolean
  is_active: boolean
  sort_order: number
  notes: string | null
  employees_count: number
}

export interface Department {
  id: number
  name_uz: string
  name_ru: string | null
  short_name: string | null
  code: string | null
  parent_id: number | null
  branch_id: number | null
  head_employee_id: number | null
  head: EmployeeMini | null
  phone: string | null
  email: string | null
  location: string | null
  description: string | null
  is_active: boolean
  sort_order: number
  employees_count: number
}

export type PositionCategory = 'leadership' | 'manager' | 'specialist' | 'worker' | 'technical' | 'other'

export interface Position {
  id: number
  title_uz: string
  title_ru: string | null
  code: string | null
  department_id: number | null
  category: PositionCategory | null
  grade: string | null
  headcount: number | null
  min_salary: string | null
  max_salary: string | null
  description: string | null
  requirements: string | null
  responsibilities: string | null
  is_active: boolean
  sort_order: number
  employees_count: number
}

// ── Xodimlar ──

export type EmploymentStatus =
  | 'active'
  | 'probation'
  | 'on_leave'
  | 'maternity_leave'
  | 'suspended'
  | 'dismissed'

export interface Employee {
  id: number
  is_full: boolean
  employee_number: string | null
  full_name: string
  last_name: string
  first_name: string
  middle_name: string | null
  gender: 'male' | 'female' | null
  photo_url: string | null
  phone: string | null
  work_phone: string | null
  internal_phone: string | null
  email: string | null
  telegram_username: string | null
  office_location: string | null
  branch_id: number | null
  department_id: number | null
  position_id: number | null
  manager_id: number | null
  branch: { id: number; name_uz: string; name_ru: string | null } | null
  department: { id: number; name_uz: string; name_ru: string | null } | null
  position: { id: number; title_uz: string; title_ru: string | null } | null
  manager: EmployeeMini | null
  employment_status: EmploymentStatus
  hire_date: string | null
  user_id: number | null
  created_at: string | null
  updated_at: string | null
  // Qolgan maydonlar (to'liq ko'rinishda)
  [key: string]: unknown
}

export interface ImportReport {
  total: number
  created: number
  updated: number
  failed: number
  dry_run: boolean
  errors: { row: number; message: string }[]
}

// ── Boshqa ──

export interface Notification {
  id: number
  type: string
  title: string
  message: string | null
  link: string | null
  is_read: boolean
  created_at: string
}

export interface EmployeeCard {
  id: number
  full_name: string
  photo_url: string | null
  department: { id: number; name_uz: string; name_ru: string | null } | null
  position: { id: number; title_uz: string; title_ru: string | null } | null
  date: string | null
}

export interface DashboardStats {
  employees_total: number
  employees_active: number
  on_leave: number
  on_probation: number
  new_this_month: number
  departments_total: number
  branches_total: number
  positions_total: number
  by_department: { id: number | null; name_uz: string | null; name_ru: string | null; count: number }[]
  by_status: Record<string, number>
  birthdays: EmployeeCard[]
  recent_hires: EmployeeCard[]
  tasks_open: number
  tasks_overdue: number
  tasks_done_30d: number
  candidates_active: number
  attempts_pending_review: number
  surveys_active: number
}

// ── Foydalanuvchilar ma'lumotnomasi (ijrochi tanlash va h.k.) ──

export interface UserMini {
  id: number
  full_name: string
}

export interface DirectoryEntry {
  id: number
  full_name: string
  employee_id: number | null
  photo_url: string | null
  position_uz: string | null
  position_ru: string | null
  department_uz: string | null
  department_ru: string | null
}

// ── Vazifalar ──

export type TaskStatus = 'todo' | 'in_progress' | 'review' | 'done'
export type TaskPriority = 'low' | 'medium' | 'high' | 'urgent'

export type Recurrence = 'daily' | 'weekly' | 'monthly'

export interface Project {
  id: number
  name: string
  description: string | null
  is_archived: boolean
  owner: UserMini | null
  members: UserMini[]
  tasks_total: number
  tasks_done: number
  can_edit: boolean
}

export interface ChecklistItem {
  id: number
  text: string
  is_done: boolean
}

export interface Task {
  id: number
  title: string
  description: string | null
  status: TaskStatus
  priority: TaskPriority
  due_date: string | null
  creator: UserMini | null
  assignee: UserMini | null
  department: { id: number; name_uz: string; name_ru: string | null } | null
  sort_order: number
  completed_at: string | null
  created_at: string
  updated_at: string
  comments_count: number
  project: { id: number; name: string } | null
  recurrence: Recurrence | null
  watchers: UserMini[]
  checklist_total: number
  checklist_done: number
  can_edit: boolean
  can_move: boolean
}

export interface TaskComment {
  id: number
  body: string
  author: UserMini | null
  created_at: string
}

export interface TaskDetail extends Task {
  comments: TaskComment[]
  checklist: ChecklistItem[]
}

// ── RBAC ──

export interface PermissionGroup {
  module: string
  permissions: Permission[]
}

export interface AccessRole {
  id: number
  code: string
  name_uz: string
  name_ru: string | null
  description: string | null
  is_system: boolean
  permissions: Permission[]
  users_count: number
}

export interface UserGroup {
  id: number
  name_uz: string
  name_ru: string | null
  description: string | null
  permissions: Permission[]
  members_count: number
}

export interface UserGroupDetail extends UserGroup {
  members: UserMini[]
}

export type Effect = 'allow' | 'deny'

export interface UserAccess {
  user_id: number
  role: string
  role_permissions: Permission[]
  groups: { id: number; name_uz: string; name_ru: string | null; permissions: Permission[] }[]
  overrides: { permission: Permission; effect: Effect }[]
  effective: Permission[]
}

// ── Auditoriya ──

export interface Audience {
  all: boolean
  departments: number[]
  roles: string[]
  groups: number[]
  users: UserMini[]
}

export interface AudienceIn {
  all: boolean
  departments: number[]
  roles: string[]
  groups: number[]
  users: number[]
}

// ── E'lonlar ──

export interface Announcement {
  id: number
  title: string
  body: string
  is_pinned: boolean
  is_important: boolean
  expires_at: string | null
  is_expired: boolean
  author: UserMini | null
  created_at: string
  updated_at: string
  is_read: boolean
  audience: Audience | null
  read_count: number | null
}

export interface AnnouncementStats {
  audience_count: number
  read_count: number
  not_read: UserMini[]
}

// ── Testlar ──

export type AssessmentStatus = 'draft' | 'published' | 'archived'
export type QuestionKind = 'single' | 'multiple' | 'text'
export type AttemptStatus = 'in_progress' | 'pending_review' | 'graded'

export interface AssessmentOption {
  id: number
  text: string
  is_correct: boolean
}

export interface AssessmentQuestion {
  id: number
  kind: QuestionKind
  text: string
  points: number
  options: AssessmentOption[]
}

export interface Assessment {
  id: number
  title: string
  description: string | null
  status: AssessmentStatus
  time_limit_minutes: number | null
  pass_percent: number
  shuffle_questions: boolean
  shuffle_options: boolean
  max_attempts: number
  show_results: boolean
  created_at: string
  updated_at: string
  questions_count: number
  total_points: number
  assigned_count: number
  attempts_count: number
  pending_review: number
  editable: boolean
}

export interface AssessmentDetail extends Assessment {
  questions: AssessmentQuestion[]
}

export interface CandidateMini {
  id: number
  full_name: string
  position_title: string | null
}

export interface AttemptSummary {
  id: number
  status: AttemptStatus
  started_at: string
  submitted_at: string | null
  score: number | null
  max_score: number
  percent: number | null
  passed: boolean | null
}

export interface AssignmentRow {
  id: number
  user: UserMini | null
  candidate: CandidateMini | null
  due_date: string | null
  created_at: string
  attempts: AttemptSummary[]
}

export interface AttemptRow extends AttemptSummary {
  assessment_id: number
  assessment_title: string
  user: UserMini | null
  candidate: CandidateMini | null
}

export interface AttemptReview extends AttemptRow {
  answers: { question: AssessmentQuestion; option_ids: number[]; text: string | null; points: number | null }[]
}

export interface MyResult {
  score: number | null
  max_score: number
  percent: number | null
  passed: boolean | null
}

export interface MyAssessment {
  assessment_id: number
  title: string
  description: string | null
  time_limit_minutes: number | null
  questions_count: number
  max_attempts: number
  due_date: string | null
  attempts_used: number
  in_progress_attempt_id: number | null
  last_status: AttemptStatus | null
  can_start: boolean
  result: MyResult | null
}

export interface AttemptView {
  id: number
  assessment_id: number
  title: string
  description: string | null
  status: AttemptStatus
  started_at: string
  deadline_at: string | null
  submitted_at: string | null
  server_time: string
  questions: { id: number; kind: QuestionKind; text: string; points: number; options: { id: number; text: string }[] }[]
  answers: { question_id: number; option_ids: number[]; text: string | null }[]
  result: MyResult | null
}

// ── Nomzodlar ──

export type CandidateStatus = 'new' | 'testing' | 'completed' | 'interview' | 'offer' | 'hired' | 'rejected'
export type VacancyStatus = 'open' | 'paused' | 'closed'
export type InterviewResult = 'planned' | 'passed' | 'failed' | 'cancelled'

export interface VacancyMini {
  id: number
  title: string
  department_id: number | null
  position_id: number | null
}

export interface Vacancy extends VacancyMini {
  description: string | null
  headcount: number
  status: VacancyStatus
  department: { id: number; name_uz: string; name_ru: string | null } | null
  position: { id: number; title_uz: string; title_ru: string | null } | null
  created_at: string
  candidates_active: number
  candidates_hired: number
}

export interface Interview {
  id: number
  scheduled_at: string
  location: string | null
  interviewer: UserMini | null
  result: InterviewResult
  rating: number | null
  feedback: string | null
}

export interface MyInterview extends Interview {
  candidate: { id: number; full_name: string; position_title: string | null; vacancy: VacancyMini | null }
}

export interface Candidate {
  id: number
  full_name: string
  phone: string | null
  email: string | null
  position_title: string | null
  notes: string | null
  status: CandidateStatus
  login: string | null
  access_active: boolean
  access_expires_at: string | null
  access_closed_at: string | null
  last_login_at: string | null
  created_at: string
  vacancy: VacancyMini | null
  employee_id: number | null
  assigned_count: number
  finished_count: number
}

export interface CandidateDetail extends Candidate {
  assessments: MyAssessment[]
  interviews: Interview[]
  attempts: AttemptRow[]
}

export interface AccessCredentials {
  login: string
  password: string
  expires_at: string
  url: string
}

// ── So'rovnomalar ──

export type SurveyStatus = 'draft' | 'active' | 'closed'
export type SurveyQuestionKind = 'single' | 'multiple' | 'text' | 'rating'

export interface Survey {
  id: number
  title: string
  description: string | null
  status: SurveyStatus
  is_open: boolean
  is_anonymous: boolean
  results_visible: boolean
  ends_at: string | null
  published_at: string | null
  created_at: string
  author: UserMini | null
  questions_count: number
  responses_count: number | null
  has_responded: boolean
  can_see_results: boolean
  audience: Audience | null
}

export interface SurveyDetail extends Survey {
  questions: { id: number; kind: SurveyQuestionKind; text: string; required: boolean; options: { id: number; text: string }[] }[]
}

export interface SurveyResults {
  survey_id: number
  responses: number
  audience_count: number | null
  questions: {
    id: number
    kind: SurveyQuestionKind
    text: string
    answered: number
    options: { id: number; text: string; count: number }[]
    rating_avg: number | null
    rating_counts: Record<string, number>
    texts: { text: string; author: UserMini | null }[]
  }[]
}

// ── Shaxsiy dashboard ──

export interface MyDashboard {
  tasks_by_status: Partial<Record<TaskStatus, number>>
  tasks_overdue: number
  my_tasks: { id: number; title: string; status: TaskStatus; priority: TaskPriority; due_date: string | null }[]
  announcements_unread: number
  announcements: { id: number; title: string; is_important: boolean; is_pinned: boolean; is_read: boolean; created_at: string }[]
  assessments: { id: number; title: string; due_date: string | null; in_progress: boolean }[]
  surveys: { id: number; title: string; ends_at: string | null }[]
  birthdays: EmployeeCard[]
  todos: { kind: 'document' | 'onboarding' | 'course'; id: number; title: string; subtitle: string | null; due_date: string | null; link: string }[]
}

export interface Counters {
  tasks: number
  announcements: number
  assessments: number
  surveys: number
  review: number
  requests: number
  interviews: number
  documents: number
  onboarding: number
  helpdesk: number
  courses: number
}

// ── Arizalar ──

export type RequestType = 'vacation' | 'unpaid_leave' | 'sick_leave' | 'business_trip' | 'remote' | 'expense' | 'advance' | 'other'
export type RequestStatus = 'pending' | 'approved' | 'rejected' | 'cancelled'
export type ApprovalStage = 'manager' | 'hr' | 'finance'
export type ApprovalStatus = 'waiting' | 'pending' | 'approved' | 'rejected' | 'skipped'

type DepartmentRef = { id: number; name_uz: string; name_ru: string | null }

export interface EmployeeRequest {
  id: number
  type: RequestType
  status: RequestStatus
  requester: UserMini
  department: DepartmentRef | null
  start_date: string | null
  end_date: string | null
  days: number | null
  amount: string | null
  currency: string | null
  reason: string | null
  created_at: string
  decided_at: string | null
  cancelled_by: UserMini | null
  cancel_reason: string | null
  current_stage: ApprovalStage | null
  can_decide: boolean
  can_cancel: boolean
}

export interface RequestApproval {
  id: number
  step: number
  stage: ApprovalStage
  status: ApprovalStatus
  approver: UserMini | null
  decided_by: UserMini | null
  comment: string | null
  decided_at: string | null
}

export interface RequestDetail extends EmployeeRequest {
  approvals: RequestApproval[]
}

export interface VacationBalance {
  year: number
  entitled: number
  /** Yillik kunlar va o'tgan yildan qolgani (`entitled` — yig'indisi) */
  base: number
  carried: number
  used: number
  pending: number
  remaining: number
}

/** HR uchun: xodimning ta'til hisobi. */
export interface EmployeeVacation extends VacationBalance {
  vacation_days: number | null
  default_days: number
  note: string | null
  previous_remaining: number
}

export interface Delegation {
  id: number
  user: UserMini
  deputy: UserMini
  start_date: string
  end_date: string
}

export interface CalendarEntry {
  id: number
  user: UserMini
  department: DepartmentRef | null
  /** `null` — sababini ko'rish huquqi yo'q («ishda emas») */
  type: RequestType | null
  start_date: string
  end_date: string
}

// ── Aktivlar ──

export type AssetCategory =
  | 'computer'
  | 'laptop'
  | 'monitor'
  | 'peripheral'
  | 'phone'
  | 'printer'
  | 'network'
  | 'furniture'
  | 'vehicle'
  | 'tool'
  | 'other'
export type AssetStatus = 'in_stock' | 'in_use' | 'repair' | 'written_off' | 'lost'
export type AssetEventKind = 'created' | 'assigned' | 'returned' | 'repair' | 'written_off' | 'lost' | 'restored'

export interface Asset {
  id: number
  inventory_number: string
  name: string
  category: AssetCategory
  status: AssetStatus
  brand: string | null
  model: string | null
  serial_number: string | null
  purchase_date: string | null
  /** Faqat `assets.manage` ga ko'rinadi */
  purchase_price: string | null
  currency: string
  warranty_until: string | null
  branch: { id: number; name_uz: string; name_ru: string | null } | null
  department: { id: number; name_uz: string; name_ru: string | null } | null
  location: string | null
  holder: { id: number; full_name: string; employee_number: string | null } | null
  assigned_at: string | null
  notes: string | null
  created_at: string
}

export interface AssetEvent {
  id: number
  kind: AssetEventKind
  employee: { id: number; full_name: string } | null
  actor: UserMini | null
  note: string | null
  created_at: string
}

export interface AssetDetail extends Asset {
  events: AssetEvent[]
  can_manage: boolean
}

export interface AssetSummary {
  total: number
  by_status: Partial<Record<AssetStatus, number>>
  by_category: Partial<Record<AssetCategory, number>>
  value: Record<string, string>
  warranty_expiring: number
}

export interface AssetLabel {
  id: number
  inventory_number: string
  name: string
  svg: string
}

// ── Bron qilish ──

export type ResourceKind = 'room' | 'vehicle' | 'equipment'

export interface BookingResource {
  id: number
  name: string
  kind: ResourceKind
  description: string | null
  location: string | null
  capacity: number | null
  is_active: boolean
}

export interface Booking {
  id: number
  resource_id: number
  title: string
  note: string | null
  start_at: string
  end_at: string
  user: UserMini | null
  can_cancel: boolean
}

export interface MyBooking extends Booking {
  resource: BookingResource
}

// ── Audit ──

export type AuditAction = 'create' | 'update' | 'delete' | 'login' | 'login_failed' | 'password_reset'

export interface AuditEntry {
  id: number
  created_at: string
  actor_id: number | null
  actor_name: string | null
  action: AuditAction
  entity_type: string | null
  entity_id: number | null
  entity_label: string | null
  changes: Record<string, [unknown, unknown]> | null
  ip: string | null
  user_agent: string | null
}

// ── Biriktirilgan fayllar ──

export type AttachmentOwner = 'task' | 'announcement' | 'request' | 'document' | 'article' | 'ticket' | 'lesson'

export interface Attachment {
  id: number
  filename: string
  content_type: string
  size: number
  uploaded_by: UserMini | null
  can_delete: boolean
}

export interface AttachmentList {
  items: Attachment[]
  can_upload: boolean
}

// ── Davomat va ish kalendari ──

export type DayStatus =
  | 'present'
  | 'remote'
  | 'weekend'
  | 'holiday'
  | 'vacation'
  | 'unpaid'
  | 'sick'
  | 'trip'
  | 'absent'
  | 'none'
export type DayKind = 'holiday' | 'dayoff' | 'workday'
export type CalendarKind = 'work' | 'weekend' | DayKind
export type AttendanceSource = 'web' | 'telegram' | 'manual'

export interface AttendanceRecord {
  date: string
  check_in_at: string | null
  check_out_at: string | null
  in_source: AttendanceSource | null
  out_source: AttendanceSource | null
  note: string | null
  late_minutes: number
  hours: number | null
}

export interface AttendanceToday {
  has_employee: boolean
  date: string
  status: DayStatus
  is_workday: boolean
  work_start: string
  work_end: string
  record: AttendanceRecord | null
  can_check_in: boolean
  can_check_out: boolean
  web_allowed: boolean
}

export interface DayCell {
  date: string
  status: DayStatus
  hours: number | null
  late_minutes: number
  check_in_at: string | null
  check_out_at: string | null
  note: string | null
  edited: boolean
}

export interface AttendanceEmployee {
  id: number
  full_name: string
  position: string | null
  department: string | null
}

export interface TimesheetTotals {
  worked_days: number
  hours: number
  late: number
  absent: number
  vacation: number
  sick: number
  trip: number
  unpaid: number
}

export interface Timesheet {
  year: number
  month: number
  days: string[]
  day_kinds: CalendarKind[]
  workdays: number
  rows: { employee: AttendanceEmployee; cells: DayCell[]; totals: TimesheetTotals }[]
  can_edit: boolean
}

export interface BoardRow {
  employee: AttendanceEmployee
  status: DayStatus
  check_in_at: string | null
  check_out_at: string | null
  late_minutes: number
}

export interface CalendarDay {
  id: number
  date: string
  kind: DayKind
  name_uz: string | null
  name_ru: string | null
}

export interface CalendarYear {
  year: number
  work_week: string
  weekend: number[]
  days: CalendarDay[]
  months: { month: number; workdays: number; holidays: number }[]
}

export interface WorkRules {
  work_week: '5/2' | '6/1'
  work_start: string
  work_end: string
  late_grace_minutes: number
  attendance_networks: string[]
  attendance_telegram: boolean
  vacation_days_per_year: number
}

export interface DayCount {
  leave_days: number
  workdays: number
  holidays: { date: string; name_uz: string | null; name_ru: string | null }[]
}
