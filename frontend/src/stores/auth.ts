import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api, setCsrfToken } from '@/lib/api'
import type { User } from '@/types/api'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const googleAuthEnabled = ref(false)
  const initialized = ref(false)
  const isAuthenticated = computed(() => user.value !== null)

  async function init() {
    if (initialized.value) return
    try {
      const resp = await api.me()
      user.value = resp.user
      googleAuthEnabled.value = resp.google_auth_enabled
      setCsrfToken(resp.csrf_token)
    } catch {
      user.value = null
      setCsrfToken('')
      try {
        const providers = await api.providers()
        googleAuthEnabled.value = providers.google_auth_enabled
      } catch {
        googleAuthEnabled.value = false
      }
    } finally {
      initialized.value = true
    }
  }

  async function signup(payload: { name: string; email: string; password: string }) {
    const resp = await api.signup(payload)
    user.value = resp.user
    googleAuthEnabled.value = resp.google_auth_enabled
    setCsrfToken(resp.csrf_token)
    initialized.value = true
    return resp.user
  }

  async function login(payload: { email: string; password: string }) {
    const resp = await api.login(payload)
    user.value = resp.user
    googleAuthEnabled.value = resp.google_auth_enabled
    setCsrfToken(resp.csrf_token)
    initialized.value = true
    return resp.user
  }

  async function logout() {
    try {
      await api.logout()
    } finally {
      user.value = null
      setCsrfToken('')
    }
  }

  return {
    user,
    googleAuthEnabled,
    initialized,
    isAuthenticated,
    init,
    signup,
    login,
    logout,
  }
})
