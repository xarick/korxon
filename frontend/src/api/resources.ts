import { useMutation, useQuery, useQueryClient, type QueryKey } from '@tanstack/react-query'

import { api } from '@/lib/api'
import type {
  Delegation,
  EmployeeVacation,
  LoginSession,
  MyInterview,
  Project,
  ReminderSettings,
  Vacancy,
  VacancyStatus,
  Asset,
  AssetCategory,
  AssetDetail,
  AssetLabel,
  AssetStatus,
  AssetSummary,
  AttachmentList,
  AttendanceToday,
  BoardRow,
  CalendarYear,
  DayCell,
  DayCount,
  DayKind,
  Timesheet,
  WorkRules,
  AttachmentOwner,
  AuditAction,
  AuditEntry,
  Booking,
  BookingResource,
  MyBooking,
  CalendarEntry,
  EmployeeRequest,
  RequestDetail,
  RequestStatus,
  RequestType,
  VacationBalance,
  AccessCredentials,
  AccessRole,
  Announcement,
  AnnouncementStats,
  Assessment,
  AssessmentDetail,
  AssessmentStatus,
  AssignmentRow,
  AttemptReview,
  AttemptRow,
  AttemptStatus,
  Branch,
  Candidate,
  CandidateDetail,
  CandidateStatus,
  Counters,
  MyAssessment,
  MyDashboard,
  PermissionGroup,
  Survey,
  SurveyDetail,
  SurveyResults,
  UserAccess,
  UserGroup,
  UserGroupDetail,
  DashboardStats,
  Department,
  DirectoryEntry,
  Employee,
  EmploymentStatus,
  ImportReport,
  Notification,
  Organization,
  Page,
  Position,
  Role,
  Task,
  TaskComment,
  TaskDetail,
  TaskPriority,
  TaskStatus,
  User,
} from '@/types/api'

import { useAction, useApiQuery, useRemove, useSave } from './hooks'

// ── Tashkilot tuzilmasi ──

const STRUCTURE = [['departments'], ['positions'], ['branches'], ['employees'], ['dashboard']]

export const useOrganization = () => useApiQuery<Organization>(['organization'], '/organization')
export const useSaveOrganization = () =>
  useSave<Partial<Organization>, Organization>('/organization', [['organization'], ['meta']], 'put')

export const useBranches = () => useApiQuery<Branch[]>(['branches'], '/branches')
export const useSaveBranch = () => useSave<Partial<Branch>, Branch>('/branches', STRUCTURE)
export const useDeleteBranch = () => useRemove('/branches', STRUCTURE)

export const useDepartments = (enabled = true) => useApiQuery<Department[]>(['departments'], '/departments', undefined, enabled)
export const useSaveDepartment = () => useSave<Partial<Department>, Department>('/departments', STRUCTURE)
export const useDeleteDepartment = () => useRemove('/departments', STRUCTURE)

export const usePositions = () => useApiQuery<Position[]>(['positions'], '/positions')
export const useSavePosition = () => useSave<Partial<Position>, Position>('/positions', STRUCTURE)
export const useDeletePosition = () => useRemove('/positions', STRUCTURE)

// ── Xodimlar ──

export interface EmployeeFilters {
  q?: string
  department_id?: number | ''
  branch_id?: number | ''
  status?: EmploymentStatus | ''
  include_dismissed?: boolean
  sort?: string
  order?: 'asc' | 'desc'
  page?: number
  page_size?: number
}

const EMPLOYEES = [['employees'], ['dashboard'], ['departments'], ['positions'], ['branches']]

export const useEmployees = (filters: EmployeeFilters, enabled = true) =>
  useApiQuery<Page<Employee>>(['employees', 'list'], '/employees', filters, enabled)
export const useEmployee = (id: number | undefined) =>
  useApiQuery<Employee>(['employees', 'detail', id], `/employees/${id}`, undefined, !!id)
export const useSaveEmployee = () => useSave<Record<string, unknown>, Employee>('/employees', EMPLOYEES)
export const useDeleteEmployee = () => useRemove('/employees', EMPLOYEES)

