/** Hujjatlar, onboarding, bilimlar bazasi, helpdesk, kurslar va ombor so'rovlari. */
import { useQuery } from '@tanstack/react-query'

import { api } from '@/lib/api'
import type { AudienceIn, Page, UserMini } from '@/types/api'
import type {
  ArticleDetail,
  ArticleIn,
  ArticleRow,
  ArticleVersion,
  CertificateCheck,
  Course,
  CourseDetail,
  CourseIn,
  CourseStatus,
  DocumentCreate,
  DocumentDetail,
  DocumentRow,
  DocumentTemplate,
  DocumentTemplateIn,
  DocumentVariable,
  EnrollmentRow,
  HelpdeskCategory,
  HelpdeskCategoryIn,
  HelpdeskStats,
  KnowledgeCategory,
  ModuleCode,
  Movement,
  MovementIn,
  MyStep,
  OnboardingTemplate,
  OnboardingTemplateIn,
  ProcessDetail,
  ProcessRow,
  Product,
  ProductDetail,
  ProductIn,
  ProductLabel,
  TicketCreate,
  TicketDetail,
  TicketPriority,
  TicketRow,
  TicketStatus,
  Warehouse,
  WarehouseIn,
  WarehouseSummary,
} from '@/types/modules'

import { useAction, useApiQuery, useRemove, useSave } from './hooks'

const post = async <T>(url: string, data?: unknown) => (await api.post<T>(url, data)).data
const put = async <T>(url: string, data?: unknown) => (await api.put<T>(url, data)).data
const patch = async <T>(url: string, data?: unknown) => (await api.patch<T>(url, data)).data

const DASHBOARD = ['dashboard']

export const useSaveModules = () =>
  useAction((enabled: ModuleCode[]) => put('/organization/modules', { enabled }), [['meta'], DASHBOARD])

// ── Hujjatlar ──
// Fayllar ham: hujjat chiqarilgach yoki murojaat yopilgach ularni o'zgartirib bo'lmaydi
const DOCUMENTS = [['documents'], DASHBOARD, ['attachments', 'document']]

export const useDocumentTemplates = (enabled = true) =>
  useApiQuery<DocumentTemplate[]>(['documents', 'templates'], '/documents/templates', undefined, enabled)
export const useDocumentVariables = () => useApiQuery<DocumentVariable[]>(['documents', 'variables'], '/documents/variables')
export const useSaveDocumentTemplate = () =>
  useSave<DocumentTemplateIn, DocumentTemplate>('/documents/templates', DOCUMENTS, 'put')
export const useDeleteDocumentTemplate = () => useRemove('/documents/templates', DOCUMENTS)
export const useAddDefaultDocumentTemplates = () =>
  useAction<void>(() => post('/documents/templates/defaults'), DOCUMENTS)
export const useTemplateFile = () =>
  useAction(({ id, file }: { id: number; file: File | null }) => {
    const url = `/documents/templates/${id}/file`
    if (!file) return api.delete<DocumentTemplate>(url).then((r) => r.data)
    const form = new FormData()
    form.append('file', file)
    return put<DocumentTemplate>(url, form)
  }, DOCUMENTS)
export const useDocuments = (params: object) => useApiQuery<Page<DocumentRow>>(['documents', 'list'], '/documents', params)
export const useDocument = (id: number) => useApiQuery<DocumentDetail>(['documents', id], `/documents/${id}`)
export const useCreateDocuments = () =>
  useAction((data: DocumentCreate) => post<number[]>('/documents', data), DOCUMENTS)
export const useUpdateDocument = () =>
  useAction(
    ({ id, data }: { id: number; data: { title?: string; doc_date?: string; body?: string; requires_ack?: boolean; audience?: AudienceIn } }) =>
      patch(`/documents/${id}`, data),
    DOCUMENTS,
  )
export const useDeleteDocument = () => useRemove('/documents', [['documents', 'list'], DASHBOARD])
/** Chiqarish, bekor qilish yoki «tanishdim». */
export const useDocumentAction = () =>
  useAction(
    ({ id, action, data }: { id: number; action: 'issue' | 'cancel' | 'acknowledge'; data?: object }) =>
      post<DocumentDetail>(`/documents/${id}/${action}`, data ?? {}),
    DOCUMENTS,
  )

// ── Onboarding ──
const ONBOARDING = [['onboarding'], DASHBOARD]

export const useOnboardingTemplates = (enabled = true) =>
  useApiQuery<OnboardingTemplate[]>(['onboarding', 'templates'], '/onboarding/templates', undefined, enabled)
export const useSaveOnboardingTemplate = () =>
  useSave<OnboardingTemplateIn>('/onboarding/templates', ONBOARDING, 'put')
