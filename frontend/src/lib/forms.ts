/** Forma qiymatlaridan API uchun ma'lumot: raqamli ID'lar songa, bo'sh satrlar null'ga. */
export function toPayload(values: Record<string, unknown>, numeric: string[] = []) {
  return Object.fromEntries(
    Object.entries(values).map(([key, value]) => {
      if (value === '' || value === undefined) return [key, null]
      if (numeric.includes(key)) return [key, Number(value)]
      return [key, value]
    }),
  )
}