export function useImportEmployees() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async ({ file, dryRun }: { file: File; dryRun: boolean }) => {
      const form = new FormData()
      form.append('file', file)
      form.append('dry_run', String(dryRun))
      return (await api.post<ImportReport>('/employees/import', form)).data
    },
    onSuccess: (report) => {
      if (!report.dry_run) EMPLOYEES.forEach((queryKey) => void qc.invalidateQueries({ queryKey }))
    },
  })
}

/** Rasm yuklash (`null` — o'chirish): xodim surati yoki tashkilot logotipi. */
export const useSaveImage = (url: string, invalidate: QueryKey[]) =>
  useAction((file: File | null) => {
    if (!file) return api.delete(url)
    const form = new FormData()
    form.append('file', file)
    return api.put(url, form)
  }, invalidate)

// ── Eslatmalar va hisob xavfsizligi ──

export const useReminderSettings = () => useApiQuery<ReminderSettings>(['reminders'], '/reminders/settings')
export const useSaveReminderSettings = () =>
  useAction((data: ReminderSettings) => api.put('/reminders/settings', data), [['reminders']])

export const useLoginSessions = () => useApiQuery<LoginSession[]>(['auth', 'sessions'], '/auth/sessions')
export const useRevokeSession = () =>
  useAction((id: string) => api.delete(`/auth/sessions/${id}`), [['auth', 'sessions']])
export const useSetupTotp = () =>
  useAction((password: string) => api.post<{ secret: string; qr: string }>('/auth/2fa/setup', { password }).then((r) => r.data), [])
export const useEnableTotp = () =>
  useAction((code: string) => api.post<{ codes: string[] }>('/auth/2fa/enable', { code }).then((r) => r.data), [['me']])
export const useDisableTotp = () =>
  useAction((data: { password: string; code: string }) => api.post('/auth/2fa/disable', data), [['me']])

// ── Foydalanuvchilar ──

export interface UserFilters {
  q?: string
  role?: Role | ''
  page?: number
}

export const useUsers = (filters: UserFilters) => useApiQuery<Page<User>>(['users'], '/users', filters)
export const useSaveUser = () => useSave<Record<string, unknown>, User>('/users', [['users'], ['employees']])

export const useResetTotp = () => useAction((id: number) => api.post<User>(`/users/${id}/reset-2fa`), [['users']])

/** Faol foydalanuvchilarni qidirish (ijrochi tanlash uchun). */
export const useUserDirectory = (q: string, enabled = true) =>
  useApiQuery<DirectoryEntry[]>(['users', 'directory'], '/users/directory', { q, limit: 10 }, enabled)

// ── Vazifalar ──

export type TaskScope = 'all' | 'assigned' | 'created' | 'watching'

export interface TaskFilters {
  scope?: TaskScope
  q?: string
  priority?: TaskPriority | ''
  department_id?: number | ''
  project_id?: number | ''
}

const TASKS = [['tasks'], ['projects']]

export const useTasks = (filters: TaskFilters) => useApiQuery<Task[]>(['tasks', 'list'], '/tasks', filters)
export const useTask = (id: number | null) =>
  useApiQuery<TaskDetail>(['tasks', 'detail', id], `/tasks/${id}`, undefined, !!id)
export const useSaveTask = () => useSave<Record<string, unknown>, TaskDetail>('/tasks', TASKS)
export const useDeleteTask = () => useRemove('/tasks', TASKS)

/** Kartochkani ko'chirish: doska darhol yangilanadi, xato bo'lsa serverdagi holatga qaytadi. */
export function useMoveTask() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, status, sort_order }: { id: number; status: TaskStatus; sort_order: number }) =>
      (await api.post<Task>(`/tasks/${id}/move`, { status, sort_order })).data,
    onMutate: async ({ id, status, sort_order }) => {
      await qc.cancelQueries({ queryKey: ['tasks', 'list'] })
      qc.setQueriesData<Task[]>({ queryKey: ['tasks', 'list'] }, (list) =>
        list?.map((task) => (task.id === id ? { ...task, status, sort_order } : task)),
      )
    },
    onSettled: () => qc.invalidateQueries({ queryKey: TASKS[0] }),
  })
}

