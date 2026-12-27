<script setup lang="ts">
import { ref } from 'vue'
import { ArrowLeft, Inbox } from 'lucide-vue-next'
import UiBadge from '@/components/ui/UiBadge.vue'
import UiButton from '@/components/ui/UiButton.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiEmptyState from '@/components/ui/UiEmptyState.vue'
import UiInput from '@/components/ui/UiInput.vue'
import UiModal from '@/components/ui/UiModal.vue'
import UiSelect from '@/components/ui/UiSelect.vue'
import UiSkeleton from '@/components/ui/UiSkeleton.vue'
import UiTable from '@/components/ui/UiTable.vue'
import { useToast } from '@/composables/useToast'

const toast = useToast()
const sampleName = ref('')
const sampleMode = ref('buggy')
const modalOpen = ref(false)

const columns = [
  { key: 'scenario', label: 'Scenario' },
  { key: 'rule', label: 'Pass rule' },
  { key: 'status', label: 'Badge example' },
]

function showToast(variant: 'neutral' | 'cobalt' | 'pass' | 'fail', title: string) {
  toast.push({
    variant,
    title,
    description: 'Toast notification rendered with shared UI tokens.',
  })
}
</script>

<template>
  <div class="min-h-screen bg-[#FAFAF9] text-[#18181B]">
    <header class="border-b border-[#E4E4E7] bg-white">
      <div class="mx-auto flex h-14 max-w-5xl items-center justify-between px-4 sm:px-6">
        <router-link
          to="/"
          class="inline-flex items-center gap-1.5 text-sm font-medium text-[#62626B] hover:text-[#18181B]"
        >
          <ArrowLeft class="h-4 w-4" aria-hidden="true" />
          <span>Back to landing page</span>
        </router-link>
        <span class="text-xs text-[#62626B]">Design system</span>
      </div>
    </header>

    <main class="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6">
      <div>
        <h1 class="text-2xl font-semibold tracking-tight text-[#18181B]">UI components</h1>
        <p class="mt-1 text-sm text-[#62626B]">
          Reusable light-theme primitives built with PayParakh tokens and IBM Plex Sans.
        </p>
      </div>

      <UiCard>
        <template #header>
          <h2 class="text-sm font-semibold text-[#18181B]">Buttons</h2>
        </template>
        <div class="flex flex-wrap items-center gap-2.5">
          <UiButton variant="primary">Primary</UiButton>
          <UiButton variant="secondary">Secondary</UiButton>
          <UiButton variant="ghost">Ghost</UiButton>
          <UiButton variant="danger">Danger</UiButton>
          <UiButton variant="primary" loading>Loading</UiButton>
          <UiButton variant="secondary" disabled>Disabled</UiButton>
        </div>
      </UiCard>

      <UiCard>
        <template #header>
          <h2 class="text-sm font-semibold text-[#18181B]">Inputs and selects</h2>
        </template>
        <div class="grid gap-4 sm:grid-cols-2">
          <UiInput
            v-model="sampleName"
            label="Project name"
            placeholder="Billing staging"
            hint="Used to label webhook runs."
          />
          <UiSelect
            v-model="sampleMode"
            label="Demo shop mode"
            :options="[
              { value: 'buggy', label: 'Buggy handler' },
              { value: 'fixed', label: 'Fixed handler' },
            ]"
            hint="Compare failure and pass outcomes."
          />
          <UiInput
            model-value="sk_live_example"
            label="Error state example"
            error="Live Stripe keys are not allowed."
          />
        </div>
      </UiCard>

      <UiCard>
        <template #header>
          <h2 class="text-sm font-semibold text-[#18181B]">Badges</h2>
        </template>
        <div class="flex flex-wrap items-center gap-2">
          <UiBadge variant="neutral">Neutral</UiBadge>
          <UiBadge variant="cobalt">Running</UiBadge>
          <UiBadge variant="pass">Passed</UiBadge>
          <UiBadge variant="fail">Failed</UiBadge>
        </div>
      </UiCard>

      <UiTable :columns="columns" min-width="460px">
        <tr>
          <td class="px-4 py-3 font-medium text-[#18181B]">Same event 5 times</td>
          <td class="px-4 py-3 text-[#62626B]">Exactly 1 order created</td>
          <td class="px-4 py-3"><UiBadge variant="pass">Passed</UiBadge></td>
        </tr>
        <tr>
          <td class="px-4 py-3 font-medium text-[#18181B]">10 parallel deliveries</td>
          <td class="px-4 py-3 text-[#62626B]">Exactly 1 order created</td>
          <td class="px-4 py-3"><UiBadge variant="fail">Failed</UiBadge></td>
        </tr>
      </UiTable>

      <UiCard>
        <template #header>
          <h2 class="text-sm font-semibold text-[#18181B]">Modal and toast</h2>
        </template>
        <div class="flex flex-wrap items-center gap-2">
          <UiButton variant="primary" size="sm" @click="modalOpen = true">Open modal</UiButton>
          <UiButton variant="secondary" size="sm" @click="showToast('pass', 'Scenario passed')">
            Pass toast
          </UiButton>
          <UiButton variant="secondary" size="sm" @click="showToast('fail', 'Duplicate order detected')">
            Fail toast
          </UiButton>
          <UiButton variant="secondary" size="sm" @click="showToast('cobalt', 'Run queued')">
            Info toast
          </UiButton>
        </div>
      </UiCard>

      <div class="grid gap-4 sm:grid-cols-2">
        <UiCard>
          <template #header>
            <h2 class="text-sm font-semibold text-[#18181B]">Skeleton</h2>
          </template>
          <UiSkeleton :lines="3" />
        </UiCard>

        <UiEmptyState
          :icon="Inbox"
          title="No runs yet"
          description="Empty state component explaining the next action clearly."
        >
          <UiButton variant="primary" size="sm" @click="showToast('cobalt', 'Demo action triggered')">
            Start demo run
          </UiButton>
        </UiEmptyState>
      </div>
    </main>

    <UiModal
      :open="modalOpen"
      title="Example modal dialog"
      description="Press Escape or click outside to close."
      @close="modalOpen = false"
    >
      <p class="text-sm text-[#62626B]">
        Modals use crisp 1px borders, 6px corners, and high-contrast light surfaces.
      </p>
      <template #footer>
        <UiButton variant="secondary" size="sm" @click="modalOpen = false">Cancel</UiButton>
        <UiButton variant="primary" size="sm" @click="modalOpen = false">Done</UiButton>
      </template>
    </UiModal>
  </div>
</template>
