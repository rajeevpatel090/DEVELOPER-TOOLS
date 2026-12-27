<script setup lang="ts">
import { computed, ref } from 'vue'
import { CheckCircle2, XCircle } from 'lucide-vue-next'
import UiBadge from '@/components/ui/UiBadge.vue'

const fixApplied = ref(false)

interface DemoDelivery {
  id: number
  time: string
  eventId: string
  noteBuggy: string
  noteFixed: string
  orderBuggy: string
  orderFixed: string
}

const deliveries: DemoDelivery[] = [
  {
    id: 1,
    time: '00:00.0',
    eventId: 'evt_3Qx9kL2m',
    noteBuggy: 'Created order #1041',
    noteFixed: 'Claimed event ID, created order #1041',
    orderBuggy: 'Order #1041',
    orderFixed: 'Order #1041',
  },
  {
    id: 2,
    time: '00:01.2',
    eventId: 'evt_3Qx9kL2m',
    noteBuggy: 'Duplicate — created order #1042',
    noteFixed: 'Event ID already processed — returned 200',
    orderBuggy: 'Order #1042',
    orderFixed: 'Ignored',
  },
  {
    id: 3,
    time: '00:02.4',
    eventId: 'evt_3Qx9kL2m',
    noteBuggy: 'Duplicate — created order #1043',
    noteFixed: 'Event ID already processed — returned 200',
    orderBuggy: 'Order #1043',
    orderFixed: 'Ignored',
  },
  {
    id: 4,
    time: '00:03.6',
    eventId: 'evt_3Qx9kL2m',
    noteBuggy: 'Duplicate — created order #1044',
    noteFixed: 'Event ID already processed — returned 200',
    orderBuggy: 'Order #1044',
    orderFixed: 'Ignored',
  },
  {
    id: 5,
    time: '00:04.8',
    eventId: 'evt_3Qx9kL2m',
    noteBuggy: 'Duplicate — created order #1045',
    noteFixed: 'Event ID already processed — returned 200',
    orderBuggy: 'Order #1045',
    orderFixed: 'Ignored',
  },
]

const orderCount = computed(() => (fixApplied.value ? 1 : 5))
</script>

<template>
  <div class="rounded-[6px] border border-[#E4E4E7] bg-white text-left">
    <!-- Top bar -->
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[#E4E4E7] px-4 py-3 sm:px-5">
      <div class="flex flex-wrap items-center gap-2">
        <UiBadge variant="neutral">Demo</UiBadge>
        <span class="text-xs text-[#62626B]">
          Event <code class="text-[#18181B]">payment_intent.succeeded</code> delivered 5 times
        </span>
      </div>

      <button
        type="button"
        role="switch"
        :aria-checked="fixApplied"
        class="inline-flex cursor-pointer items-center gap-2 rounded-[6px] border px-2.5 py-1 text-xs font-medium transition-colors"
        :class="
          fixApplied
            ? 'border-[#2F54EB] bg-[#EEF2FF] text-[#2F54EB]'
            : 'border-[#E4E4E7] bg-[#FAFAF9] text-[#18181B] hover:border-[#D4D4D8]'
        "
        @click="fixApplied = !fixApplied"
      >
        <span
          class="relative inline-flex h-4 w-7 shrink-0 items-center rounded-full transition-colors"
          :class="fixApplied ? 'bg-[#2F54EB]' : 'bg-[#D4D4D8]'"
          aria-hidden="true"
        >
          <span
            class="inline-block h-3 w-3 rounded-full bg-white transition-transform"
            :class="fixApplied ? 'translate-x-3.5' : 'translate-x-0.5'"
          />
        </span>
        <span>Apply fix</span>
      </button>
    </div>

    <!-- Timeline rows -->
    <ol class="divide-y divide-[#E4E4E7] px-4 py-1 sm:px-5">
      <li
        v-for="item in deliveries"
        :key="item.id"
        class="flex flex-col gap-1.5 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4"
      >
        <div class="flex min-w-0 items-start gap-2.5">
          <CheckCircle2
            v-if="fixApplied || item.id === 1"
            class="mt-0.5 h-4 w-4 shrink-0 text-[#12A150]"
            aria-hidden="true"
          />
          <XCircle
            v-else
            class="mt-0.5 h-4 w-4 shrink-0 text-[#D92D20]"
            aria-hidden="true"
          />
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs">
              <span class="font-medium text-[#18181B] tabular-nums">
                Delivery #{{ item.id }}
              </span>
              <span class="text-[#62626B] tabular-nums">+{{ item.time }}s</span>
              <code class="rounded-[4px] bg-[#F4F4F5] px-1 py-0.5 text-[11px] text-[#62626B]">
                {{ item.eventId }}
              </code>
            </div>
            <p
              class="mt-0.5 text-xs"
              :class="
                !fixApplied && item.id > 1 ? 'text-[#D92D20]' : 'text-[#62626B]'
              "
            >
              {{ fixApplied ? item.noteFixed : item.noteBuggy }}
            </p>
          </div>
        </div>

        <div class="shrink-0 pl-6 sm:pl-0">
          <UiBadge :variant="fixApplied ? 'pass' : item.id === 1 ? 'pass' : 'fail'">
            {{ fixApplied ? item.orderFixed : item.orderBuggy }}
          </UiBadge>
        </div>
      </li>
    </ol>

    <!-- Result summary -->
    <div
      class="flex flex-wrap items-center justify-between gap-2 border-t border-[#E4E4E7] px-4 py-3 text-xs sm:px-5"
      :class="fixApplied ? 'bg-[#ECFDF3]/60' : 'bg-[#FEF3F2]/70'"
    >
      <div class="flex items-center gap-2 font-medium text-[#18181B]">
        <span>Resulting state:</span>
        <span
          class="tabular-nums"
          :class="fixApplied ? 'text-[#12A150]' : 'text-[#D92D20]'"
        >
          {{ orderCount }} {{ orderCount === 1 ? 'order created' : 'orders created' }}
        </span>
      </div>
      <span class="text-[#62626B]">
        {{
          fixApplied
            ? 'Passed — atomic unique constraint on event.id'
            : 'Failed — expected 1 order for 1 payment'
        }}
      </span>
    </div>
  </div>
</template>