export const useDeleteOnboardingTemplate = () => useRemove('/onboarding/templates', ONBOARDING)
export const useAddDefaultOnboardingTemplates = () =>
  useAction<void>(() => post('/onboarding/templates/defaults'), ONBOARDING)
export const useMySteps = () => useApiQuery<MyStep[]>(['onboarding', 'my'], '/onboarding/my-steps')
export const useProcesses = (params: object) =>
  useApiQuery<ProcessRow[]>(['onboarding', 'processes'], '/onboarding/processes', params)
export const useProcess = (id: number) => useApiQuery<ProcessDetail>(['onboarding', id], `/onboarding/processes/${id}`)
export const useStartProcess = () =>
  useAction(
    (data: { template_id: number; employee_id: number; start_date: string }) =>
      post<ProcessDetail>('/onboarding/processes', data),
    ONBOARDING,
  )
export const useCancelProcess = () =>
  useAction((id: number) => post(`/onboarding/processes/${id}/cancel`), ONBOARDING)
export const useCompleteStep = () =>
  useAction(
    ({ id, note }: { id: number; note?: string }) =>
      post<ProcessDetail>(`/onboarding/steps/${id}/complete`, { note: note || null }),
    [...ONBOARDING, ['assets'], ['users'], ['employees']],
  )
export const useReopenStep = () => useAction((id: number) => post(`/onboarding/steps/${id}/reopen`), ONBOARDING)
export const useUpdateStep = () =>
  useAction(
    ({ id, data }: { id: number; data: { assignee_id?: number | null; due_date?: string } }) =>
      patch(`/onboarding/steps/${id}`, data),
    ONBOARDING,
  )

// ── Bilimlar bazasi ──
const KNOWLEDGE = [['knowledge']]

export const useKnowledgeCategories = () =>
  useApiQuery<KnowledgeCategory[]>(['knowledge', 'categories'], '/knowledge/categories')
export const useSaveKnowledgeCategory = () =>
  useSave<{ name_uz: string; name_ru: string | null; sort_order: number }>('/knowledge/categories', KNOWLEDGE, 'put')
export const useDeleteKnowledgeCategory = () => useRemove('/knowledge/categories', KNOWLEDGE)
export const useArticles = (params: object) =>
  useApiQuery<Page<ArticleRow>>(['knowledge', 'articles'], '/knowledge/articles', params)
export const useArticle = (id: number, enabled = true) =>
  useApiQuery<ArticleDetail>(['knowledge', 'article', id], `/knowledge/articles/${id}`, undefined, enabled)
export const useSaveArticle = () => useSave<ArticleIn, ArticleDetail>('/knowledge/articles', KNOWLEDGE, 'put')
export const useDeleteArticle = () =>
  useRemove('/knowledge/articles', [['knowledge', 'articles'], ['knowledge', 'categories']])
export const useArticleVersions = (id: number) =>
  useApiQuery<ArticleVersion[]>(['knowledge', 'versions', id], `/knowledge/articles/${id}/versions`)
export const useArticleVersion = (id: number, version: number | null) =>
  useApiQuery<ArticleVersion & { body: string }>(
    ['knowledge', 'version', id, version],
    `/knowledge/articles/${id}/versions/${version}`,
    undefined,
    version !== null,
  )
export const useRestoreVersion = (id: number) =>
  useAction((version: number) => post(`/knowledge/articles/${id}/versions/${version}/restore`), KNOWLEDGE)

// ── Helpdesk ──
const HELPDESK = [['helpdesk'], DASHBOARD, ['attachments', 'ticket']]

export const useHelpdeskAccess = () =>
  useApiQuery<{ is_agent: boolean; can_manage: boolean }>(['helpdesk', 'access'], '/helpdesk/access')
export const useHelpdeskCategories = (all = false) =>
  useApiQuery<HelpdeskCategory[]>(['helpdesk', 'categories'], '/helpdesk/categories', { all })
export const useSaveHelpdeskCategory = () => useSave<HelpdeskCategoryIn>('/helpdesk/categories', HELPDESK, 'put')
export const useDeleteHelpdeskCategory = () => useRemove('/helpdesk/categories', HELPDESK)
export const useHelpdeskAgents = (categoryId: number, enabled: boolean) =>
  useApiQuery<UserMini[]>(['helpdesk', 'agents', categoryId], `/helpdesk/categories/${categoryId}/agents`, undefined, enabled)
export const useHelpdeskStats = (enabled: boolean) =>
  useApiQuery<HelpdeskStats>(['helpdesk', 'stats'], '/helpdesk/stats', undefined, enabled)
