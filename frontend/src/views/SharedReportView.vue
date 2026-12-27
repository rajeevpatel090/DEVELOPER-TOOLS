<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ShieldCheck } from 'lucide-vue-next'
import UiBadge from '@/components/ui/UiBadge.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiSkeleton from '@/components/ui/UiSkeleton.vue'
import { api } from '@/lib/api'
import type { SharedReport } from '@/types/api'

const route = useRoute()
const loading = ref(true)
const error = ref('')
const report = ref<SharedReport | null>(null)

async function load() {
  loading.value = true
  error.value = ''
  try {
    report.value = await api.getSharedReport(String(route.params.token))
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Shared report unavailable.'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="min-h-screen bg-[#FAFAF9] text-[#18181B]">
    <header class="border-b border-[#E4E4E7] bg-white">
      <div class="mx-auto flex h-14 max-w-4xl items-center justify-between px-4 sm:px-6">
        <router-link to="/" class="flex items-center gap-2 text-sm font-semibold text-[#18181B]">
          <ShieldCheck class="h-5 w-5 text-[#2F54EB]" aria-hidden="true" />
          <span>PayParakh</span>
        </router-link>
        <UiBadge variant="neutral">Read-only report</UiBadge>
      </div>
    </header>

    <main class="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6">
      <UiCard v-if="loading">
        <UiSkeleton :lines="5" />
      </UiCard>

      <UiCard v-else-if="error">
        <p class="text-sm text-[#D92D20]" role="alert">{{ error }}</p>
      </UiCard>

      <template v-else-if="report">
        <div class="flex flex-wrap items-start justify-between gap-4 border-b border-[#E4E4E7] pb-5">
          <div>
            <h1 class="text-2xl font-semibold text-[#18181B]">{{ report.project_name }}</h1>
            <p class="mt-1 text-sm text-[#62626B]">
              Sanitized public snapshot. Secrets and signatures are redacted.
            </p>
          </div>
          <div class="text-left sm:text-right">
            <p class="text-xs text-[#62626B]">Resilience score</p>
            <p
              class="text-3xl font-semibold tabular-nums"
              :class="report.score === 100 ? 'text-[#12A150]' : 'text-[#D92D20]'"
            >
              {{ report.score ?? '—' }}/100
            </p>
          </div>
        </div>

        <div class="space-y-3">
          <UiCard v-for="f in report.findings" :key="f.scenario_key" padding="md">
            <div class="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h2 class="text-sm font-semibold text-[#18181B]">{{ f.title }}</h2>
                <p class="mt-0.5 text-xs text-[#62626B]">{{ f.pass_rule }}</p>
                <p class="mt-1.5 text-sm text-[#18181B]">{{ f.reason }}</p>
              </div>
              <UiBadge :variant="f.passed ? 'pass' : 'fail'">
                {{ f.passed ? 'Passed' : 'Failed' }}
              </UiBadge>
            </div>
            <pre
              v-if="!f.passed && f.suggested_fix_code"
              class="mt-3 overflow-x-auto rounded-[6px] border border-[#E4E4E7] bg-[#FAFAF9] p-3 text-xs text-[#18181B]"
            ><code>{{ f.suggested_fix_code }}</code></pre>
          </UiCard>
        </div>
      </template>
    </main>
  </div>
</template>
