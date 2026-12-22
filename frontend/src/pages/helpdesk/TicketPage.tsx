import { AlertTriangle, CheckCircle2, Lock, RotateCcw, Star, UserPlus } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'

import { useHelpdeskAgents, useHelpdeskCategories, useRateTicket, useTicket, useTicketComment, useTicketStatus, useUpdateTicket } from '@/api/modules'
import { BackLink } from '@/components/content/BackLink'
import { QueryState } from '@/components/content/QueryState'
import { Avatar, Badge, Button, Card, CardHeader, Checkbox, Field, InfoItem, PageHeader, Select, Textarea } from '@/components/ui'
import { Attachments } from '@/features/attachments/Attachments'
import { TICKET_PRIORITIES, TICKET_PRIORITY_TONE, TICKET_STATUS_TONE } from '@/features/helpdesk/meta'
import { attempt } from '@/lib/attempt'
import { cn, formatDateTime, localized } from '@/lib/utils'
import { useAuth } from '@/stores/auth'
import type { TicketDetail, TicketEvent, TicketPriority, TicketStatus } from '@/types/modules'

export default function TicketPage() {
  const { t } = useTranslation()
  const id = Number(useParams().id)
  const query = useTicket(id)
  return (
    <>
      <BackLink to={query.data?.is_agent ? '/helpdesk?tab=queue' : '/helpdesk'} label={t('helpdesk.title')} />
      <QueryState query={query}>{query.data && <Ticket key={query.data.id} ticket={query.data} />}</QueryState>
    </>
  )
}

