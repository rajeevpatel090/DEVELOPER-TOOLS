<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  Check,
  ChevronLeft,
  ChevronRight,
  Copy,
  KeyRound,
  Pencil,
  PlugZap,
  Plus,
  Search,
  ShieldCheck,
  Trash2,
} from 'lucide-vue-next'
import UiBadge from '@/components/ui/UiBadge.vue'
import UiButton from '@/components/ui/UiButton.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiEmptyState from '@/components/ui/UiEmptyState.vue'
import UiInput from '@/components/ui/UiInput.vue'
import UiModal from '@/components/ui/UiModal.vue'
import UiSkeleton from '@/components/ui/UiSkeleton.vue'
import { useToast } from '@/composables/useToast'
import { api } from '@/lib/api'
import type { PaginatedProjects, Project } from '@/types/api'

const toast = useToast()
const loading = ref(true)
const error = ref('')
const data = ref<PaginatedProjects | null>(null)
const page = ref(1)
const search = ref('')
let searchTimer: number | undefined

const verifyModalOpen = ref(false)
const activeProject = ref<Project | null>(null)
const verifying = ref(false)
const copied = ref(false)

const editModalOpen = ref(false)
const editing = ref<Project | null>(null)
const editForm = ref({
  name: '',
  webhook_url: '',
  check_url: '',
  check_token: '',
  webhook_secret: '',
})
const editError = ref('')
const savingEdit = ref(false)
const testingId = ref<string | null>(null)

async function load(targetPage = page.value) {
  loading.value = true
  error.value = ''
  page.value = targetPage
  try {
    data.value = await api.listProjects({
      page: page.value,
      page_size: 12,
      q: search.value,
    })
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Unable to load projects.'
  } finally {
    loading.value = false
  }
}

function onSearch() {
  window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => load(1), 220)
}

function openVerify(project: Project) {
  activeProject.value = project
  verifyModalOpen.value = true
}

async function copyToken(token: string) {
  try {
    await navigator.clipboard.writeText(token)
    copied.value = true
    window.setTimeout(() => {
      copied.value = false
    }, 1500)
  } catch {
    // Ignore clipboard failure.
  }
}

async function runVerify() {
  if (!activeProject.value) return
  verifying.value = true
  try {
    const res = await api.verifyDomain(activeProject.value.id)
    activeProject.value = res.project
    toast.push({
      variant: res.verified ? 'pass' : 'fail',
      title: res.verified ? 'Domain verified' : 'Verification failed',
      description: res.message,
    })
    await load(page.value)
  } catch (err) {
    toast.push({
      variant: 'fail',
      title: 'Verification error',
      description: err instanceof Error ? err.message : 'Unable to verify domain.',
    })
  } finally {
    verifying.value = false
  }
}

async function runConnectionTest(project: Project) {
  testingId.value = project.id
  try {
    const res = await api.testConnection(project.id)
    toast.push({
      variant: res.contract_valid ? 'pass' : 'fail',
      title: res.contract_valid ? 'Connection valid' : 'Check URL failed',
      description: `${res.message} (${res.latency_ms} ms)`,
    })
  } catch (err) {
    toast.push({
      variant: 'fail',
      title: 'Connection test failed',
      description: err instanceof Error ? err.message : 'Request failed.',
    })
  } finally {
    testingId.value = null
  }
}

function openEdit(project: Project) {
  editing.value = project
  editError.value = ''
  editForm.value = {
    name: project.name,
    webhook_url: project.webhook_url,
    check_url: project.check_url,
    check_token: '',
    webhook_secret: '',
  }
  editModalOpen.value = true
}

async function saveEdit() {
  if (!editing.value) return
  savingEdit.value = true
  editError.value = ''
  try {
    const payload: Record<string, string> = {
      name: editForm.value.name.trim(),
      webhook_url: editForm.value.webhook_url.trim(),
      check_url: editForm.value.check_url.trim(),
    }
    if (editForm.value.check_token.trim()) {
      payload.check_token = editForm.value.check_token.trim()
    }
    if (editForm.value.webhook_secret.trim()) {
      payload.webhook_secret = editForm.value.webhook_secret.trim()
    }
    await api.updateProject(editing.value.id, payload)
    editModalOpen.value = false
    toast.push({ variant: 'pass', title: 'Project updated' })
    await load(page.value)
  } catch (err) {
    editError.value = err instanceof Error ? err.message : 'Unable to save project.'
  } finally {
    savingEdit.value = false
  }
}

