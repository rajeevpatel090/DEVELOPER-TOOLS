<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft } from 'lucide-vue-next'
import UiBadge from '@/components/ui/UiBadge.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiSkeleton from '@/components/ui/UiSkeleton.vue'
import { api } from '@/lib/api'
import type { RunComparison } from '@/types/api'

const route = useRoute()
const loading = ref(true)
const error = ref('')
const comparison = ref<RunComparison | null>(null)

async function load() {
  const base = String(route.query.base ?? '')
  const target = String(route.query.target ?? '')
  if (!base || !target) {
    error.value = 'Select two runs from the Runs list to compare.'
    loading.value = false
    return
  }
  loading.value = true
  error.value = ''
  try {
    comparison.value = await api.compareRuns(base, target)
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Unable to compare runs.'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-6">
    <div>
      <router-link
        to="/app/runs"
        class="inline-flex items-center gap-1.5 text-xs font-medium text-[#62626B] hover:text-[#18181B]"
      >
        <ArrowLeft class="h-3.5 w-3.5" aria-hidden="true" />
        <span>Back to runs</span>
      </router-link>
      <h1 class="mt-3 text-2xl font-semibold tracking-tight text-[#18181B]">
        Compare runs
      </h1>
    </div>

    <UiCard v-if="loading">
      <UiSkeleton :lines="4" />
    </UiCard>

    <UiCard v-else-if="error">
      <p class="text-sm text-[#D92D20]" role="alert">{{ error }}</p>
    </UiCard>

    <template v-else-if="comparison">
      <section class="grid gap-4 sm:grid-cols-3">
        <UiCard>
          <p class="text-xs text-[#62626B]">Before ({{ comparison.base.mode_snapshot ?? 'run A' }})</p>
          <p class="mt-1 text-2xl font-semibold tabular-nums text-[#18181B]">
            {{ comparison.base.score ?? '—' }}/100
          </p>
        </UiCard>
        <UiCard>
          <p class="text-xs text-[#62626B]">After ({{ comparison.target.mode_snapshot ?? 'run B' }})</p>
          <p class="mt-1 text-2xl font-semibold tabular-nums text-[#18181B]">
            {{ comparison.target.score ?? '—' }}/100
          </p>
        </UiCard>
        <UiCard>
          <p class="text-xs text-[#62626B]">Score change</p>
          <p
            class="mt-1 text-2xl font-semibold tabular-nums"
            :class="
              comparison.score_delta === null
                ? 'text-[#18181B]'
                : comparison.score_delta > 0
                  ? 'text-[#12A150]'
                  : comparison.score_delta < 0
                    ? 'text-[#D92D20]'
                    : 'text-[#18181B]'
            "
          >
            {{
              comparison.score_delta !== null
                ? `${comparison.score_delta > 0 ? '+' : ''}${comparison.score_delta} pts`
                : '—'
            }}
          </p>
        </UiCard>
      </section>

      <UiCard padding="none">
        <div class="overflow-x-auto">
          <table class="w-full min-w-[600px] text-left text-sm">
            <thead class="border-b border-[#E4E4E7] bg-[#FAFAF9] text-xs font-medium text-[#62626B]">
              <tr>
                <th class="px-4 py-2.5">Scenario</th>
                <th class="px-4 py-2.5">Before</th>
                <th class="px-4 py-2.5">After</th>
                <th class="px-4 py-2.5">Orders (before → after)</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[#E4E4E7]">
              <tr v-for="row in comparison.scenarios" :key="row.scenario_key">
                <td class="px-4 py-3">
                  <p class="font-medium text-[#18181B]">{{ row.title }}</p>
                  <p class="text-xs text-[#62626B]">{{ row.pass_rule }}</p>
                </td>
                <td class="px-4 py-3">
                  <UiBadge :variant="row.base_passed === true ? 'pass' : row.base_passed === false ? 'fail' : 'neutral'">
                    {{ row.base_passed === true ? 'Passed' : row.base_passed === false ? 'Failed' : '—' }}
                  </UiBadge>
                </td>
                <td class="px-4 py-3">
                  <UiBadge :variant="row.target_passed === true ? 'pass' : row.target_passed === false ? 'fail' : 'neutral'">
                    {{ row.target_passed === true ? 'Passed' : row.target_passed === false ? 'Failed' : '—' }}
                  </UiBadge>
                </td>
                <td class="px-4 py-3 text-xs tabular-nums text-[#62626B]">
                  {{ row.base_orders ?? '—' }} → {{ row.target_orders ?? '—' }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </UiCard>
    </template>
  </div>
</template>
