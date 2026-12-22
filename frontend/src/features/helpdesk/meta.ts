import type { Tone } from '@/components/ui'
import type { TicketPriority, TicketStatus } from '@/types/modules'

export const TICKET_PRIORITIES: TicketPriority[] = ['low', 'normal', 'high', 'urgent']
export const TICKET_STATUSES: TicketStatus[] = ['new', 'in_progress', 'waiting', 'resolved', 'closed']
export const TICKET_STATUS_TONE: Record<TicketStatus, Tone> = { new: 'blue', in_progress: 'purple', waiting: 'amber', resolved: 'green', closed: 'gray' }
export const TICKET_PRIORITY_TONE: Record<TicketPriority, Tone> = { low: 'gray', normal: 'blue', high: 'amber', urgent: 'red' }