export function useAddComment(taskId: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (body: string) => (await api.post<TaskComment>(`/tasks/${taskId}/comments`, { body })).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: TASKS[0] }),
  })
}

export function useDeleteComment(taskId: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (commentId: number) => {
      await api.delete(`/tasks/${taskId}/comments/${commentId}`)
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: TASKS[0] }),
  })
}

export const useAddChecklistItem = (taskId: number) =>
  useAction((text: string) => api.post(`/tasks/${taskId}/checklist`, { text }), TASKS)
export const useSaveChecklistItem = (taskId: number) =>
  useAction(
    ({ id, ...data }: { id: number; is_done?: boolean; text?: string }) => api.patch(`/tasks/${taskId}/checklist/${id}`, data),
    TASKS,
  )
export const useDeleteChecklistItem = (taskId: number) => useRemove(`/tasks/${taskId}/checklist`, TASKS)
export const useUnwatchTask = () => useAction((id: number) => api.delete(`/tasks/${id}/watch`), [['tasks', 'list'], ['projects']])

export const useProjects = (archived = false) =>
  useApiQuery<{ items: Project[]; can_create: boolean }>(['projects'], '/projects', { archived })
export const useSaveProject = () => useSave<Record<string, unknown>>('/projects', TASKS)
export const useDeleteProject = () => useRemove('/projects', TASKS)

// ── Dashboard va bildirishnomalar ──

export const useDashboard = (enabled = true) =>
  useApiQuery<DashboardStats>(['dashboard', 'stats'], '/dashboard/stats', undefined, enabled)
export const useMyDashboard = () => useApiQuery<MyDashboard>(['dashboard', 'me'], '/dashboard/me')

/** Menyu yonidagi raqamlar: har daqiqada va oyna qayta ochilganda yangilanadi. */
export function useCounters() {
  return useQuery({
    queryKey: ['dashboard', 'counters'],
    queryFn: async () => (await api.get<Counters>('/dashboard/counters')).data,
    refetchInterval: 60_000,
    refetchOnWindowFocus: true,
  })
}

export const useNotifications = (open: boolean) =>
  useApiQuery<Page<Notification>>(['notifications', 'list'], '/notifications', { page_size: 10 }, open)

/** Oddiy POST/PUT/DELETE amali, keyin ko'rsatilgan so'rovlar yangilanadi. */
// ── RBAC ──

const ACCESS = [['access'], ['users'], ['me']]

export const usePermissionCatalog = () => useApiQuery<PermissionGroup[]>(['access', 'catalog'], '/access/permissions')
export const useRoles = (enabled = true) => useApiQuery<AccessRole[]>(['access', 'roles'], '/access/roles', undefined, enabled)
export const useSaveRole = () => useSave<Record<string, unknown>, AccessRole>('/access/roles', ACCESS)
export const useDeleteRole = () => useRemove('/access/roles', ACCESS)
export const useGroups = (enabled = true) => useApiQuery<UserGroup[]>(['access', 'groups'], '/access/groups', undefined, enabled)
export const useGroup = (id: number | null) =>
  useApiQuery<UserGroupDetail>(['access', 'group', id], `/access/groups/${id}`, undefined, !!id)
export const useSaveGroup = () => useSave<Record<string, unknown>, UserGroupDetail>('/access/groups', ACCESS)
export const useDeleteGroup = () => useRemove('/access/groups', ACCESS)
export const useUserAccess = (id: number | null) =>
  useApiQuery<UserAccess>(['access', 'user', id], `/access/users/${id}`, undefined, !!id)
export const useSaveUserAccess = (id: number) =>
  useAction((data: Record<string, unknown>) => api.put<UserAccess>(`/access/users/${id}`, data).then((r) => r.data), ACCESS)

// ── E'lonlar ──

const ANNOUNCEMENTS = [['announcements'], ['dashboard']]

