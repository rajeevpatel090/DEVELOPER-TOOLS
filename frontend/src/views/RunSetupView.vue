<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowLeft, Play } from 'lucide-vue-next'
import UiButton from '@/components/ui/UiButton.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiSkeleton from '@/components/ui/UiSkeleton.vue'
import { useToast } from '@/composables/useToast'
import { api } from '@/lib/api'
import type { Project, ScenarioInfo } from '@/types/api'

const router = useRouter()
const toast = useToast()

const loading = ref(true)
const error = ref('')
const projects = ref<Project[]>([])
const scenarios = ref<ScenarioInfo[]>([])
const selectedProjectId = ref('')
const selectedKeys = ref<string[]>([])
const submitting = ref(false)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [projResp, scenResp] = await Promise.all([
      api.listProjects({ page: 1, page_size: 100 }),
      api.scenarios(),
    ])
    projects.value = projResp.items
    scenarios.value = scenResp
    selectedProjectId.value = projResp.items[0]?.id ?? ''
    selectedKeys.value = scenResp.map((s) => s.key)
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Unable to load run setup.'
  } finally {
    loading.value = false
  }
}

function toggleKey(key: string) {
  if (selectedKeys.value.includes(key)) {
    selectedKeys.value = selectedKeys.value.filter((k) => k !== key)
  } else {
    selectedKeys.value = [...selectedKeys.value, key]
  }
}

async function handleRunChaos() {
  if (!selectedProjectId.value || selectedKeys.value.length === 0) return
  submitting.value = true
  try {
    const run = await api.startRun(selectedProjectId.value, selectedKeys.value)
    await router.push(`/app/runs/${run.id}`)
  } catch (err) {
    toast.push({
      variant: 'fail',
      title: 'Could not start run',
      description: err instanceof Error ? err.message : 'Request failed.',
    })
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="max-w-2xl space-y-6">
    <div>
      <router-link
        to="/app/runs"
        class="inline-flex items-center gap-1.5 text-xs font-medium text-[#62626B] hover:text-[#18181B]"
      >
        <ArrowLeft class="h-3.5 w-3.5" aria-hidden="true" />
        <span>Back to runs</span>
      </router-link>
      <h1 class="mt-3 text-2xl font-semibold tracking-tight text-[#18181B]">Run chaos</h1>
      <p class="mt-1 text-sm text-[#62626B]">
        Select a verified project (or the built-in Demo shop) and the Stripe scenarios to run.
      </p>
    </div>

    <UiCard v-if="loading">
      <UiSkeleton :lines="4" />
    </UiCard>

    <UiCard v-else-if="error">
      <p class="text-sm text-[#D92D20]" role="alert">{{ error }}</p>
    </UiCard>

    <UiCard v-else padding="lg">
      <form class="space-y-5" @submit.prevent="handleRunChaos">
        <div class="space-y-1.5">
          <label for="chaos-project" class="block text-[13px] font-medium text-[#18181B]">
            Project
          </label>
          <select
            id="chaos-project"
            v-model="selectedProjectId"
            required
            class="w-full rounded-[6px] border border-[#E4E4E7] bg-white px-3 py-2 text-sm text-[#18181B] focus:border-[#2F54EB] focus:outline-none focus:ring-2 focus:ring-[#EEF2FF]"
          >
            <option v-for="p in projects" :key="p.id" :value="p.id">
              {{ p.name }} — {{ p.is_demo ? 'Built-in demo' : p.is_domain_verified ? 'Verified' : 'Unverified domain' }}
            </option>
          </select>
        </div>

        <div class="space-y-2">
          <div class="flex items-center justify-between text-[13px]">
            <span class="font-medium text-[#18181B]">
              Scenarios ({{ selectedKeys.length }}/{{ scenarios.length }})
            </span>
            <button
              type="button"
              class="text-xs font-medium text-[#2F54EB] hover:underline"
              @click="selectedKeys = scenarios.map((s) => s.key)"
            >
              Select all
            </button>
          </div>

          <label
            v-for="s in scenarios"
            :key="s.key"
            class="flex cursor-pointer items-start gap-2.5 rounded-[6px] border p-3 text-left transition-colors"
            :class="
              selectedKeys.includes(s.key)
                ? 'border-[#2F54EB] bg-[#EEF2FF]/60'
                : 'border-[#E4E4E7] bg-white hover:bg-[#FAFAF9]'
            "
          >
            <input
              type="checkbox"
              class="mt-0.5 h-4 w-4 shrink-0 accent-[#2F54EB]"
              :checked="selectedKeys.includes(s.key)"
              @change="toggleKey(s.key)"
            />
            <span class="min-w-0">
              <span class="block text-sm font-medium text-[#18181B]">{{ s.title }}</span>
              <span class="mt-0.5 block text-xs text-[#62626B]">{{ s.pass_rule }}</span>
            </span>
          </label>
        </div>

        <div class="flex justify-end border-t border-[#E4E4E7] pt-4">
          <UiButton
            type="submit"
            variant="primary"
            :loading="submitting"
            :disabled="!selectedProjectId || selectedKeys.length === 0"
          >
            <Play class="h-4 w-4" aria-hidden="true" />
            <span>Run chaos</span>
          </UiButton>
        </div>
      </form>
    </UiCard>
  </div>
</template>
