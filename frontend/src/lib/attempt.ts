import { toast } from 'sonner'

import { errorMessage } from './api'

/** Amalni bajaradi, xatoni toast'da ko'rsatadi. Muvaffaqiyatli bo'lsa natijani, aks holda `null` qaytaradi. */
export async function attempt<T>(action: () => Promise<T>, success?: string): Promise<{ data: T } | null> {
  try {
    const data = await action()
    if (success) toast.success(success)
    return { data }
  } catch (e) {
    toast.error(errorMessage(e))
    return null
  }
}