export const useAnnouncements = (params: { q?: string; manage?: boolean; page?: number }) =>
  useApiQuery<Page<Announcement>>(['announcements', 'list'], '/announcements', { ...params, page_size: 20 })
export const useAnnouncement = (id: number | null) =>
  useApiQuery<Announcement>(['announcements', 'detail', id], `/announcements/${id}`, undefined, !!id)
export const useAnnouncementStats = (id: number | null) =>
  useApiQuery<AnnouncementStats>(['announcements', 'stats', id], `/announcements/${id}/stats`, undefined, !!id)
export const useSaveAnnouncement = () => useSave<Record<string, unknown>, Announcement>('/announcements', ANNOUNCEMENTS)
export const useDeleteAnnouncement = () => useRemove('/announcements', ANNOUNCEMENTS)
export const useMarkAnnouncementRead = () =>
  useAction((id: number) => api.post(`/announcements/${id}/read`), ANNOUNCEMENTS)
export const useMarkAllAnnouncementsRead = () =>
  useAction(() => api.post('/announcements/read-all'), ANNOUNCEMENTS)

// ── Testlar (boshqarish) ──

const ASSESSMENTS = [['assessments'], ['dashboard'], ['candidates']]

export const useAssessments = (params: { status?: AssessmentStatus | ''; q?: string }, enabled = true) =>
  useApiQuery<Assessment[]>(['assessments', 'list'], '/assessments', params, enabled)
export const useAssessment = (id: number | null) =>
  useApiQuery<AssessmentDetail>(['assessments', 'detail', id], `/assessments/${id}`, undefined, !!id)
export const useSaveAssessment = () => useSave<Record<string, unknown>, AssessmentDetail>('/assessments', ASSESSMENTS)
export const useDeleteAssessment = () => useRemove('/assessments', ASSESSMENTS)
export const useSaveQuestions = (id: number) =>
  useAction(
    (questions: unknown[]) => api.put<AssessmentDetail>(`/assessments/${id}/questions`, { questions }).then((r) => r.data),
    ASSESSMENTS,
  )
export const useDuplicateAssessment = () =>
  useAction((id: number) => api.post<AssessmentDetail>(`/assessments/${id}/duplicate`).then((r) => r.data), ASSESSMENTS)
export const useAssignments = (id: number | null) =>
  useApiQuery<AssignmentRow[]>(['assessments', 'assignments', id], `/assessments/${id}/assignments`, undefined, !!id)
export const useAssign = (id: number) =>
  useAction(
    (data: { user_ids?: number[]; department_ids?: number[]; candidate_ids?: number[]; due_date?: string | null }) =>
      api.post<{ created: number; skipped: number }>(`/assessments/${id}/assign`, data).then((r) => r.data),
    ASSESSMENTS,
  )
export const useUnassign = (id: number) =>
  useAction((assignmentId: number) => api.delete(`/assessments/${id}/assignments/${assignmentId}`), ASSESSMENTS)
export const useAttempts = (params: { assessment_id?: number; status?: AttemptStatus | '' }, enabled = true) =>
  useApiQuery<AttemptRow[]>(['assessments', 'attempts'], '/assessments/attempts', params, enabled)
export const useAttemptReview = (id: number | null) =>
  useApiQuery<AttemptReview>(['assessments', 'review', id], `/assessments/attempts/${id}`, undefined, !!id)
export const useGrade = (attemptId: number) =>
  useAction(
    (grades: { question_id: number; points: number }[]) =>
      api.post<AttemptReview>(`/assessments/attempts/${attemptId}/grade`, { grades }).then((r) => r.data),
    ASSESSMENTS,
  )

/** Xodimga tayinlangan testlar. */
export const useMyAssessments = () => useApiQuery<MyAssessment[]>(['testing', 'mine'], '/testing/assessments')

// ── Nomzodlar ──

const CANDIDATES = [['candidates'], ['vacancies'], ['interviews'], ['assessments'], ['dashboard']]

