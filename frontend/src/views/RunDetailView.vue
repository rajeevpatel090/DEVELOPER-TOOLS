<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft,
  Check,
  CheckCircle2,
  Copy,
  GitCompareArrows,
  Share2,
  XCircle,
} from 'lucide-vue-next'
import UiBadge from '@/components/ui/UiBadge.vue'
import UiButton from '@/components/ui/UiButton.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiModal from '@/components/ui/UiModal.vue'
import UiSkeleton from '@/components/ui/UiSkeleton.vue'
import { useToast } from '@/composables/useToast'
import { api } from '@/lib/api'
import type { RunDelivery, RunDetail } from '@/types/api'

const route = useRoute()
const router = useRouter()
const toast = useToast()

const runId = computed(() => String(route.params.id))
const loading = ref(true)
const error = ref('')
const run = ref<RunDetail | null>(null)
const transportMode = ref<'sse' | 'polling' | 'idle'>('idle')
const selectedDelivery = ref<RunDelivery | null>(null)
const copiedKey = ref<string | null>(null)
const shareModalOpen = ref(false)
const updatingShare = ref(false)

let eventSource: EventSource | null = null
let pollTimer: number | undefined

const shareFullUrl = computed(() => {
  if (!run.value?.share_token || typeof window === 'undefined') return ''
  return `${window.location.origin}/share/${run.value.share_token}`
})

function pretty(raw: string | Record<string, unknown>): string {
  if (typeof raw !== 'string') return JSON.stringify(raw, null, 2)
  try {
    return JSON.stringify(JSON.parse(raw), null, 2)
  } catch {
    return raw
  }
}

function stopLive() {
  if (eventSource) {
    eventSource.close()
    eventSource = null
  }
  if (pollTimer !== undefined) {
    window.clearInterval(pollTimer)
    pollTimer = undefined
  }
  transportMode.value = 'idle'
}

function startPollingFallback() {
  if (pollTimer !== undefined) return
  transportMode.value = 'polling'
  pollTimer = window.setInterval(async () => {
    try {
      const next = await api.getRun(runId.value)
      run.value = next
      if (next.status !== 'running') {
        stopLive()
      }
    } catch {
      stopLive()
    }
  }, 800)
}

function startLiveStream() {
  stopLive()
  if (typeof EventSource === 'undefined') {
    startPollingFallback()
    return
  }
  transportMode.value = 'sse'
  eventSource = new EventSource(`/api/runs/${encodeURIComponent(runId.value)}/stream`, {
    withCredentials: true,
  })
  eventSource.addEventListener('snapshot', (event) => {
    try {
      run.value = JSON.parse((event as MessageEvent).data) as RunDetail
    } catch {
      // Ignore malformed chunk.
    }
  })
  eventSource.addEventListener('complete', (event) => {
    try {
      run.value = JSON.parse((event as MessageEvent).data) as RunDetail
    } catch {
      // Ignore malformed chunk.
    }
    stopLive()
  })
  eventSource.onerror = () => {
    if (eventSource) {
      eventSource.close()
      eventSource = null
    }
    if (run.value?.status === 'running') {
      startPollingFallback()
    } else {
      transportMode.value = 'idle'
    }
  }
}

async function load() {
  stopLive()
  loading.value = true
  error.value = ''
  selectedDelivery.value = null
  try {
    run.value = await api.getRun(runId.value)
    if (run.value.status === 'running') {
      startLiveStream()
    }
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Unable to load run.'
  } finally {
    loading.value = false
  }
}

async function copyText(key: string, text: string) {
  try {
    await navigator.clipboard.writeText(text)
    copiedKey.value = key
    window.setTimeout(() => {
      if (copiedKey.value === key) copiedKey.value = null
    }, 1500)
  } catch {
    // Ignore clipboard failure.
  }
}

async function toggleShare(enabled: boolean) {
  if (!run.value) return
  updatingShare.value = true
  try {
    const res = await api.setShareEnabled(run.value.id, enabled)
    run.value.share_enabled = res.share_enabled
    run.value.share_token = res.share_token
    toast.push({
      variant: enabled ? 'pass' : 'neutral',
      title: enabled ? 'Share link enabled' : 'Share link turned off',
    })
  } catch (err) {
    toast.push({
      variant: 'fail',
      title: 'Could not update share link',
      description: err instanceof Error ? err.message : 'Request failed.',
    })
  } finally {
    updatingShare.value = false
  }
}

