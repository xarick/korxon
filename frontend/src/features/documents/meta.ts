import type { Tone } from '@/components/ui'
import type { DocumentKind, DocumentStatus } from '@/types/modules'

export const DOCUMENT_KINDS: DocumentKind[] = ['order', 'contract', 'reference', 'policy', 'other']
export const DOCUMENT_STATUSES: DocumentStatus[] = ['draft', 'issued', 'cancelled']
export const DOCUMENT_TONE: Record<DocumentStatus, Tone> = { draft: 'amber', issued: 'green', cancelled: 'gray' }
