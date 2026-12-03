import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'

import { PageHeader, Tabs } from '@/components/ui'

import { BranchesTab } from './BranchesTab'
import { DepartmentsTab } from './DepartmentsTab'
import { PositionsTab } from './PositionsTab'

type Tab = 'departments' | 'positions' | 'branches'

export default function StructurePage() {
  const { t } = useTranslation()
  const [params, setParams] = useSearchParams()
  const [tab, setTab] = useState<Tab>((params.get('tab') as Tab) || 'departments')

  const change = (value: Tab) => {
    setTab(value)
    setParams(value === 'departments' ? {} : { tab: value }, { replace: true })
  }

  return (
    <>
      <PageHeader title={t('structure.title')} description={t('structure.subtitle')} />
      <Tabs
        value={tab}
        onChange={change}
        tabs={[
          { value: 'departments', label: t('structure.departments') },
          { value: 'positions', label: t('structure.positions') },
          { value: 'branches', label: t('structure.branches') },
        ]}
      />
      {tab === 'departments' && <DepartmentsTab />}
      {tab === 'positions' && <PositionsTab />}
      {tab === 'branches' && <BranchesTab />}
    </>
  )
}
