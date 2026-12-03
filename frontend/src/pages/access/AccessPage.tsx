import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'

import { PageHeader, Tabs } from '@/components/ui'

import { GroupsTab } from './GroupsTab'
import { RolesTab } from './RolesTab'

type Tab = 'roles' | 'groups'

export default function AccessPage() {
  const { t } = useTranslation()
  const [params, setParams] = useSearchParams()
  const [tab, setTab] = useState<Tab>((params.get('tab') as Tab) || 'roles')
  return (
    <>
      <PageHeader title={t('access.title')} description={t('access.subtitle')} />
      <div className="mb-4">
        <Tabs
          value={tab}
          onChange={(v) => {
            setTab(v)
            setParams({ tab: v }, { replace: true })
          }}
          tabs={[
            { value: 'roles', label: t('access.roles') },
            { value: 'groups', label: t('access.groups') },
          ]}
        />
      </div>
      {tab === 'roles' ? <RolesTab /> : <GroupsTab />}
    </>
  )
}
