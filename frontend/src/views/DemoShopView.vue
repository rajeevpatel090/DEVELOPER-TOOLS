<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Play, RotateCcw } from 'lucide-vue-next'
import UiBadge from '@/components/ui/UiBadge.vue'
import UiButton from '@/components/ui/UiButton.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiSkeleton from '@/components/ui/UiSkeleton.vue'
import { useToast } from '@/composables/useToast'
import { api } from '@/lib/api'
import type { DemoShopStatus, RunDetail } from '@/types/api'

const toast = useToast()
const loading = ref(true)
const error = ref('')
const shop = ref<DemoShopStatus | null>(null)
const running = ref(false)
const toggling = ref(false)
const latestRun = ref<RunDetail | null>(null)

async function load() {
  loading.value = true
  error.value = ''
  try {
    shop.value = await api.demoShopStatus()
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Unable to load demo shop.'
  } finally {
    loading.value = false
  }
}

async function setMode(mode: 'buggy' | 'fixed') {
  if (!shop.value || shop.value.mode === mode) return
  toggling.value = true
  try {
    await api.setDemoShopMode(mode)
    shop.value.mode = mode
    toast.push({
      variant: mode === 'fixed' ? 'pass' : 'neutral',
      title: `Demo shop switched to ${mode} mode`,
    })
  } catch (err) {
    toast.push({
      variant: 'fail',
      title: 'Could not switch mode',
      description: err instanceof Error ? err.message : 'Update failed.',
    })
  } finally {
    toggling.value = false
  }
}

async function resetOrders() {
  try {
    await api.resetDemoShop()
    await load()
    toast.push({ variant: 'neutral', title: 'Demo orders reset' })
  } catch (err) {
    toast.push({
      variant: 'fail',
      title: 'Reset failed',
      description: err instanceof Error ? err.message : 'Request failed.',
    })
  }
}

async function runSuite() {
  if (!shop.value) return
  running.value = true
  latestRun.value = null
  try {
    const summary = await api.startRun(shop.value.project_id)
    let detail = await api.getRun(summary.id)
    for (let i = 0; i < 40 && detail.status === 'running'; i++) {
      await new Promise((r) => window.setTimeout(r, 150))
      detail = await api.getRun(summary.id)
    }
    latestRun.value = detail
    await load()
  } catch (err) {
    toast.push({
      variant: 'fail',
      title: 'Run failed to start',
      description: err instanceof Error ? err.message : 'Request failed.',
    })
  } finally {
    running.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-6">
    <header class="flex flex-wrap items-start justify-between gap-4 border-b border-[#E4E4E7] pb-5">
      <div>
        <h1 class="text-2xl font-semibold tracking-tight text-[#18181B]">Demo shop</h1>
        <p class="mt-1 max-w-2xl text-sm text-[#62626B]">
          Built-in Stripe webhook receiver at <code>/demo-shop/webhook</code> and
          <code>/demo-shop/check</code>. Switch between buggy and fixed mode to compare all 5
          scenarios live.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <UiButton variant="secondary" size="sm" @click="resetOrders">
          <RotateCcw class="h-3.5 w-3.5" aria-hidden="true" />
          <span>Reset orders</span>
        </UiButton>
        <UiButton variant="primary" size="sm" :loading="running" @click="runSuite">
          <Play class="h-3.5 w-3.5" aria-hidden="true" />
          <span>Run 5 scenarios</span>
        </UiButton>
      </div>
    </header>

    <UiCard v-if="loading">
      <UiSkeleton :lines="3" />
    </UiCard>

    <UiCard v-else-if="error">
      <p class="text-sm text-[#D92D20]" role="alert">{{ error }}</p>
    </UiCard>

    <template v-else-if="shop">
      <UiCard>
        <div class="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 class="text-sm font-semibold text-[#18181B]">Handler mode</h2>
            <p class="mt-0.5 text-xs text-[#62626B]">
              {{
                shop.mode === 'fixed'
                  ? 'Verifies Stripe signature + 300s tolerance, enforces UNIQUE event_id, and keeps refunds terminal.'
                  : 'Skips signature checks, inserts duplicate orders, and overwrites refunds when success arrives late.'
              }}
            </p>
          </div>

          <div class="flex items-center gap-1.5" role="group" aria-label="Demo shop mode">
            <UiButton
              :variant="shop.mode === 'buggy' ? 'primary' : 'secondary'"
              size="sm"
              :disabled="toggling"
              @click="setMode('buggy')"
            >
              Buggy mode
            </UiButton>
            <UiButton
              :variant="shop.mode === 'fixed' ? 'primary' : 'secondary'"
              size="sm"
              :disabled="toggling"
              @click="setMode('fixed')"
            >
              Fixed mode
            </UiButton>
          </div>
        </div>
      </UiCard>

      <UiCard v-if="latestRun">
        <template #header>
          <div class="flex flex-wrap items-center justify-between gap-3">
            <h2 class="text-sm font-semibold text-[#18181B]">
              Latest run ({{ latestRun.mode_snapshot ?? shop.mode }} mode)
            </h2>
            <div class="flex items-center gap-2 text-sm tabular-nums">
              <span class="font-semibold text-[#18181B]">
                Score: {{ latestRun.score ?? '—' }}/100
              </span>
              <UiBadge :variant="latestRun.score === 100 ? 'pass' : 'fail'">
                {{ latestRun.passed_count }}/{{ latestRun.total_count }} passed
              </UiBadge>
            </div>
          </div>
        </template>

        <div class="divide-y divide-[#E4E4E7]">
          <div
            v-for="finding in latestRun.findings"
            :key="finding.id"
            class="flex flex-col gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-start sm:justify-between"
          >
            <div>
              <div class="flex flex-wrap items-center gap-2">
                <span class="text-sm font-medium text-[#18181B]">{{ finding.title }}</span>
                <span class="text-xs text-[#62626B]">{{ finding.pass_rule }}</span>
              </div>
              <p class="mt-0.5 text-xs text-[#62626B]">{{ finding.reason }}</p>
            </div>
            <UiBadge :variant="finding.passed ? 'pass' : 'fail'">
              {{ finding.passed ? 'Passed' : 'Failed' }}
            </UiBadge>
          </div>
        </div>
      </UiCard>
    </template>
  </div>
</template>
