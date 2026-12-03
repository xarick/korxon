import { lazy, Suspense, type ReactNode } from 'react'
import { createBrowserRouter } from 'react-router'

import { RequireAuth, RequirePermission } from '@/components/auth/Guards'
import { AppLayout } from '@/components/layout/AppLayout'
import type { Permission } from '@/types/api'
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
const ExamLayout = lazy(() => import('@/pages/exam/ExamLayout'))
const ExamLoginPage = lazy(() => import('@/pages/exam/ExamLoginPage'))
const ExamHomePage = lazy(() => import('@/pages/exam/ExamHomePage'))
const ExamTakePage = lazy(() => import('@/pages/exam/ExamTakePage'))

const guard = (perm: Permission, element: ReactNode) => <RequirePermission perm={perm}>{element}</RequirePermission>
const lazyPage = (element: ReactNode) => <Suspense fallback={<PageLoader />}>{element}</Suspense>

export const router = createBrowserRouter([
  { path: '/login', element: <LoginPage /> },
  // Chop etish sahifasi — menyusiz
  {
    path: '/assets/labels',
    element: <RequireAuth>{guard('assets.manage', lazyPage(<AssetLabelsPage />))}</RequireAuth>,
  },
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
      { path: 'tasks', element: <TasksPage /> },
      { path: 'announcements', element: <AnnouncementsPage /> },
      { path: 'requests', element: <RequestsPage /> },
      { path: 'bookings', element: <BookingsPage /> },
      { path: 'attendance', element: <AttendancePage /> },
      { path: 'assets', element: guard('assets.manage', <AssetsPage />) },
      // QR kod shu sahifaga olib keladi — istalgan xodim ko'ra oladi
      { path: 'assets/:id', element: <AssetPage /> },
      { path: 'tests', element: <MyTestsPage /> },
      { path: 'tests/take/:id', element: <TakePage /> },
      { path: 'tests/manage', element: guard('assessments.manage', <ManageTestsPage />) },
      { path: 'tests/manage/:id', element: guard('assessments.manage', <AssessmentPage />) },
      { path: 'candidates', element: guard('candidates.manage', <CandidatesPage />) },
      { path: 'surveys', element: <SurveysPage /> },
      { path: 'surveys/:id', element: <SurveyPage /> },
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