export const useCandidates = (params: { q?: string; status?: CandidateStatus | ''; vacancy_id?: number | ''; page?: number }) =>
  useApiQuery<Page<Candidate>>(['candidates', 'list'], '/candidates', params)
export const useCandidate = (id: number | null) =>
  useApiQuery<CandidateDetail>(['candidates', 'detail', id], `/candidates/${id}`, undefined, !!id)
export const useSaveCandidate = () => useSave<Record<string, unknown>, CandidateDetail>('/candidates', CANDIDATES)
export const useDeleteCandidate = () => useRemove('/candidates', CANDIDATES)
export const useIssueAccess = (id: number) =>
  useAction(
    (days: number) => api.post<AccessCredentials>(`/candidates/${id}/access`, { days }).then((r) => r.data),
    CANDIDATES,
  )
export const useRevokeAccess = (id: number) => useAction(() => api.delete(`/candidates/${id}/access`), CANDIDATES)

export const useHireCandidate = (id: number) =>
  useAction((data: Record<string, unknown>) => api.post<CandidateDetail>(`/candidates/${id}/hire`, data).then((r) => r.data), [
    ...CANDIDATES,
    ...EMPLOYEES,
  ])

export const useVacancies = (status?: VacancyStatus) => useApiQuery<Vacancy[]>(['vacancies'], '/vacancies', { status })
export const useSaveVacancy = () => useSave<Record<string, unknown>>('/vacancies', CANDIDATES)
export const useDeleteVacancy = () => useRemove('/vacancies', CANDIDATES)

export const useScheduleInterview = (candidateId: number) =>
  useAction((data: Record<string, unknown>) => api.post(`/candidates/${candidateId}/interviews`, data), CANDIDATES)
export const useUpdateInterview = () =>
  useAction(({ id, data }: { id: number; data: Record<string, unknown> }) => api.patch(`/interviews/${id}`, data), CANDIDATES)
export const useDeleteInterview = () => useRemove('/interviews', CANDIDATES)
export const useMyInterviews = () => useApiQuery<MyInterview[]>(['interviews', 'mine'], '/interviews/mine')
export const useInterviewFeedback = () =>
  useAction(({ id, data }: { id: number; data: Record<string, unknown> }) => api.post(`/interviews/${id}/feedback`, data), CANDIDATES)

// ── So'rovnomalar ──

const SURVEYS = [['surveys'], ['dashboard']]

export const useSurveys = (manage: boolean) => useApiQuery<Survey[]>(['surveys', 'list'], '/surveys', { manage })
export const useSurvey = (id: number | null) =>
  useApiQuery<SurveyDetail>(['surveys', 'detail', id], `/surveys/${id}`, undefined, !!id)
export const useSurveyResults = (id: number | null, enabled = true) =>
  useApiQuery<SurveyResults>(['surveys', 'results', id], `/surveys/${id}/results`, undefined, !!id && enabled)
export const useSaveSurvey = () => useSave<Record<string, unknown>, SurveyDetail>('/surveys', SURVEYS)
export const useDeleteSurvey = () => useRemove('/surveys', SURVEYS)
export const useSurveyStatus = (id: number) =>
  useAction(
    (status: 'draft' | 'active' | 'closed') => api.post<SurveyDetail>(`/surveys/${id}/status`, { status }).then((r) => r.data),
    SURVEYS,
  )
export const useRespondSurvey = (id: number) =>
  useAction((answers: unknown[]) => api.post(`/surveys/${id}/responses`, { answers }), SURVEYS)

// ── Arizalar ──

const REQUESTS = [['requests'], ['dashboard']]

export interface RequestFilters {
  scope: 'mine' | 'approvals' | 'all'
  status?: RequestStatus | ''
  type?: RequestType | ''
  q?: string
  page?: number
}

export const useRequests = (params: RequestFilters) =>
  useApiQuery<Page<EmployeeRequest>>(['requests', 'list'], '/requests', { ...params, page_size: 20 })
export const useRequest = (id: number | null) =>
  useApiQuery<RequestDetail>(['requests', 'detail', id], `/requests/${id}`, undefined, !!id)
