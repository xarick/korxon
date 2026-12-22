import i18n from '@/i18n'

/** Serverdagi cheklov bilan bir xil turlar. */
export const IMAGE_TYPES = 'image/jpeg,image/png,image/webp'

/**
 * Rasmni yuklashdan oldin brauzerda kichraytiradi: telefon surati bir necha MB bo'ladi,
 * avatar uchun 512px yetarli. `square` — markazidan kvadrat qirqib oladi.
 */
export async function shrinkImage(file: File, max: number, square = false): Promise<File> {
  let bitmap: ImageBitmap
  try {
    bitmap = await createImageBitmap(file)
  } catch {
    throw new Error(i18n.t('common.bad_image'))
  }
  const side = Math.min(bitmap.width, bitmap.height)
  const sw = square ? side : bitmap.width
  const sh = square ? side : bitmap.height
  const scale = Math.min(1, max / Math.max(sw, sh))
  const canvas = document.createElement('canvas')
  canvas.width = Math.max(1, Math.round(sw * scale))
  canvas.height = Math.max(1, Math.round(sh * scale))
  canvas
    .getContext('2d')!
    .drawImage(bitmap, (bitmap.width - sw) / 2, (bitmap.height - sh) / 2, sw, sh, 0, 0, canvas.width, canvas.height)
  bitmap.close()
  // Logotipning shaffof foni saqlanib qolsin
  const type = square ? 'image/jpeg' : 'image/png'
  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, type, 0.9))
  if (!blob) throw new Error(i18n.t('common.bad_image'))
  return new File([blob], square ? 'photo.jpg' : 'logo.png', { type })
}
