import type { ReactNode } from 'react'
import { create } from 'zustand'

// ── Tasdiqlash oynasi: `await confirm({...})` ──

interface ConfirmOptions {
  title: string
  message: ReactNode
  confirmText?: string
  danger?: boolean
}

interface ConfirmState {
  options: ConfirmOptions | null
  resolve: ((ok: boolean) => void) | null
}

export const useConfirmStore = create<ConfirmState>(() => ({ options: null, resolve: null }))

export function confirm(options: ConfirmOptions): Promise<boolean> {
  return new Promise((resolve) => useConfirmStore.setState({ options, resolve }))
}
