import { lazy, Suspense, type ReactNode } from 'react'
import { createBrowserRouter } from 'react-router'

import { RequireAuth, RequireModule, RequirePermission } from '@/components/auth/Guards'
import { AppLayout } from '@/components/layout/AppLayout'
import type { Permission } from '@/types/api'
import type { ModuleCode } from '@/types/modules'
import { PageLoader } from '@/components/ui'
import LoginPage from '@/pages/LoginPage'

const DashboardPage = lazy(() => import('@/pages/DashboardPage'))
const EmployeesPage = lazy(() => import('@/pages/employees/EmployeesPage'))
const EmployeeDetailPage = lazy(() => import('@/pages/employees/EmployeeDetailPage'))
const EmployeeFormPage = lazy(() => import('@/pages/employees/EmployeeFormPage'))
const TasksPage = lazy(() => import('@/pages/tasks/TasksPage'))
const StructurePage = lazy(() => import('@/pages/structure/StructurePage'))
const OrganizationPage = lazy(() => import('@/pages/OrganizationPage'))
const UsersPage = lazy(() => import('@/pages/UsersPage'))
const ProfilePage = lazy(() => import('@/pages/ProfilePage'))
const ForgotPasswordPage = lazy(() => import('@/pages/ForgotPasswordPage'))
const ResetPasswordPage = lazy(() => import('@/pages/ResetPasswordPage'))
const InterviewsPage = lazy(() => import('@/pages/candidates/InterviewsPage'))
const NotFoundPage = lazy(() => import('@/pages/NotFoundPage'))
const AccessPage = lazy(() => import('@/pages/access/AccessPage'))
const AnnouncementsPage = lazy(() => import('@/pages/announcements/AnnouncementsPage'))
const MyTestsPage = lazy(() => import('@/pages/tests/MyTestsPage'))
const TakePage = lazy(() => import('@/pages/tests/TakePage'))
const ManageTestsPage = lazy(() => import('@/pages/tests/ManageTestsPage'))
const AssessmentPage = lazy(() => import('@/pages/tests/AssessmentPage'))
const CandidatesPage = lazy(() => import('@/pages/candidates/CandidatesPage'))
const SurveysPage = lazy(() => import('@/pages/surveys/SurveysPage'))
const SurveyPage = lazy(() => import('@/pages/surveys/SurveyPage'))
const RequestsPage = lazy(() => import('@/pages/requests/RequestsPage'))
const BookingsPage = lazy(() => import('@/pages/bookings/BookingsPage'))
const AttendancePage = lazy(() => import('@/pages/attendance/AttendancePage'))
const AuditPage = lazy(() => import('@/pages/AuditPage'))
const AssetsPage = lazy(() => import('@/pages/assets/AssetsPage'))
const AssetPage = lazy(() => import('@/pages/assets/AssetPage'))
const AssetLabelsPage = lazy(() => import('@/pages/assets/AssetLabelsPage'))
const DocumentsPage = lazy(() => import('@/pages/documents/DocumentsPage'))
const OnboardingPage = lazy(() => import('@/pages/onboarding/OnboardingPage'))
const KnowledgePage = lazy(() => import('@/pages/knowledge/KnowledgePage'))
const ArticlePage = lazy(() => import('@/pages/knowledge/ArticlePage'))
const ArticleEditorPage = lazy(() => import('@/pages/knowledge/ArticleEditorPage'))
const HelpdeskPage = lazy(() => import('@/pages/helpdesk/HelpdeskPage'))
const TicketPage = lazy(() => import('@/pages/helpdesk/TicketPage'))
const CoursesPage = lazy(() => import('@/pages/courses/CoursesPage'))
const CoursePage = lazy(() => import('@/pages/courses/CoursePage'))
const ManageCoursePage = lazy(() => import('@/pages/courses/ManageCoursePage'))
const VerifyPage = lazy(() => import('@/pages/courses/VerifyPage'))
const WarehousePage = lazy(() => import('@/pages/warehouse/WarehousePage'))
const ProductLabelsPage = lazy(() => import('@/pages/warehouse/ProductLabelsPage'))
const ExamLayout = lazy(() => import('@/pages/exam/ExamLayout'))
const ExamLoginPage = lazy(() => import('@/pages/exam/ExamLoginPage'))
const ExamHomePage = lazy(() => import('@/pages/exam/ExamHomePage'))
const ExamTakePage = lazy(() => import('@/pages/exam/ExamTakePage'))

const guard = (perm: Permission, element: ReactNode) => <RequirePermission perm={perm}>{element}</RequirePermission>
const mod = (module: ModuleCode, element: ReactNode) => <RequireModule module={module}>{element}</RequireModule>
const lazyPage = (element: ReactNode) => <Suspense fallback={<PageLoader />}>{element}</Suspense>

