import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'

import { PageHeader, Tabs } from '@/components/ui'
import { TodayCard } from '@/features/attendance/TodayCard'
import { useCan } from '@/stores/auth'

import { BoardTab } from './BoardTab'
import { CalendarTab } from './CalendarTab'
import { MyMonthTab } from './MyMonthTab'
import { RulesTab } from './RulesTab'
import { TimesheetTab } from './TimesheetTab'

type Tab = 'today' | 'timesheet' | 'my' | 'calendar' | 'rules'

export default function AttendancePage() {
  const { t } = useTranslation()
  const can = useCan()
  const [params, setParams] = useSearchParams()
  const manage = can('attendance.manage')
  // Rahbar o'z bo'limini, HR va direktor — hammani ko'radi
  const team = manage || can('employees.read_all') || can('employees.read_department')

  const tabs: { value: Tab; label: string }[] = []
  if (team) tabs.push({ value: 'today', label: t('attendance.tabs.today') }, { value: 'timesheet', label: t('attendance.tabs.timesheet') })
  tabs.push({ value: 'my', label: t('attendance.tabs.my') }, { value: 'calendar', label: t('attendance.tabs.calendar') })
  if (manage) tabs.push({ value: 'rules', label: t('attendance.tabs.rules') })

  const requested = params.get('tab') as Tab | null
  const tab = tabs.some((x) => x.value === requested) ? (requested as Tab) : tabs[0].value
  const setTab = (value: Tab) => setParams({ tab: value }, { replace: true })

  return (
    <>
      <PageHeader title={t('attendance.title')} description={t('attendance.subtitle')} />
      <div className="mb-4">
        <Tabs tabs={tabs} value={tab} onChange={setTab} />
      </div>
      {tab === 'today' && <BoardTab />}
      {tab === 'timesheet' && <TimesheetTab />}
      {tab === 'my' && (
        <div className="grid gap-6 lg:grid-cols-[1fr_20rem]">
          <div className="min-w-0"><MyMonthTab /></div>
          <div><TodayCard /></div>
        </div>
      )}
      {tab === 'calendar' && <CalendarTab canManage={manage} />}
      {tab === 'rules' && <RulesTab />}
    </>
  )
}
