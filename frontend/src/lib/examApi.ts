import axios from 'axios'

import i18n from '@/i18n'

import { API_BASE } from './api'

/**
 * Nomzodlar uchun alohida klient: o'z tokeni (sessionStorage), cookie va refresh yo'q.
 * Xodim sessiyasi bilan hech qanday aloqasi yo'q.
 */
const KEY = 'korxon.exam'

export const examToken = {
  get: () => sessionStorage.getItem(KEY),
  set: (token: string) => sessionStorage.setItem(KEY, token),
  clear: () => sessionStorage.removeItem(KEY),
}

export const examApi = axios.create({ baseURL: API_BASE })

examApi.interceptors.request.use((config) => {
  const token = examToken.get()
  if (token) config.headers.Authorization = `Bearer ${token}`
  config.headers['Accept-Language'] = i18n.language
  return config
})

examApi.interceptors.response.use(
  (r) => r,
  (error) => {
    const status = error.response?.status
    const isLogin = error.config?.url?.startsWith('/exam/login')
    if (status === 401 && !isLogin) {
      examToken.clear()
      window.location.assign('/exam/login')
    }
    return Promise.reject(error)
  },
)
