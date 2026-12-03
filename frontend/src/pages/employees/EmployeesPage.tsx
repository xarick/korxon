import { Download, FileSpreadsheet, Plus, Search, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { toast } from 'sonner'

import { useEmployees, type EmployeeFilters } from '@/api/resources'
import { Avatar, Badge, Button, Card, Checkbox, EmptyState, ErrorState, Input, PageHeader, Pagination, Spinner } from '@/components/ui'
import { BranchSelect, DepartmentSelect, EnumSelect } from '@/features/employees/selects'
import { downloadFile, errorMessage } from '@/lib/api'
import { STATUS_TONE } from '@/lib/constants'
import { deptName, formatDate, positionTitle } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { EmploymentStatus } from '@/types/api'

import { ImportModal } from './ImportModal'

const PAGE_SIZE = 20

export default function EmployeesPage() {
  const { t } = useTranslation()
  const can = useCan()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState(params.get('q') ?? '')
  const [importOpen, setImportOpen] = useState(false)
  const [exporting, setExporting] = useState(false)

  const filters: EmployeeFilters = {
    q: params.get('q') ?? '',
    department_id: Number(params.get('department_id')) || '',
    branch_id: Number(params.get('branch_id')) || '',
    status: (params.get('status') as EmploymentStatus) || '',
    include_dismissed: params.get('include_dismissed') === '1' || undefined,
    page: Number(params.get('page')) || 1,
    page_size: PAGE_SIZE,
  }

  const update = (patch: Record<string, string | number | null>) => {
    const next = new URLSearchParams(params)
    Object.entries(patch).forEach(([key, value]) => {
      if (value === null || value === '' || value === 0) next.delete(key)
      else next.set(key, String(value))
    })
    if (!('page' in patch)) next.delete('page')
    setParams(next, { replace: true })
  }

  // Qidiruvni 300 ms kechiktirib URL'ga yozamiz
  useEffect(() => {
    const timer = setTimeout(() => {
      if (search !== (params.get('q') ?? '')) update({ q: search })
    }, 300)
    return () => clearTimeout(timer)
  })

  const { data, isLoading, isFetching, error, refetch } = useEmployees(filters)

  const exportExcel = async () => {
    setExporting(true)
    try {
      const params = Object.fromEntries(
        Object.entries(filters).filter(([key, v]) => !['page', 'page_size'].includes(key) && v !== '' && v !== undefined),
      )
      await downloadFile('/employees/export', params, 'employees.xlsx')
    } catch (e) {
      toast.error(errorMessage(e))
    } finally {
      setExporting(false)
    }
  }

  const hasFilters = !!(filters.q || filters.department_id || filters.branch_id || filters.status || filters.include_dismissed)

  return (
    <>
      <PageHeader
        title={t('employees.title')}
        description={t('employees.subtitle')}
        actions={
          <>
            {can('employees.import') && (
              <>
                <Button variant="secondary" icon={<FileSpreadsheet className="size-4" />} onClick={() => setImportOpen(true)}>
                  {t('employees.import')}
                </Button>
                <Button variant="secondary" icon={<Download className="size-4" />} loading={exporting} onClick={exportExcel}>
                  {t('employees.export')}
                </Button>
              </>
            )}
            {can('employees.write') && (
              <Button icon={<Plus className="size-4" />} onClick={() => navigate('/employees/new')}>
                {t('employees.add')}
              </Button>
            )}
          </>
        }
      />

      <Card>
        <div className="grid gap-3 border-b border-slate-100 p-4 md:grid-cols-2 xl:grid-cols-[1.6fr_1.5fr_1fr_1.1fr_auto]">
          <div className="relative">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
            <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('employees.search')} className="pl-9" />
          </div>
          <DepartmentSelect
            value={filters.department_id}
            onChange={(e) => update({ department_id: e.target.value })}
            placeholder={t('employees.all_departments')}
          />
          <BranchSelect value={filters.branch_id} onChange={(e) => update({ branch_id: e.target.value })} placeholder={t('employees.all_branches')} />
          <EnumSelect
            enumName="employment_status"
            value={filters.status}
            onChange={(e) => update({ status: e.target.value })}
            placeholder={t('employees.all_statuses')}
          />
          <div className="flex items-center gap-3">
            <Checkbox
              label={t('employees.include_dismissed')}
              checked={!!filters.include_dismissed}
              onChange={(e) => update({ include_dismissed: e.target.checked ? 1 : null })}
            />
            {hasFilters && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setSearch('')
                  setParams({}, { replace: true })
                }}
              >
                {t('common.reset')}
              </Button>
            )}
          </div>
        </div>

        {isLoading ? (
          <div className="flex justify-center py-16">
            <Spinner className="size-7" />
          </div>
        ) : error ? (
          <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
        ) : !data?.items.length ? (
          <EmptyState
            icon={<Users className="size-6" />}
            title={hasFilters ? t('common.nothing_found') : t('common.empty')}
            action={
              !hasFilters && can('employees.write') ? (
                <Button icon={<Plus className="size-4" />} onClick={() => navigate('/employees/new')}>
                  {t('employees.add')}
                </Button>
              ) : undefined
            }
          />
        ) : (
          <div className={isFetching ? 'opacity-60 transition-opacity' : 'transition-opacity'}>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-100 text-sm">
                <thead className="bg-slate-50/60 text-left text-xs font-medium tracking-wide text-slate-500 uppercase">
                  <tr>
                    <th className="px-4 py-3">{t('employees.columns.name')}</th>
                    <th className="hidden px-4 py-3 md:table-cell">{t('employees.columns.department')}</th>
                    <th className="hidden px-4 py-3 lg:table-cell">{t('employees.columns.phone')}</th>
                    <th className="hidden px-4 py-3 xl:table-cell">{t('employees.columns.hire_date')}</th>
                    <th className="hidden px-4 py-3 sm:table-cell">{t('employees.columns.status')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((e) => (
                    <tr key={e.id} className="cursor-pointer hover:bg-slate-50" onClick={() => navigate(`/employees/${e.id}`)}>
                      <td className="px-4 py-3">
                        <Link to={`/employees/${e.id}`} className="flex items-center gap-3" onClick={(ev) => ev.stopPropagation()}>
                          <Avatar name={e.full_name} src={e.photo_url} size="sm" />
                          <span className="min-w-0">
                            <span className="block truncate font-medium text-slate-900">{e.full_name}</span>
                            <span className="block truncate text-xs text-slate-500">
                              {positionTitle(e.position) || '—'}
                              {e.employee_number && <span className="text-slate-400"> · #{e.employee_number}</span>}
                            </span>
                            <Badge tone={STATUS_TONE[e.employment_status]} className="mt-1 sm:hidden">
                              {t(`enums.employment_status.${e.employment_status}`)}
                            </Badge>
                          </span>
                        </Link>
                      </td>
                      <td className="hidden px-4 py-3 text-slate-600 md:table-cell">{deptName(e.department) || '—'}</td>
                      <td className="hidden px-4 py-3 whitespace-nowrap text-slate-600 lg:table-cell">{e.phone || e.work_phone || '—'}</td>
                      <td className="hidden px-4 py-3 whitespace-nowrap text-slate-600 xl:table-cell">{formatDate(e.hire_date) || '—'}</td>
                      <td className="hidden px-4 py-3 sm:table-cell">
                        <Badge tone={STATUS_TONE[e.employment_status]}>{t(`enums.employment_status.${e.employment_status}`)}</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={data.page} pages={data.pages} total={data.total} onChange={(page) => update({ page })} />
          </div>
        )}
      </Card>

      <ImportModal open={importOpen} onClose={() => setImportOpen(false)} />
    </>
  )
}
