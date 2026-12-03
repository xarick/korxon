import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'

import type { Language } from '@/types/api'

import ru from './locales/ru.json'
import uz from './locales/uz.json'

export const LANGUAGES: Language[] = ['uz', 'ru']
const STORAGE_KEY = 'korxon.lang'

function initialLanguage(): Language {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'uz' || saved === 'ru') return saved
  } catch {
    // localStorage yopiq bo'lishi mumkin (private rejim)
  }
  return navigator.language?.toLowerCase().startsWith('ru') ? 'ru' : 'uz'
}

void i18n.use(initReactI18next).init({
  resources: { uz: { translation: uz }, ru: { translation: ru } },
  lng: initialLanguage(),
  fallbackLng: 'uz',
  interpolation: { escapeValue: false },
})

document.documentElement.lang = i18n.language

i18n.on('languageChanged', (lng) => {
  document.documentElement.lang = lng
  try {
    localStorage.setItem(STORAGE_KEY, lng)
  } catch {
    // e'tiborsiz
  }
})

export function currentLanguage(): Language {
  return i18n.language === 'ru' ? 'ru' : 'uz'
}

export default i18n