function isDuplicateFinding(scenarioKey: string): boolean {
  const f = run.value?.findings.find((item) => item.scenario_key === scenarioKey)
  return Boolean(f && !f.passed && f.orders_observed !== null && f.orders_observed > 1)
}

function deliveryRowFailed(d: RunDelivery): boolean {
  const finding = run.value?.findings.find((f) => f.scenario_key === d.scenario_key)
  if (!finding || finding.passed) return false
  if (d.scenario_key === 'duplicate_5' || d.scenario_key === 'parallel_10' || d.scenario_key === 'delayed_retry') {
    return d.attempt_index > 0
  }
  return true
}

function goCompare() {
  if (!run.value) return
  router.push(`/app/runs?pick=${run.value.id}`)
}

watch(runId, load)
onMounted(load)
onBeforeUnmount(stopLive)
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <router-link
        to="/app/runs"
        class="inline-flex items-center gap-1.5 text-xs font-medium text-[#62626B] hover:text-[#18181B]"
      >
        <ArrowLeft class="h-3.5 w-3.5" aria-hidden="true" />
        <span>Back to runs</span>
      </router-link>
      <UiBadge v-if="run?.status === 'running'" variant="cobalt">
        {{ transportMode === 'sse' ? 'Live SSE stream' : 'Live polling' }}
      </UiBadge>
    </div>

    <UiCard v-if="loading">
      <UiSkeleton :lines="5" />
    </UiCard>

    <UiCard v-else-if="error">
      <p class="text-sm text-[#D92D20]" role="alert">{{ error }}</p>
    </UiCard>

    <template v-else-if="run">
      <header class="flex flex-wrap items-start justify-between gap-4 border-b border-[#E4E4E7] pb-5">
        <div>
          <div class="flex flex-wrap items-center gap-2.5">
            <h1 class="text-2xl font-semibold tracking-tight text-[#18181B]">
              {{ run.project_name }}
            </h1>
            <UiBadge v-if="run.mode_snapshot" variant="neutral">
              {{ run.mode_snapshot }} mode
            </UiBadge>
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
          </div>
          <p class="mt-1.5 text-sm text-[#62626B]">
            Score = passed scenarios / total run × 100.
            <span v-if="run.project_is_demo">Demo runs never count toward monthly quota.</span>
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <UiButton variant="secondary" size="sm" @click="goCompare">
            <GitCompareArrows class="h-3.5 w-3.5" aria-hidden="true" />
            <span>Compare</span>
          </UiButton>
          <UiButton variant="secondary" size="sm" @click="shareModalOpen = true">
            <Share2 class="h-3.5 w-3.5" aria-hidden="true" />
            <span>{{ run.share_enabled ? 'Shared' : 'Share' }}</span>
          </UiButton>
        </div>
      </header>

      <!-- Score hero strip -->
      <section class="grid gap-4 sm:grid-cols-3">
        <UiCard>
          <p class="text-xs text-[#62626B]">Resilience score</p>
          <p
            class="mt-1 text-3xl font-semibold tabular-nums"
            :class="
              run.score === null
                ? 'text-[#18181B]'
                : run.score === 100
                  ? 'text-[#12A150]'
                  : 'text-[#D92D20]'
            "
          >
            {{ run.score !== null ? `${run.score}/100` : 'Running...' }}
          </p>
        </UiCard>
        <UiCard>
          <p class="text-xs text-[#62626B]">Scenarios passed</p>
          <p class="mt-1 text-3xl font-semibold text-[#18181B] tabular-nums">
            {{ run.passed_count }} / {{ run.total_count }}
          </p>
        </UiCard>
        <UiCard>
          <p class="text-xs text-[#62626B]">Captured deliveries</p>
          <p class="mt-1 text-3xl font-semibold text-[#18181B] tabular-nums">
            {{ run.deliveries.length }}
          </p>
        </UiCard>
      </section>

      <!-- Live event timeline -->
      <section class="space-y-3">
        <h2 class="text-sm font-semibold text-[#18181B]">
          Live event timeline (click any delivery to inspect payload & response)
        </h2>

        <div class="overflow-hidden rounded-[6px] border border-[#E4E4E7] bg-white">
          <div v-if="run.deliveries.length === 0" class="p-5 text-sm text-[#62626B]">
            Waiting for first webhook delivery...
          </div>
          <ol v-else class="divide-y divide-[#E4E4E7]">
            <li v-for="d in run.deliveries" :key="d.id">
              <button
                type="button"
                class="flex w-full flex-col gap-1.5 px-4 py-3 text-left transition-colors sm:flex-row sm:items-center sm:justify-between"
                :class="
                  deliveryRowFailed(d)
                    ? 'bg-[#FEF3F2]/80 hover:bg-[#FEF3F2]'
                    : selectedDelivery?.id === d.id
                      ? 'bg-[#EEF2FF]/70'
                      : 'hover:bg-[#FAFAF9]'
                "
                @click="selectedDelivery = d"
              >
                <div class="flex min-w-0 items-start gap-2.5">
                  <XCircle
                    v-if="deliveryRowFailed(d)"
                    class="mt-0.5 h-4 w-4 shrink-0 text-[#D92D20]"
                    aria-hidden="true"
                  />
                  <CheckCircle2
                    v-else
                    class="mt-0.5 h-4 w-4 shrink-0 text-[#12A150]"
                    aria-hidden="true"
                  />
                  <div class="min-w-0">
                    <div class="flex flex-wrap items-center gap-2 text-xs">
                      <span
                        class="font-medium"
                        :class="deliveryRowFailed(d) ? 'text-[#D92D20]' : 'text-[#18181B]'"
                      >
                        {{ d.label }}
                      </span>
                      <code class="rounded-[4px] bg-[#F4F4F5] px-1.5 py-0.5 text-[11px] text-[#62626B]">
                        {{ d.event_type }}
                      </code>
                      <UiBadge
                        v-if="isDuplicateFinding(d.scenario_key) && d.attempt_index > 0"
                        variant="fail"
                      >
                        Duplicate order
                      </UiBadge>
                    </div>
                  </div>
                </div>

                <div class="flex shrink-0 items-center gap-3 pl-6 text-xs tabular-nums sm:pl-0">
                  <span
                    class="font-medium"
                    :class="deliveryRowFailed(d) ? 'text-[#D92D20]' : 'text-[#18181B]'"
                  >
                    {{ d.response_status !== null ? `HTTP ${d.response_status}` : d.error || 'Error' }}
                  </span>
                  <span class="text-[#62626B]">
                    {{ d.latency_ms !== null ? `${d.latency_ms} ms` : '—' }}
                  </span>
                </div>
              </button>
            </li>
          </ol>
        </div>
      </section>

      <!-- Findings report with rule-based fix code -->
      <section class="space-y-3">
        <h2 class="text-sm font-semibold text-[#18181B]">Scenario report & suggested fixes</h2>

        <div class="space-y-3">
          <UiCard v-for="f in run.findings" :key="f.id" padding="md">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div class="flex flex-wrap items-center gap-2">
                  <h3 class="text-base font-semibold text-[#18181B]">{{ f.title }}</h3>
                  <UiBadge :variant="f.passed ? 'pass' : 'fail'">
                    {{ f.passed ? 'Passed' : 'Failed' }}
                  </UiBadge>
                </div>
                <p class="mt-1 text-xs text-[#62626B]">Pass rule: {{ f.pass_rule }}</p>
                <p class="mt-1.5 text-sm text-[#18181B]">{{ f.reason }}</p>
              </div>
              <div class="text-right text-xs text-[#62626B] tabular-nums">
                <p v-if="f.orders_observed !== null">Orders: {{ f.orders_observed }}</p>
                <p v-if="f.status_observed">Status: {{ f.status_observed }}</p>
                <p>{{ f.duration_ms }} ms</p>
              </div>
            </div>

            <div v-if="!f.passed && f.suggested_fix_code" class="mt-4 space-y-2 border-t border-[#E4E4E7] pt-3">
              <div class="flex items-center justify-between gap-2">
                <span class="text-xs font-medium text-[#18181B]">Suggested fix (rule-based)</span>
                <button
                  type="button"
                  class="inline-flex items-center gap-1 text-xs font-medium text-[#2F54EB] hover:underline"
                  @click="copyText(f.id, f.suggested_fix_code)"
                >
                  <Check v-if="copiedKey === f.id" class="h-3.5 w-3.5 text-[#12A150]" aria-hidden="true" />
                  <Copy v-else class="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{{ copiedKey === f.id ? 'Copied' : 'Copy code' }}</span>
                </button>
              </div>
              <pre class="overflow-x-auto rounded-[6px] border border-[#E4E4E7] bg-[#FAFAF9] p-3 text-xs leading-relaxed text-[#18181B]"><code>{{ f.suggested_fix_code }}</code></pre>
            </div>
          </UiCard>
        </div>
      </section>
    </template>

    <!-- Delivery payload inspector modal -->
    <UiModal
      :open="Boolean(selectedDelivery)"
      :title="selectedDelivery?.label ?? 'Delivery details'"
      :description="selectedDelivery ? `${selectedDelivery.event_type} · HTTP ${selectedDelivery.response_status ?? 'error'} · ${selectedDelivery.latency_ms ?? 0} ms` : ''"
      max-width="44rem"
      @close="selectedDelivery = null"
    >
      <div v-if="selectedDelivery" class="space-y-4">
        <div>
          <p class="mb-1 text-xs font-medium text-[#62626B]">Request headers</p>
          <pre class="overflow-x-auto rounded-[6px] border border-[#E4E4E7] bg-[#FAFAF9] p-3 text-xs text-[#18181B]"><code>{{ pretty(selectedDelivery.request_headers) }}</code></pre>
        </div>
        <div>
          <p class="mb-1 text-xs font-medium text-[#62626B]">Request payload</p>
          <pre class="max-h-60 overflow-auto rounded-[6px] border border-[#E4E4E7] bg-[#FAFAF9] p-3 text-xs text-[#18181B]"><code>{{ pretty(selectedDelivery.request_body) }}</code></pre>
        </div>
        <div>
          <p class="mb-1 text-xs font-medium text-[#62626B]">Response body</p>
          <pre class="max-h-40 overflow-auto rounded-[6px] border border-[#E4E4E7] bg-[#FAFAF9] p-3 text-xs text-[#18181B]"><code>{{ selectedDelivery.response_body ? pretty(selectedDelivery.response_body) : (selectedDelivery.error || '(empty)') }}</code></pre>
        </div>
      </div>
    </UiModal>

    <!-- Share link modal -->
    <UiModal
      :open="shareModalOpen"
      title="Share read-only report"
      description="Anyone with this link can view the sanitized report. Secrets and tokens are always removed."
      @close="shareModalOpen = false"
    >
      <div v-if="run" class="space-y-4">
        <div class="flex items-center justify-between gap-3">
          <span class="text-sm font-medium text-[#18181B]">
            {{ run.share_enabled ? 'Public share link is active' : 'Sharing is off' }}
          </span>
          <UiButton
            :variant="run.share_enabled ? 'danger' : 'primary'"
            size="sm"
            :loading="updatingShare"
            @click="toggleShare(!run.share_enabled)"
          >
            {{ run.share_enabled ? 'Turn off' : 'Enable share link' }}
          </UiButton>
        </div>

        <div v-if="run.share_enabled && shareFullUrl" class="space-y-2">
          <code class="block break-all rounded-[6px] border border-[#E4E4E7] bg-[#FAFAF9] px-3 py-2 text-xs text-[#18181B]">
            {{ shareFullUrl }}
          </code>
          <UiButton variant="secondary" size="sm" @click="copyText('share', shareFullUrl)">
            <Check v-if="copiedKey === 'share'" class="h-3.5 w-3.5 text-[#12A150]" aria-hidden="true" />
            <Copy v-else class="h-3.5 w-3.5" aria-hidden="true" />
            <span>{{ copiedKey === 'share' ? 'Copied' : 'Copy share link' }}</span>
          </UiButton>
        </div>
      </div>
    </UiModal>
  </div>
</template>
