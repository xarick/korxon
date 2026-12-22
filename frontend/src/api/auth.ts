import { useQuery } from '@tanstack/react-query'

import i18n from '@/i18n'
import { api, refreshAccessToken } from '@/lib/api'
import { queryClient } from '@/lib/queryClient'
import { useAuth } from '@/stores/auth'
import type { Language, Me, Meta, TokenResponse } from '@/types/api'

export async function loadMe(): Promise<Me> {
  const { data } = await api.get<Me>('/auth/me')
  useAuth.getState().setMe(data)
  if (data.user.language !== i18n.language) await i18n.changeLanguage(data.user.language)
  return data
}

export async function login(loginValue: string, password: string, code?: string) {
  const { data } = await api.post<TokenResponse>('/auth/login', { login: loginValue, password, code: code || null })
  useAuth.getState().setToken(data.access_token)
  await loadMe()
}

let bootstrapping: Promise<void> | null = null

/** Sahifa ochilganda: refresh cookie bo'lsa sessiyani tiklaydi. */
export function bootstrapSession(): Promise<void> {
  bootstrapping ??= (async () => {
    const token = await refreshAccessToken()
    if (!token) {
      useAuth.getState().clear()
      return
    }
    try {
      await loadMe()
    } catch {
      useAuth.getState().clear()
    }
  })().finally(() => {
    bootstrapping = null
  })
  return bootstrapping
}

export async function logout() {
  try {
    await api.post('/auth/logout')
  } finally {
    useAuth.getState().clear()
    queryClient.clear()
  }
}

/** Tilni almashtiradi va (kirgan bo'lsa) profilga saqlaydi. */
export async function changeLanguage(language: Language) {
  await i18n.changeLanguage(language)
  if (useAuth.getState().status === 'authenticated') {
    const { data } = await api.patch<Me>('/auth/me', { language })
    useAuth.getState().setMe(data)
  }
  // Ikki tilli nomlar (bo'lim, lavozim) qayta chizilishi uchun
  void queryClient.invalidateQueries()
}

export async function changePassword(current_password: string, new_password: string) {
  await api.post('/auth/change-password', { current_password, new_password })
}

export async function forgotPassword(loginValue: string) {
  await api.post('/auth/forgot-password', { login: loginValue })
}

export async function resetPassword(token: string, new_password: string) {
  await api.post('/auth/reset-password', { token, new_password })
}

export function useMeta() {
  return useQuery({
    queryKey: ['meta'],
    queryFn: async () => (await api.get<Meta>('/meta')).data,
    staleTime: 5 * 60_000,
  })
}
