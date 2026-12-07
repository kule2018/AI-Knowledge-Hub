import { defineStore } from 'pinia'
import { ref } from 'vue'
import { knowledgeApi } from '../api'
import type { KnowledgeBase } from '../types'

export const useKnowledgeStore = defineStore('knowledge', () => {
  const bases = ref<KnowledgeBase[]>([])
  const currentBaseId = ref<number | null>(null)

  async function loadBases() {
    bases.value = await knowledgeApi.bases()
    if (!currentBaseId.value && bases.value.length) {
      const saved = Number(localStorage.getItem('kh_base'))
      currentBaseId.value = bases.value.some((b) => b.id === saved)
        ? saved
        : bases.value[0].id
    }
    return bases.value
  }

  function setBase(id: number | null) {
    currentBaseId.value = id
    if (id) localStorage.setItem('kh_base', String(id))
    else localStorage.removeItem('kh_base')
  }

  function currentName() {
    return bases.value.find((b) => b.id === currentBaseId.value)?.name || '全部知识库'
  }

  return { bases, currentBaseId, loadBases, setBase, currentName }
})