export const useVacationBalance = (year?: number) =>
  useApiQuery<VacationBalance>(['requests', 'balance'], '/requests/balance', { year })
export const useLeaveCalendar = (params: { start: string; end: string; department_id?: number | '' }) =>
  useApiQuery<CalendarEntry[]>(['requests', 'calendar'], '/requests/calendar', params)
export const useCreateRequest = () =>
  useAction((data: Record<string, unknown>) => api.post<RequestDetail>('/requests', data).then((r) => r.data), REQUESTS)
export const useDecideRequest = (id: number) =>
  useAction(
    (data: { approve: boolean; comment?: string | null }) =>
      api.post<RequestDetail>(`/requests/${id}/decision`, data).then((r) => r.data),
    REQUESTS,
  )
export const useCancelRequest = (id: number) =>
  useAction(
    (reason: string | null) => api.post<RequestDetail>(`/requests/${id}/cancel`, { reason }).then((r) => r.data),
    REQUESTS,
  )

export const useDelegations = () => useApiQuery<Delegation[]>(['requests', 'delegations'], '/requests/delegations')
export const useCreateDelegation = () =>
  useAction((data: { deputy_id: number; start_date: string; end_date: string }) => api.post('/requests/delegations', data), REQUESTS)
export const useDeleteDelegation = () => useRemove('/requests/delegations', REQUESTS)

export const useEmployeeVacation = (employeeId: number, year: number) =>
  useApiQuery<EmployeeVacation>(['requests', 'balance', employeeId], `/requests/balance/${employeeId}`, { year })
export const useSaveEmployeeVacation = (employeeId: number) =>
  useAction((data: Record<string, unknown>) => api.put(`/requests/balance/${employeeId}`, data), REQUESTS)

// ── Aktivlar ──

const ASSETS = [['assets']]

export interface AssetFilters {
  q?: string
  category?: AssetCategory | ''
  status?: AssetStatus | ''
  holder_id?: number
  page?: number
}

export const useAssets = (params: AssetFilters, enabled = true) =>
  useApiQuery<Page<Asset>>(['assets', 'list'], '/assets', { page_size: 50, ...params }, enabled)
export const useAsset = (id: number | null) =>
  useApiQuery<AssetDetail>(['assets', 'detail', id], `/assets/${id}`, undefined, !!id)
export const useMyAssets = () => useApiQuery<Asset[]>(['assets', 'my'], '/assets/my')
export const useAssetSummary = () => useApiQuery<AssetSummary>(['assets', 'summary'], '/assets/summary')
export const useSaveAsset = () => useSave<Record<string, unknown>, AssetDetail>('/assets', ASSETS)
export const useDeleteAsset = () => useRemove('/assets', ASSETS)
export const useAssignAsset = (id: number) =>
  useAction(
    (data: { employee_id: number; note?: string | null }) => api.post<AssetDetail>(`/assets/${id}/assign`, data).then((r) => r.data),
    ASSETS,
  )
export const useAssetStatus = (id: number) =>
  useAction(
    (data: { status: AssetStatus; note?: string | null }) => api.post<AssetDetail>(`/assets/${id}/status`, data).then((r) => r.data),
    ASSETS,
  )
export const useAssetLabels = (ids: number[]) =>
  useQuery({
    queryKey: ['assets', 'labels', ids],
    queryFn: async () => (await api.post<AssetLabel[]>('/assets/labels', { ids })).data,
    enabled: ids.length > 0,
  })

// ── Bron qilish ──

const BOOKINGS = [['bookings']]

export const useBookingResources = (all = false) =>
  useApiQuery<BookingResource[]>(['bookings', 'resources'], '/bookings/resources', { all })
export const useBookings = (start: string, end: string) =>
  useApiQuery<Booking[]>(['bookings', 'list'], '/bookings', { start, end })
export const useMyBookings = () => useApiQuery<MyBooking[]>(['bookings', 'my'], '/bookings/my')
export const useSaveBookingResource = () =>
  useSave<Record<string, unknown>, BookingResource>('/bookings/resources', BOOKINGS, 'put')
