import type { CandidateStatus } from '@/types/api'

export const CANDIDATE_STATUSES: CandidateStatus[] = ['new', 'testing', 'completed', 'hired', 'rejected']

export const CANDIDATE_TONE = {
  new: 'gray',
  testing: 'blue',
  completed: 'amber',
  hired: 'green',
  rejected: 'red',
} as const satisfies Record<CandidateStatus, string>
