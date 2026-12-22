import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'

import i18n from '@/i18n'
import { useAuth } from '@/stores/auth'
import type { ApiErrorBody, TokenResponse } from '@/types/api'

export const API_BASE = '/api/v1'

export const api = axios.create({ baseURL: API_BASE, withCredentials: true })

api.interceptors.request.use((config) => {
  const token = useAuth.getState().token
  if (token) config.headers.Authorization = `Bearer ${token}`
  config.headers['Accept-Language'] = i18n.language
  return config
})

let refreshing: Promise<string | null> | null = null

/** Refresh cookie orqali yangi access token oladi. Bir vaqtda faqat bitta so'rov ketadi. */
export function refreshAccessToken(): Promise<string | null> {
  refreshing ??= axios
    .post<TokenResponse>(`${API_BASE}/auth/refresh`, null, { withCredentials: true })
    .then(({ data }) => {
      useAuth.getState().setToken(data.access_token)
      return data.access_token
    })
    .catch(() => null)
    .finally(() => {
      refreshing = null
    })
  return refreshing
}

type RetryConfig = InternalAxiosRequestConfig & { _retried?: boolean }

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as RetryConfig | undefined
    const isAuthCall = /^\/auth\/(login|refresh|forgot-password|reset-password)/.test(original?.url ?? '')
    if (error.response?.status === 401 && original && !original._retried && !isAuthCall) {
      original._retried = true
      const token = await refreshAccessToken()
      if (token) {
        original.headers.Authorization = `Bearer ${token}`
        return api(original)
      }
      useAuth.getState().clear()
    }
    return Promise.reject(error)
  },
)

/** Xatodan foydalanuvchiga ko'rsatiladigan matn. */
export function errorMessage(error: unknown): string {
  if (axios.isAxiosError<ApiErrorBody>(error)) {
    if (!error.response) return i18n.t('common.network_error')
    const detail = error.response.data?.detail
    if (detail && typeof detail === 'object' && 'message' in detail) return detail.message
  }
  return i18n.t('common.error')
}

/** Backend xatosining kodi (masalan `auth.totp_required`). */
export function errorCode(error: unknown): string | undefined {
  return axios.isAxiosError<ApiErrorBody>(error) ? error.response?.data?.detail?.code : undefined
}

/** 422 javobidagi maydon xatolari: { field: message }. */
export function fieldErrors(error: unknown): Record<string, string> {
  if (!axios.isAxiosError<ApiErrorBody>(error)) return {}
  const errors = error.response?.data?.detail?.errors ?? []
  return Object.fromEntries(errors.map((e) => [e.field, e.message]))
}

/** Faylni yuklab olish (Content-Disposition'dagi nom bilan). */
export async function downloadFile(url: string, params?: object, fallbackName = 'file') {
  const response = await api.get<Blob>(url, { params, responseType: 'blob' })
  const disposition = String(response.headers['content-disposition'] ?? '')
  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(disposition)?.[1]
  const name = (encoded && decodeURIComponent(encoded)) || /filename="?([^";]+)"?/.exec(disposition)?.[1] || fallbackName
  const link = document.createElement('a')
  link.href = URL.createObjectURL(response.data)
  link.download = name
  link.click()
  URL.revokeObjectURL(link.href)
}

/** Bo'sh qiymatli parametrlarni olib tashlaydi. */
export function cleanParams<T extends object>(params: T): Partial<T> {
  return Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ''),
  ) as Partial<T>
}