function Ticket({ ticket }: { ticket: TicketDetail }) {
  const { t } = useTranslation()
  const myId = useAuth((s) => s.me?.user.id)
  const mine = ticket.requester?.id === myId
  const status = useTicketStatus(ticket.id)
  const closed = ticket.status === 'closed'
  const setStatus = (value: TicketStatus) => attempt(() => status.mutateAsync({ status: value }), t('common.saved'))

  return (
    <>
      <PageHeader
        title={<><span className="font-normal text-slate-400">#{ticket.id}</span> {ticket.title}</>}
        description={
          <span className="flex flex-wrap items-center gap-2">
            <Badge tone={TICKET_STATUS_TONE[ticket.status]}>{t(`helpdesk.status.${ticket.status}`)}</Badge>
            <Badge tone={TICKET_PRIORITY_TONE[ticket.priority]}>{t(`helpdesk.priority.${ticket.priority}`)}</Badge>
            {ticket.is_overdue && <span className="inline-flex items-center gap-1 font-medium text-red-600"><AlertTriangle className="size-4" />{t('helpdesk.overdue')}</span>}
          </span>
        }
        actions={
          <>
            {(mine || ticket.is_agent) && ticket.status === 'resolved' && <Button variant="secondary" icon={<RotateCcw className="size-4" />} loading={status.isPending} onClick={() => setStatus('in_progress')}>{t('helpdesk.not_solved')}</Button>}
            {!ticket.is_agent && !closed && ticket.status !== 'resolved' && <Button variant="secondary" loading={status.isPending} onClick={() => setStatus('closed')}>{t('helpdesk.close')}</Button>}
            {ticket.is_agent && !closed && ticket.status !== 'resolved' && <Button icon={<CheckCircle2 className="size-4" />} loading={status.isPending} onClick={() => setStatus('resolved')}>{t('helpdesk.resolve')}</Button>}
          </>
        }
      />
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="min-w-0 space-y-6 lg:col-span-2">
          {(ticket.description || ticket.location || ticket.asset) && (
            <Card className="space-y-4 p-5">
              {ticket.description && <p className="text-sm whitespace-pre-line text-slate-800">{ticket.description}</p>}
              <dl className="grid gap-4 empty:hidden sm:grid-cols-2">
                {ticket.location && <InfoItem label={t('helpdesk.location')} value={ticket.location} />}
                {ticket.asset && <InfoItem label={t('helpdesk.asset')} value={<Link className="text-brand-700 hover:underline" to={`/assets/${ticket.asset.id}`}>{ticket.asset.name} ({ticket.asset.inventory_number})</Link>} />}
              </dl>
            </Card>
          )}
          {ticket.can_rate && <RateCard ticketId={ticket.id} />}
          {ticket.rating && (
            <Card className="flex items-center gap-3 p-5 text-sm text-slate-700">
              <Stars value={ticket.rating} /> {ticket.rating_comment}
            </Card>
          )}
          <Card>
            <CardHeader title={t('helpdesk.conversation')} />
            <ul className="space-y-4 px-5 py-4">
              {ticket.events.map((e) => <Event key={e.id} event={e} />)}
              {!ticket.events.length && <li className="text-sm text-slate-500">{t('helpdesk.no_events')}</li>}
            </ul>
            {!closed && <CommentForm ticket={ticket} />}
          </Card>
        </div>
        <div className="space-y-6">
          {ticket.is_agent && !closed ? <AgentPanel ticket={ticket} myId={myId} /> : null}
          <Card>
            <dl className="space-y-4 px-5 py-4">
              <InfoItem label={t('helpdesk.category')} value={localized(ticket.category.name_uz, ticket.category.name_ru)} />
              {!mine && <InfoItem label={t('helpdesk.requester')} value={ticket.requester?.full_name} />}
              <InfoItem label={t('helpdesk.assignee')} value={ticket.assignee?.full_name ?? t('helpdesk.unassigned')} />
              <InfoItem label={t('helpdesk.created_at')} value={formatDateTime(ticket.created_at)} />
              {ticket.due_at && <InfoItem label={t('helpdesk.due_at')} value={formatDateTime(ticket.due_at)} />}
              {ticket.resolved_at && <InfoItem label={t('helpdesk.resolved_at')} value={formatDateTime(ticket.resolved_at)} />}
            </dl>
            <Attachments owner="ticket" ownerId={ticket.id} className="border-t border-slate-100 px-5 py-4" />
          </Card>
        </div>
      </div>
    </>
  )
}

function Event({ event }: { event: TicketEvent }) {
  const { t } = useTranslation()
  const author = event.author?.full_name ?? t('helpdesk.system')
  if (event.kind === 'status' || event.kind === 'assigned') {
    return (
      <li className="text-xs text-slate-500">
        <span className="font-medium text-slate-700">{author}</span>{' — '}
        {event.kind === 'status' ? t(`helpdesk.status.${event.body}`) : t('helpdesk.assigned_to', { name: event.body })} · {formatDateTime(event.created_at)}
      </li>
    )
  }
  const internal = event.kind === 'internal'
  return (
    <li className="flex gap-3">
      <Avatar name={author} size="sm" />
      <div className={cn('min-w-0 flex-1 rounded-lg px-4 py-3', internal ? 'bg-amber-50' : 'bg-slate-50')}>
        <p className="mb-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <span className="font-medium text-slate-800">{author}</span>
          {formatDateTime(event.created_at)}
          {internal && <span className="inline-flex items-center gap-1 text-amber-700"><Lock className="size-3" />{t('helpdesk.internal')}</span>}
        </p>
        <p className="text-sm break-words whitespace-pre-line text-slate-800">{event.body}</p>
      </div>
    </li>
  )
}

function CommentForm({ ticket }: { ticket: TicketDetail }) {
  const { t } = useTranslation()
  const comment = useTicketComment(ticket.id)
  const status = useTicketStatus(ticket.id)
  const [body, setBody] = useState('')
  const [internal, setInternal] = useState(false)
  const send = async (waiting = false) => {
    const done = await attempt(() => (waiting ? status.mutateAsync({ status: 'waiting', comment: body }) : comment.mutateAsync({ body, internal })))
    if (done) {
      setBody('')
      setInternal(false)
    }
  }
  return (
    <div className="space-y-3 border-t border-slate-100 px-5 py-4">
      <Textarea value={body} onChange={(e) => setBody(e.target.value)} placeholder={t('helpdesk.comment_placeholder')} aria-label={t('helpdesk.comment_placeholder')} maxLength={5000} />
      <div className="flex flex-wrap items-center gap-3">
        {ticket.is_agent && <Checkbox label={t('helpdesk.internal_hint')} checked={internal} onChange={(e) => setInternal(e.target.checked)} />}
        <div className="ml-auto flex gap-2">
          {ticket.is_agent && ticket.status !== 'waiting' && !internal && <Button variant="secondary" size="sm" disabled={!body.trim()} loading={status.isPending} onClick={() => send(true)}>{t('helpdesk.ask')}</Button>}
          <Button size="sm" disabled={!body.trim()} loading={comment.isPending} onClick={() => send()}>{t('helpdesk.reply')}</Button>
        </div>
      </div>
    </div>
  )
}

function AgentPanel({ ticket, myId }: { ticket: TicketDetail; myId?: number }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { data: agents = [] } = useHelpdeskAgents(ticket.category.id, true)
  const { data: categories = [] } = useHelpdeskCategories()
  const update = useUpdateTicket(ticket.id)
  // Ijrochi ro'yxatda bo'lmasa ham (masalan, bo'limdan ketgan) nomi ko'rinsin
  const options = ticket.assignee && !agents.some((a) => a.id === ticket.assignee?.id) ? [ticket.assignee, ...agents] : agents

  return (
    <Card className="space-y-4 p-5">
      <Field label={t('helpdesk.assignee')}>
        <Select value={ticket.assignee?.id ?? ''} disabled={update.isPending} onChange={(e) => attempt(() => update.mutateAsync({ assignee_id: Number(e.target.value) || null }), t('common.saved'))}>
          <option value="">{t('helpdesk.unassigned')}</option>
          {options.map((a) => <option key={a.id} value={a.id}>{a.full_name}</option>)}
        </Select>
      </Field>
      {myId && ticket.assignee?.id !== myId && (
        <Button variant="outline" size="sm" icon={<UserPlus className="size-4" />} loading={update.isPending} onClick={() => attempt(() => update.mutateAsync({ assignee_id: myId }), t('common.saved'))}>{t('helpdesk.take')}</Button>
      )}
      <Field label={t('helpdesk.priority_label')}>
        <Select value={ticket.priority} disabled={update.isPending} onChange={(e) => attempt(() => update.mutateAsync({ priority: e.target.value as TicketPriority }), t('common.saved'))}>
          {TICKET_PRIORITIES.map((p) => <option key={p} value={p}>{t(`helpdesk.priority.${p}`)}</option>)}
        </Select>
      </Field>
      <Field label={t('helpdesk.category')} hint={t('helpdesk.category_move_hint')}>
        <Select
          value={ticket.category.id}
          disabled={update.isPending}
          onChange={async (e) => {
            // Boshqa bo'limga o'tkazilgach murojaat bizga ko'rinmasligi mumkin
            if (await attempt(() => update.mutateAsync({ category_id: Number(e.target.value) }), t('helpdesk.moved'))) navigate('/helpdesk?tab=queue')
          }}
        >
          {!categories.some((c) => c.id === ticket.category.id) && <option value={ticket.category.id}>{localized(ticket.category.name_uz, ticket.category.name_ru)}</option>}
          {categories.map((c) => <option key={c.id} value={c.id}>{localized(c.name_uz, c.name_ru)}</option>)}
        </Select>
      </Field>
    </Card>
  )
}

function Stars({ value, onChange }: { value: number; onChange?: (v: number) => void }) {
  return (
    <span className="inline-flex">
      {[1, 2, 3, 4, 5].map((n) => {
        const star = <Star className={cn('size-5', n <= value ? 'fill-amber-400 text-amber-400' : 'text-slate-300')} />
        return onChange ? <button key={n} type="button" aria-label={String(n)} onClick={() => onChange(n)} className="p-0.5">{star}</button> : <span key={n}>{star}</span>
      })}
    </span>
  )
}

function RateCard({ ticketId }: { ticketId: number }) {
  const { t } = useTranslation()
  const rate = useRateTicket(ticketId)
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  return (
    <Card className="space-y-3 border-emerald-200 bg-emerald-50/40 p-5">
      <p className="text-sm font-medium text-slate-800">{t('helpdesk.rate_prompt')}</p>
      <Stars value={rating} onChange={setRating} />
      {rating > 0 && (
        <>
          <Textarea rows={2} value={comment} onChange={(e) => setComment(e.target.value)} placeholder={t('helpdesk.rate_comment')} aria-label={t('helpdesk.rate_comment')} maxLength={2000} />
          <Button size="sm" loading={rate.isPending} onClick={() => attempt(() => rate.mutateAsync({ rating, comment: comment || null }), t('helpdesk.rated'))}>{t('helpdesk.rate')}</Button>
        </>
      )}
    </Card>
  )
}
