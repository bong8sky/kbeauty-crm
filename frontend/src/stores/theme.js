import { defineStore } from 'pinia'
import { ref } from 'vue'

export const THEME_STORAGE_KEY = 'kbeauty_theme'

export function applyTheme(theme) {
  document.documentElement.setAttribute('data-theme', theme)
}

export function initTheme() {
  applyTheme(localStorage.getItem(THEME_STORAGE_KEY) || 'dark')
}

export const useThemeStore = defineStore('theme', () => {
  const theme = ref(localStorage.getItem(THEME_STORAGE_KEY) || 'dark')

  function setTheme(value) {
    theme.value = value
    localStorage.setItem(THEME_STORAGE_KEY, value)
    applyTheme(value)
  }

  function toggleTheme() {
    setTheme(theme.value === 'dark' ? 'light' : 'dark')
  }

  return { theme, setTheme, toggleTheme }
})