export const router = createBrowserRouter([
  { path: '/login', element: <LoginPage /> },
  { path: '/forgot-password', element: lazyPage(<ForgotPasswordPage />) },
  { path: '/reset-password', element: lazyPage(<ResetPasswordPage />) },
  // Chop etish sahifasi — menyusiz
  {
    path: '/assets/labels',
    element: <RequireAuth>{guard('assets.manage', lazyPage(<AssetLabelsPage />))}</RequireAuth>,
  },
  {
    path: '/warehouse/labels',
    element: <RequireAuth>{guard('warehouse.manage', lazyPage(<ProductLabelsPage />))}</RequireAuth>,
  },
  // Sertifikatdagi QR shu yerga olib keladi — kirish talab qilinmaydi
  { path: '/verify/:code', element: lazyPage(<VerifyPage />) },
  // Nomzodlar uchun alohida interfeys (xodim sessiyasisiz)
  { path: '/exam/login', element: lazyPage(<ExamLoginPage />) },
  {
    path: '/exam',
    element: lazyPage(<ExamLayout />),
    children: [
      { index: true, element: lazyPage(<ExamHomePage />) },
      { path: 'attempt/:id', element: lazyPage(<ExamTakePage />) },
    ],
  },
  {
    element: (
      <RequireAuth>
        <AppLayout />
      </RequireAuth>
    ),
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'employees', element: <EmployeesPage /> },
      {
        path: 'employees/new',
        element: (
          <RequirePermission perm="employees.write">
            <EmployeeFormPage />
          </RequirePermission>
        ),
      },
      { path: 'employees/:id', element: <EmployeeDetailPage /> },
      {
        path: 'employees/:id/edit',
        element: (
          <RequirePermission perm="employees.write">
            <EmployeeFormPage />
          </RequirePermission>
        ),
      },
      { path: 'tasks', element: mod('tasks', <TasksPage />) },
      { path: 'announcements', element: mod('announcements', <AnnouncementsPage />) },
      { path: 'requests', element: mod('requests', <RequestsPage />) },
      { path: 'bookings', element: mod('bookings', <BookingsPage />) },
      { path: 'attendance', element: mod('attendance', <AttendancePage />) },
      { path: 'assets', element: mod('assets', guard('assets.manage', <AssetsPage />)) },
      // QR kod shu sahifaga olib keladi — istalgan xodim ko'ra oladi
      { path: 'assets/:id', element: mod('assets', <AssetPage />) },
      { path: 'tests', element: mod('assessments', <MyTestsPage />) },
      { path: 'tests/take/:id', element: mod('assessments', <TakePage />) },
      { path: 'tests/manage', element: mod('assessments', guard('assessments.manage', <ManageTestsPage />)) },
      { path: 'tests/manage/:id', element: mod('assessments', guard('assessments.manage', <AssessmentPage />)) },
      { path: 'candidates', element: mod('candidates', guard('candidates.manage', <CandidatesPage />)) },
      // Suhbat o'tkazuvchi istalgan xodim bo'lishi mumkin
      { path: 'interviews', element: mod('candidates', <InterviewsPage />) },
      { path: 'surveys', element: mod('surveys', <SurveysPage />) },
      { path: 'surveys/:id', element: mod('surveys', <SurveyPage />) },
      { path: 'documents', element: mod('documents', <DocumentsPage />) },
      { path: 'onboarding', element: mod('onboarding', <OnboardingPage />) },
      { path: 'knowledge', element: mod('knowledge', <KnowledgePage />) },
      { path: 'knowledge/new', element: mod('knowledge', guard('knowledge.manage', <ArticleEditorPage />)) },
      { path: 'knowledge/:id', element: mod('knowledge', <ArticlePage />) },
      { path: 'knowledge/:id/edit', element: mod('knowledge', guard('knowledge.manage', <ArticleEditorPage />)) },
      { path: 'helpdesk', element: mod('helpdesk', <HelpdeskPage />) },
      { path: 'helpdesk/:id', element: mod('helpdesk', <TicketPage />) },
      { path: 'courses', element: mod('courses', <CoursesPage />) },
      { path: 'courses/:id', element: mod('courses', <CoursePage />) },
      { path: 'courses/:id/manage', element: mod('courses', guard('courses.manage', <ManageCoursePage />)) },
      { path: 'warehouse', element: mod('warehouse', guard('warehouse.manage', <WarehousePage />)) },
      { path: 'access', element: guard('access.manage', <AccessPage />) },
      { path: 'audit', element: guard('audit.read', <AuditPage />) },
      { path: 'structure', element: <StructurePage /> },
      { path: 'organization', element: <OrganizationPage /> },
      {
        path: 'users',
        element: (
          <RequirePermission perm="users.manage">
            <UsersPage />
          </RequirePermission>
        ),
      },
      { path: 'profile', element: <ProfilePage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