async function removeProject(project: Project) {
  if (!window.confirm(`Delete project "${project.name}"?`)) return
  try {
    await api.deleteProject(project.id)
    toast.push({ variant: 'neutral', title: 'Project deleted' })
    await load(page.value)
  } catch (err) {
    toast.push({
      variant: 'fail',
      title: 'Could not delete project',
      description: err instanceof Error ? err.message : 'Delete failed.',
    })
  }
}

onMounted(() => load(1))
</script>

<template>
  <div class="space-y-5">
    <header class="flex flex-wrap items-start justify-between gap-4 border-b border-[#E4E4E7] pb-5">
      <div>
        <h1 class="text-2xl font-semibold tracking-tight text-[#18181B]">Projects</h1>
        <p class="mt-1 text-sm text-[#62626B]">
          Stripe test webhook secrets are encrypted at rest and never returned in full.
        </p>
      </div>
      <router-link to="/app/projects/new">
        <UiButton variant="primary">
          <Plus class="h-4 w-4" aria-hidden="true" />
          <span>New project</span>
        </UiButton>
      </router-link>
    </header>

    <div class="relative max-w-sm">
      <Search
        class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#62626B]"
        aria-hidden="true"
      />
      <input
        v-model="search"
        type="search"
        placeholder="Search by name, domain, or URL"
        class="w-full rounded-[6px] border border-[#E4E4E7] bg-white py-2 pl-9 pr-3 text-sm text-[#18181B] focus:border-[#2F54EB] focus:outline-none focus:ring-2 focus:ring-[#EEF2FF]"
        aria-label="Search projects"
        @input="onSearch"
      />
    </div>

    <UiCard v-if="loading">
      <UiSkeleton :lines="4" />
    </UiCard>

    <UiCard v-else-if="error">
      <p class="text-sm text-[#D92D20]" role="alert">{{ error }}</p>
      <div class="mt-3">
        <UiButton variant="secondary" size="sm" @click="load(page)">Try again</UiButton>
      </div>
    </UiCard>

    <UiEmptyState
      v-else-if="!data || data.items.length === 0"
      title="No projects found"
      description="Create your first project to verify domain ownership and test your check endpoint contract."
    >
      <router-link to="/app/projects/new">
        <UiButton variant="primary" size="sm">
          <Plus class="h-3.5 w-3.5" aria-hidden="true" />
          <span>New project</span>
        </UiButton>
      </router-link>
    </UiEmptyState>

    <div v-else class="space-y-3">
      <UiCard v-for="project in data.items" :key="project.id" padding="md">
        <div class="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div class="min-w-0 flex-1 space-y-2">
            <div class="flex flex-wrap items-center gap-2">
              <h2 class="text-base font-semibold text-[#18181B]">{{ project.name }}</h2>
              <UiBadge :variant="project.is_domain_verified ? 'pass' : 'neutral'">
                {{ project.is_domain_verified ? 'Domain verified' : 'Unverified domain' }}
              </UiBadge>
            </div>

            <div class="space-y-1 text-xs text-[#62626B]">
              <div class="flex flex-wrap items-center gap-1.5">
                <span class="font-medium text-[#18181B]">Webhook:</span>
                <code class="break-all rounded-[4px] bg-[#F4F4F5] px-1.5 py-0.5 text-[#18181B]">
                  {{ project.webhook_url }}
                </code>
              </div>
              <div class="flex flex-wrap items-center gap-1.5">
                <span class="font-medium text-[#18181B]">Check URL:</span>
                <code class="break-all rounded-[4px] bg-[#F4F4F5] px-1.5 py-0.5 text-[#18181B]">
                  {{ project.check_url }}
                </code>
              </div>
              <div class="flex flex-wrap items-center gap-3 pt-0.5">
                <span class="inline-flex items-center gap-1">
                  <KeyRound class="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Secret <code>{{ project.webhook_secret_preview }}</code></span>
                </span>
                <span>Check token <code>{{ project.check_token_preview }}</code></span>
              </div>
            </div>
          </div>

          <div class="flex shrink-0 flex-wrap items-center gap-2">
            <UiButton
              variant="secondary"
              size="sm"
              @click="openVerify(project)"
            >
              <ShieldCheck class="h-3.5 w-3.5" aria-hidden="true" />
              <span>{{ project.is_domain_verified ? 'Verified' : 'Verify domain' }}</span>
            </UiButton>
            <UiButton
              variant="secondary"
              size="sm"
              :loading="testingId === project.id"
              @click="runConnectionTest(project)"
            >
              <PlugZap class="h-3.5 w-3.5" aria-hidden="true" />
              <span>Test connection</span>
            </UiButton>
            <UiButton variant="secondary" size="sm" @click="openEdit(project)">
              <Pencil class="h-3.5 w-3.5" aria-hidden="true" />
              <span>Edit</span>
            </UiButton>
            <UiButton
              variant="danger"
              size="sm"
              aria-label="Delete project"
              @click="removeProject(project)"
            >
              <Trash2 class="h-3.5 w-3.5" aria-hidden="true" />
            </UiButton>
          </div>
        </div>
      </UiCard>

      <div
        v-if="data.total > 0"
        class="flex flex-wrap items-center justify-between gap-3 pt-2 text-xs text-[#62626B]"
      >
        <span class="tabular-nums">
          Page {{ data.page }} of {{ data.total_pages }} · {{ data.total }} projects
        </span>
        <div class="flex items-center gap-1.5">
          <UiButton variant="secondary" size="sm" :disabled="page <= 1" @click="load(page - 1)">
            <ChevronLeft class="h-3.5 w-3.5" aria-hidden="true" />
            <span>Previous</span>
          </UiButton>
          <UiButton
            variant="secondary"
            size="sm"
            :disabled="page >= data.total_pages"
            @click="load(page + 1)"
          >
            <span>Next</span>
            <ChevronRight class="h-3.5 w-3.5" aria-hidden="true" />
          </UiButton>
        </div>
      </div>
    </div>

    <!-- Verify domain modal -->
    <UiModal
      :open="verifyModalOpen"
      title="Verify domain ownership"
      description="Host the exact verification token below on your target domain before running tests."
      @close="verifyModalOpen = false"
    >
      <div v-if="activeProject" class="space-y-4">
        <div class="text-xs text-[#62626B]">
          <p class="font-medium text-[#18181B]">1. Upload this file:</p>
          <code class="mt-1 block break-all rounded-[6px] border border-[#E4E4E7] bg-[#FAFAF9] px-3 py-2 text-[#18181B]">
            https://{{ activeProject.domain }}{{ activeProject.verification_path }}
          </code>
        </div>
        <div class="text-xs text-[#62626B]">
          <div class="flex items-center justify-between">
            <p class="font-medium text-[#18181B]">2. File contents:</p>
            <button
              type="button"
              class="inline-flex items-center gap-1 font-medium text-[#2F54EB] hover:underline"
              @click="copyToken(activeProject.verification_token)"
            >
              <Check v-if="copied" class="h-3.5 w-3.5 text-[#12A150]" aria-hidden="true" />
              <Copy v-else class="h-3.5 w-3.5" aria-hidden="true" />
              <span>{{ copied ? 'Copied' : 'Copy token' }}</span>
            </button>
          </div>
          <code class="mt-1 block break-all rounded-[6px] border border-[#E4E4E7] bg-[#FAFAF9] px-3 py-2 text-[#18181B]">
            {{ activeProject.verification_token }}
          </code>
        </div>
      </div>
      <template #footer>
        <UiButton variant="secondary" size="sm" @click="verifyModalOpen = false">Close</UiButton>
        <UiButton variant="primary" size="sm" :loading="verifying" @click="runVerify">
          Check domain now
        </UiButton>
      </template>
    </UiModal>

    <!-- Edit project modal -->
    <UiModal
      :open="editModalOpen"
      title="Edit project"
      description="Leave secret fields blank to keep existing encrypted values."
      @close="editModalOpen = false"
    >
      <form class="space-y-4" @submit.prevent="saveEdit">
        <div
          v-if="editError"
          class="rounded-[6px] border border-[#F6C8C4] bg-[#FEF3F2] px-3 py-2 text-sm text-[#D92D20]"
          role="alert"
        >
          {{ editError }}
        </div>
        <UiInput v-model="editForm.name" label="Project name" required />
        <UiInput v-model="editForm.webhook_url" label="Webhook URL" required />
        <UiInput v-model="editForm.check_url" label="Check URL" required />
        <UiInput
          v-model="editForm.check_token"
          type="password"
          label="New check token (optional)"
          placeholder="Leave blank to keep existing"
        />
        <UiInput
          v-model="editForm.webhook_secret"
          type="password"
          label="New Stripe test webhook secret (optional)"
          placeholder="whsec_... (leave blank to keep existing)"
        />
        <div class="flex justify-end gap-2 pt-2">
          <UiButton variant="secondary" size="sm" @click="editModalOpen = false">Cancel</UiButton>
          <UiButton type="submit" variant="primary" size="sm" :loading="savingEdit">
            Save changes
          </UiButton>
        </div>
      </form>
    </UiModal>
  </div>
</template>
