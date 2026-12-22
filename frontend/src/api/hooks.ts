import { keepPreviousData, useMutation, useQuery, useQueryClient, type QueryKey } from '@tanstack/react-query'

import { loadMe } from '@/api/auth'
import { api, cleanParams } from '@/lib/api'

/** GET so'rovi uchun umumiy hook. */
export function useApiQuery<T>(key: QueryKey, url: string, params?: object, enabled = true) {
  return useQuery({
    queryKey: [...key, params ?? {}],
    queryFn: async () => (await api.get<T>(url, { params: params ? cleanParams(params) : undefined })).data,
    placeholderData: keepPreviousData,
    enabled,
  })
}

/** Ro'yxatdagi so'rovlarni yangilaydi; `['me']` bo'lsa — joriy foydalanuvchi ruxsatlarini ham. */
export function refresh(qc: ReturnType<typeof useQueryClient>, keys: QueryKey[]) {
  return Promise.all(
    keys.map((queryKey) => (queryKey[0] === 'me' ? loadMe().catch(() => undefined) : qc.invalidateQueries({ queryKey }))),
  )
}

/** Yaratish (POST) yoki tahrirlash (PATCH/PUT) — `id` berilsa tahrirlanadi. */
export function useSave<In, Out = unknown>(url: string, invalidate: QueryKey[], method: 'patch' | 'put' = 'patch') {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, data }: { id?: number | null; data: In }) => {
      const response = id ? await api[method]<Out>(`${url}/${id}`, data) : await api.post<Out>(url, data)
      return response.data
    },
    onSuccess: () => refresh(qc, invalidate),
  })
}

export function useRemove(url: string, invalidate: QueryKey[]) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (id: number) => {
      await api.delete(`${url}/${id}`)
    },
    onSuccess: () => refresh(qc, invalidate),
  })
}

/** Istalgan amal (POST/PUT/DELETE) va undan keyin yangilanadigan so'rovlar. */
export function useAction<In, Out = unknown>(
  fn: (input: In) => Promise<Out>,
  invalidate: QueryKey[],
) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => refresh(qc, invalidate),
  })
}
