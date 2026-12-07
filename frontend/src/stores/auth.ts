import { defineStore } from 'pinia'
import { ref } from 'vue'
import { authApi } from '../api'
import type { User } from '../types'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('kh_token') || '')
  const user = ref<User | null>(null)

  function persist(value: string) {
    token.value = value
    if (value) localStorage.setItem('kh_token', value)
    else localStorage.removeItem('kh_token')
  }

  async function login(email: string, password: string) {
    const result = await authApi.login(email, password)
    persist(result.access_token)
    user.value = result.user
    return result
  }

  async function register(email: string, password: string, displayName?: string) {
    const result = await authApi.register(email, password, displayName)
    persist(result.access_token)
    user.value = result.user
    return result
  }

  async function fetchMe() {
    if (!token.value) return null
    try {
      user.value = await authApi.me()
    } catch {
      persist('')
      user.value = null
    }
    return user.value
  }

  function logout() {
    persist('')
    user.value = null
  }

  return { token, user, login, register, fetchMe, logout }
})
