import type { CandidateStatus, InterviewResult, VacancyStatus } from '@/types/api'

export const CANDIDATE_STATUSES: CandidateStatus[] = ['new', 'testing', 'completed', 'interview', 'offer', 'hired', 'rejected']

export const CANDIDATE_TONE = {
  new: 'gray',
  testing: 'blue',
  completed: 'amber',
  interview: 'purple',
  offer: 'purple',
  hired: 'green',
  rejected: 'red',
} as const satisfies Record<CandidateStatus, string>

export const VACANCY_STATUSES: VacancyStatus[] = ['open', 'paused', 'closed']
export const VACANCY_TONE = { open: 'green', paused: 'amber', closed: 'gray' } as const satisfies Record<VacancyStatus, string>

export const INTERVIEW_TONE = {
  planned: 'blue',
  passed: 'green',
  failed: 'red',
  cancelled: 'gray',
} as const satisfies Record<InterviewResult, string>
