<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ChevronLeft, ChevronRight, GitCompareArrows, Play } from 'lucide-vue-next'
import UiBadge from '@/components/ui/UiBadge.vue'
import UiButton from '@/components/ui/UiButton.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiEmptyState from '@/components/ui/UiEmptyState.vue'
import UiSkeleton from '@/components/ui/UiSkeleton.vue'
import { api } from '@/lib/api'
import type { PaginatedRuns } from '@/types/api'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const data = ref<PaginatedRuns | null>(null)
const page = ref(1)
const compareIds = ref<string[]>([])

function formatDate(iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime())
    ? '—'
    : new Intl.DateTimeFormat('en-US', {
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      }).format(d)
}

async function load(targetPage = page.value) {
  loading.value = true
  error.value = ''
  page.value = targetPage
  try {
    data.value = await api.listRuns({ page: page.value, page_size: 15 })
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Unable to load runs.'
  } finally {
    loading.value = false
  }
}

function toggleCompare(id: string) {
  if (compareIds.value.includes(id)) {
    compareIds.value = compareIds.value.filter((x) => x !== id)
  } else if (compareIds.value.length < 2) {
    compareIds.value = [...compareIds.value, id]
  } else {
    compareIds.value = [compareIds.value[1], id]
  }
}

function goCompare() {
  if (compareIds.value.length !== 2) return
  router.push(`/app/runs/compare?base=${compareIds.value[0]}&target=${compareIds.value[1]}`)
}

onMounted(() => load(1))
</script>

<template>
  <div class="space-y-5">
    <header class="flex flex-wrap items-start justify-between gap-4 border-b border-[#E4E4E7] pb-5">
      <div>
        <h1 class="text-2xl font-semibold tracking-tight text-[#18181B]">Runs</h1>
        <p class="mt-1 text-sm text-[#62626B]">
          Select any two runs to compare before-fix and after-fix results side by side.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <UiButton
          v-if="compareIds.length === 2"
          variant="secondary"
          size="sm"
          @click="goCompare"
        >
          <GitCompareArrows class="h-3.5 w-3.5" aria-hidden="true" />
          <span>Compare selected (2)</span>
        </UiButton>
        <router-link to="/app/runs/new">
          <UiButton variant="primary" size="sm">
            <Play class="h-3.5 w-3.5" aria-hidden="true" />
            <span>Run chaos</span>
          </UiButton>
        </router-link>
      </div>
    </header>

    <UiCard v-if="loading">
      <UiSkeleton :lines="4" />
    </UiCard>

    <UiCard v-else-if="error">
      <p class="text-sm text-[#D92D20]" role="alert">{{ error }}</p>
    </UiCard>

    <UiEmptyState
      v-else-if="!data || data.items.length === 0"
      title="No runs yet"
      description="Start a chaos run against your Demo shop or verified project."
    >
      <router-link to="/app/runs/new">
        <UiButton variant="primary" size="sm">Run chaos</UiButton>
      </router-link>
    </UiEmptyState>

    <UiCard v-else padding="none">
      <div class="overflow-x-auto">
        <table class="w-full min-w-[560px] text-left text-sm">
          <thead class="border-b border-[#E4E4E7] bg-[#FAFAF9] text-xs font-medium text-[#62626B]">
            <tr>
              <th class="w-10 px-4 py-2.5">Pick</th>
              <th class="px-4 py-2.5">Project</th>
              <th class="px-4 py-2.5">Score</th>
              <th class="px-4 py-2.5">Status</th>
              <th class="px-4 py-2.5">Started</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[#E4E4E7]">
            <tr v-for="run in data.items" :key="run.id" class="hover:bg-[#FAFAF9]">
              <td class="px-4 py-3">
                <input
                  type="checkbox"
                  class="h-4 w-4 accent-[#2F54EB]"
                  :aria-label="`Select run ${run.id} for comparison`"
                  :checked="compareIds.includes(run.id)"
                  @change="toggleCompare(run.id)"
                />
              </td>
              <td class="px-4 py-3 font-medium">
                <router-link
                  :to="`/app/runs/${run.id}`"
                  class="text-[#18181B] hover:text-[#2F54EB] hover:underline"
                >
                  {{ run.project_name }}
                </router-link>
                <span v-if="run.mode_snapshot" class="ml-1.5 text-xs font-normal text-[#62626B]">
                  ({{ run.mode_snapshot }})
                </span>
              </td>
              <td class="px-4 py-3 font-semibold tabular-nums text-[#18181B]">
                {{ run.score !== null ? `${run.score}/100` : '—' }}
              </td>
              <td class="px-4 py-3">
                <UiBadge
                  :variant="
                    run.status === 'running'
                      ? 'cobalt'
                      : run.status === 'completed'
                        ? run.score === 100
                          ? 'pass'
                          : 'fail'
                        : 'neutral'
                  "
                >
                  {{ run.status === 'completed' ? `${run.passed_count}/${run.total_count} passed` : run.status }}
                </UiBadge>
              </td>
              <td class="px-4 py-3 text-xs text-[#62626B] tabular-nums">
                {{ formatDate(run.started_at) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="flex flex-wrap items-center justify-between gap-3 border-t border-[#E4E4E7] px-4 py-3 text-xs text-[#62626B]">
        <span class="tabular-nums">
          Page {{ data.page }} of {{ data.total_pages }} · {{ data.total }} runs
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
    </UiCard>
  </div>
</template>