export const useTickets = (params: object) => useApiQuery<Page<TicketRow>>(['helpdesk', 'tickets'], '/helpdesk/tickets', params)
export const useTicket = (id: number) => useApiQuery<TicketDetail>(['helpdesk', 'ticket', id], `/helpdesk/tickets/${id}`)
export const useCreateTicket = () =>
  useAction((data: TicketCreate) => post<TicketDetail>('/helpdesk/tickets', data), HELPDESK)
export const useUpdateTicket = (id: number) =>
  useAction(
    (data: { assignee_id?: number | null; category_id?: number; priority?: TicketPriority }) =>
      patch(`/helpdesk/tickets/${id}`, data),
    HELPDESK,
  )
export const useTicketStatus = (id: number) =>
  useAction((data: { status: TicketStatus; comment?: string | null }) => post(`/helpdesk/tickets/${id}/status`, data), HELPDESK)
export const useTicketComment = (id: number) =>
  useAction((data: { body: string; internal: boolean }) => post(`/helpdesk/tickets/${id}/comments`, data), HELPDESK)
export const useRateTicket = (id: number) =>
  useAction((data: { rating: number; comment: string | null }) => post(`/helpdesk/tickets/${id}/rate`, data), HELPDESK)

// ── Kurslar ──
const COURSES = [['courses'], ['onboarding'], DASHBOARD]

export const useCourses = (manage: boolean, enabled = true) =>
  useApiQuery<Course[]>(['courses', 'list'], '/courses', { manage }, enabled)
export const useCourse = (id: number) => useApiQuery<CourseDetail>(['courses', id], `/courses/${id}`)
export const useSaveCourse = () => useSave<CourseIn, CourseDetail>('/courses', COURSES, 'put')
export const useDeleteCourse = () => useRemove('/courses', [['courses', 'list'], DASHBOARD])
export const useCourseStatus = (id: number) =>
  useAction((status: CourseStatus) => post(`/courses/${id}/status/${status}`), COURSES)
export const useEnrollSelf = (id: number) => useAction<void>(() => post(`/courses/${id}/enroll`), COURSES)
export const useCompleteLesson = (id: number) =>
  useAction((lessonId: number) => post<CourseDetail>(`/courses/${id}/lessons/${lessonId}/complete`), COURSES)
export const useEnrollments = (id: number) =>
  useApiQuery<EnrollmentRow[]>(['courses', id, 'enrollments'], `/courses/${id}/enrollments`)
export const useEnroll = (id: number) =>
  useAction(
    (data: { user_ids: number[]; department_ids: number[]; due_date: string | null }) =>
      post<{ created: number; skipped: number }>(`/courses/${id}/enrollments`, data),
    COURSES,
  )
export const useUnenroll = (id: number) => useRemove(`/courses/${id}/enrollments`, COURSES)
export const useCertificate = (code: string) =>
  useApiQuery<CertificateCheck>(['certificate', code], `/courses/certificates/${encodeURIComponent(code)}`)

// ── Ombor ──
const WAREHOUSE = [['warehouse']]

export const useWarehouseSummary = () => useApiQuery<WarehouseSummary>(['warehouse', 'summary'], '/warehouse/summary')
export const useWarehouses = () => useApiQuery<Warehouse[]>(['warehouse', 'warehouses'], '/warehouse/warehouses')
export const useSaveWarehouse = () => useSave<WarehouseIn>('/warehouse/warehouses', WAREHOUSE, 'put')
export const useDeleteWarehouse = () => useRemove('/warehouse/warehouses', WAREHOUSE)
export const useProducts = (params: object) =>
  useApiQuery<Page<Product>>(['warehouse', 'products'], '/warehouse/products', params)
export const useProduct = (id: number | null) =>
  useApiQuery<ProductDetail>(['warehouse', 'product', id], `/warehouse/products/${id}`, undefined, id !== null)
export const useSaveProduct = () => useSave<ProductIn, ProductDetail>('/warehouse/products', WAREHOUSE, 'put')
export const useDeleteProduct = () => useRemove('/warehouse/products', [['warehouse', 'products'], ['warehouse', 'summary']])
export const useMovements = (params: object) =>
  useApiQuery<Page<Movement>>(['warehouse', 'movements'], '/warehouse/movements', params)
export const useMove = () => useAction((data: MovementIn) => post<ProductDetail>('/warehouse/movements', data), WAREHOUSE)
export const useProductLabels = (ids: number[]) =>
  useQuery({
    queryKey: ['warehouse', 'labels', ids],
    queryFn: () => post<ProductLabel[]>('/warehouse/labels', { ids }),
    enabled: ids.length > 0,
  })