export const useDeleteBookingResource = () => useRemove('/bookings/resources', BOOKINGS)
export const useCreateBooking = () =>
  useAction((data: Record<string, unknown>) => api.post<Booking>('/bookings', data).then((r) => r.data), BOOKINGS)
export const useCancelBooking = () => useRemove('/bookings', BOOKINGS)

// ── Audit jurnali ──

export interface AuditFilters {
  q?: string
  action?: AuditAction | ''
  entity_type?: string
  entity_id?: number
  date_from?: string
  date_to?: string
  page?: number
}

export const useAuditLog = (params: AuditFilters) =>
  useApiQuery<Page<AuditEntry>>(['audit'], '/audit', { page_size: 50, ...params })

// ── Biriktirilgan fayllar ──

export const useAttachments = (owner: AttachmentOwner, ownerId: number) =>
  useApiQuery<AttachmentList>(['attachments', owner, ownerId], '/attachments', { owner_type: owner, owner_id: ownerId })
export const useUploadAttachment = (owner: AttachmentOwner, ownerId: number) =>
  useAction((file: File) => {
    const form = new FormData()
    form.append('owner_type', owner)
    form.append('owner_id', String(ownerId))
    form.append('file', file)
    return api.post('/attachments', form).then((r) => r.data)
  }, [['attachments', owner, ownerId]])
export const useDeleteAttachment = (owner: AttachmentOwner, ownerId: number) =>
  useRemove('/attachments', [['attachments', owner, ownerId]])

// ── Davomat va ish kalendari ──

const ATTENDANCE = [['attendance']]

export const useAttendanceToday = () => useApiQuery<AttendanceToday>(['attendance', 'today'], '/attendance/today')
export const useCheckIn = () =>
  useAction(() => api.post<AttendanceToday>('/attendance/check-in').then((r) => r.data), ATTENDANCE)
export const useCheckOut = () =>
  useAction(() => api.post<AttendanceToday>('/attendance/check-out').then((r) => r.data), ATTENDANCE)
export const useMyAttendance = (year: number, month: number) =>
  useApiQuery<DayCell[]>(['attendance', 'my'], '/attendance/my', { year, month })
export const useAttendanceBoard = (enabled = true) =>
  useApiQuery<BoardRow[]>(['attendance', 'board'], '/attendance/board', undefined, enabled)
export const useTimesheet = (year: number, month: number, departmentId?: number | null) =>
  useApiQuery<Timesheet>(['attendance', 'timesheet'], '/attendance/timesheet', { year, month, department_id: departmentId })
export const useEditAttendance = () =>
  useAction(
    (data: { employee_id: number; date: string; check_in: string | null; check_out: string | null; note: string | null }) =>
      api.put('/attendance/records', data),
    ATTENDANCE,
  )
export const useWorkRules = () => useApiQuery<WorkRules>(['attendance', 'rules'], '/attendance/rules')
export const useSaveWorkRules = () =>
  useAction((data: WorkRules) => api.put<WorkRules>('/attendance/rules', data).then((r) => r.data), [
    ...ATTENDANCE,
    ['organization'],
  ])
export const useWorkCalendar = (year: number) =>
  useApiQuery<CalendarYear>(['attendance', 'calendar'], '/attendance/calendar', { year })
export const useSaveCalendarDay = () =>
  useAction(
    (data: { date: string; kind: DayKind; name_uz: string | null; name_ru: string | null }) =>
      api.put('/attendance/calendar/days', data),
    ATTENDANCE,
  )
export const useDeleteCalendarDay = () =>
  useAction((day: string) => api.delete(`/attendance/calendar/days/${day}`), ATTENDANCE)
export const useFillHolidays = () =>
  useAction((year: number) => api.post<{ added: number }>(`/attendance/calendar/${year}/fill`).then((r) => r.data), ATTENDANCE)
export const useDayCount = (start: string, end: string, enabled: boolean) =>
  useApiQuery<DayCount>(['attendance', 'count'], '/attendance/calendar/count', { start, end }, enabled)
