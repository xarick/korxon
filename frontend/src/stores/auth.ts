import { create } from 'zustand'

import type { Me, Permission } from '@/types/api'

type Status = 'unknown' | 'authenticated' | 'anonymous'

interface AuthState {
  /** Access token faqat xotirada saqlanadi; refresh token httpOnly cookie'da. */
  token: string | null
  me: Me | null
  status: Status
  setToken: (token: string) => void
  setMe: (me: Me) => void
  clear: () => void
}

export const useAuth = create<AuthState>()((set) => ({
  token: null,
  me: null,
  status: 'unknown',
  setToken: (token) => set({ token }),
  setMe: (me) => set({ me, status: 'authenticated' }),
  clear: () => set({ token: null, me: null, status: 'anonymous' }),
}))

/** Joriy foydalanuvchida ruxsat bormi. */
export function useCan(): (permission: Permission) => boolean {
  const permissions = useAuth((s) => s.me?.permissions)
  return (permission) => !!permissions?.includes(permission)
}
