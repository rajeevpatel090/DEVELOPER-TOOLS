<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, Play, Plus, Zap } from 'lucide-vue-next'
import UiBadge from '@/components/ui/UiBadge.vue'
import UiButton from '@/components/ui/UiButton.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiEmptyState from '@/components/ui/UiEmptyState.vue'
import UiSkeleton from '@/components/ui/UiSkeleton.vue'
import { useToast } from '@/composables/useToast'
import { api } from '@/lib/api'
import { useAuthStore } from '@/stores/auth'
import type { DashboardData } from '@/types/api'

const auth = useAuthStore()
const router = useRouter()
const toast = useToast()

const loading = ref(true)
const error = ref('')
const data = ref<DashboardData | null>(null)
const startingDemo = ref(false)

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

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await api.dashboard()
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Unable to load dashboard.'
  } finally {
    loading.value = false
  }
}

async function startDemoNow() {
  if (!data.value) return
  startingDemo.value = true
  try {
    const run = await api.startRun(data.value.demo_project_id)
    await router.push(`/app/runs/${run.id}`)
  } catch (err) {
    toast.push({
      variant: 'fail',
      title: 'Could not start demo run',
      description: err instanceof Error ? err.message : 'Try again.',
    })
  } finally {
    startingDemo.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-6">
    <header class="flex flex-wrap items-start justify-between gap-4 border-b border-[#E4E4E7] pb-5">
      <div>
        <h1 class="text-2xl font-semibold tracking-tight text-[#18181B]">
          Dashboard
        </h1>
        <p class="mt-1 text-sm text-[#62626B]">
          Welcome, {{ auth.user?.name }}. Track webhook resilience scores and run chaos tests.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <router-link to="/app/projects/new">
          <UiButton variant="secondary" size="sm">
            <Plus class="h-3.5 w-3.5" aria-hidden="true" />
            <span>New project</span>
          </UiButton>
        </router-link>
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
      <div class="mt-3">
        <UiButton variant="secondary" size="sm" @click="load">Try again</UiButton>
      </div>
    </UiCard>

    <template v-else-if="data">
      <section class="grid grid-cols-2 gap-px overflow-hidden rounded-[6px] border border-[#E4E4E7] bg-[#E4E4E7] sm:grid-cols-4">
        <div class="bg-white p-4">
          <p class="text-xs text-[#62626B]">Total runs</p>
          <p class="mt-1 text-2xl font-semibold text-[#18181B] tabular-nums">
            {{ data.total_runs }}
          </p>
        </div>
        <div class="bg-white p-4">
          <p class="text-xs text-[#62626B]">Projects</p>
          <p class="mt-1 text-2xl font-semibold text-[#18181B] tabular-nums">
            {{ data.projects_count }}
          </p>
        </div>
        <div class="bg-white p-4">
          <p class="text-xs text-[#62626B]">Verified domains</p>
          <p class="mt-1 text-2xl font-semibold text-[#18181B] tabular-nums">
            {{ data.verified_count }}
          </p>
        </div>
        <div class="bg-white p-4">
          <p class="text-xs text-[#62626B]">Plan</p>
          <p class="mt-1 text-2xl font-semibold text-[#18181B]">
            {{ data.plan === 'pro' ? 'Pro' : 'Free' }}
          </p>
        </div>
      </section>

      <UiEmptyState
        v-if="data.total_runs === 0"
        :icon="Zap"
        title="Run your first demo chaos test"
        description="Your ready Demo shop project is already set up in buggy mode. Launch all 5 Stripe delivery failure scenarios and see a live failing report in seconds."
      >
        <UiButton variant="primary" size="sm" :loading="startingDemo" @click="startDemoNow">
          <Play class="h-3.5 w-3.5" aria-hidden="true" />
          <span>Start demo run</span>
        </UiButton>
        <router-link to="/app/projects/new">
          <UiButton variant="secondary" size="sm">Connect my app</UiButton>
        </router-link>
      </UiEmptyState>

      <div v-else class="grid gap-6 lg:grid-cols-3">
        <!-- Score trend chart (pure HTML/CSS) -->
        <UiCard class="lg:col-span-1">
          <template #header>
            <h2 class="text-sm font-semibold text-[#18181B]">Score trend</h2>
          </template>
          <div v-if="data.score_trend.length === 0" class="text-sm text-[#62626B]">
            Complete a run to plot scores.
          </div>
          <div v-else class="flex h-40 items-end gap-2 pt-4">
            <router-link
              v-for="pt in data.score_trend"
              :key="pt.run_id"
              :to="`/app/runs/${pt.run_id}`"
              class="group flex h-full flex-1 flex-col items-center justify-end gap-1"
              :title="`${pt.score}/100 (${formatDate(pt.created_at)})`"
            >
              <span class="text-[10px] text-[#62626B] tabular-nums">{{ pt.score }}</span>
              <div
                class="w-full min-h-[4px] rounded-t-[4px] transition-opacity group-hover:opacity-80"
                :class="pt.score === 100 ? 'bg-[#12A150]' : pt.score < 60 ? 'bg-[#D92D20]' : 'bg-[#2F54EB]'"
                :style="{ height: `${Math.max(4, pt.score)}%` }"
              />
            </router-link>
          </div>
        </UiCard>

        <!-- Recent runs -->
        <UiCard class="lg:col-span-2" padding="none">
          <template #header>
            <div class="flex items-center justify-between">
              <h2 class="text-sm font-semibold text-[#18181B]">Recent runs</h2>
              <router-link
                to="/app/runs"
                class="inline-flex items-center gap-1 text-xs font-medium text-[#2F54EB] hover:underline"
              >
                <span>View all</span>
                <ArrowRight class="h-3.5 w-3.5" aria-hidden="true" />
              </router-link>
            </div>
          </template>

          <div class="overflow-x-auto">
            <table class="w-full min-w-[440px] text-left text-sm">
              <thead class="border-b border-[#E4E4E7] bg-[#FAFAF9] text-xs font-medium text-[#62626B]">
                <tr>
                  <th class="px-4 py-2.5">Project</th>
                  <th class="px-4 py-2.5">Score</th>
                  <th class="px-4 py-2.5">Status</th>
                  <th class="px-4 py-2.5">Started</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[#E4E4E7]">
                <tr v-for="run in data.recent_runs" :key="run.id" class="hover:bg-[#FAFAF9]">
                  <td class="px-4 py-3 font-medium">
                    <router-link
                      :to="`/app/runs/${run.id}`"
                      class="text-[#18181B] hover:text-[#2F54EB] hover:underline"
                    >
                      {{ run.project_name }}
                      <span v-if="run.mode_snapshot" class="text-xs font-normal text-[#62626B]">
                        ({{ run.mode_snapshot }})
                      </span>
                    </router-link>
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
        </UiCard>
      </div>
    </template>
  </div>
</template>
