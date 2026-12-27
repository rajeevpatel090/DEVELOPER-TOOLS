<script setup lang="ts">
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-vue-next'
import { useToast } from '@/composables/useToast'

const { toasts, dismiss } = useToast()

function borderFor(variant: string): string {
  switch (variant) {
    case 'pass':
      return 'border-[#BBF0D1]'
    case 'fail':
      return 'border-[#F6C8C4]'
    case 'cobalt':
      return 'border-[#C7D4FA]'
    default:
      return 'border-[#E4E4E7]'
  }
}
</script>

<template>
  <Teleport to="body">
    <div
      class="pointer-events-none fixed bottom-4 right-4 z-50 flex w-[calc(100vw-2rem)] max-w-sm flex-col gap-2"
      aria-live="polite"
    >
      <div
        v-for="item in toasts"
        :key="item.id"
        class="pointer-events-auto flex items-start gap-2.5 rounded-[6px] border bg-white p-3.5 text-left"
        :class="borderFor(item.variant)"
        role="status"
      >
        <CheckCircle2
          v-if="item.variant === 'pass'"
          class="mt-0.5 h-4 w-4 shrink-0 text-[#12A150]"
          aria-hidden="true"
        />
        <AlertCircle
          v-else-if="item.variant === 'fail'"
          class="mt-0.5 h-4 w-4 shrink-0 text-[#D92D20]"
          aria-hidden="true"
        />
        <Info
          v-else
          class="mt-0.5 h-4 w-4 shrink-0 text-[#2F54EB]"
          aria-hidden="true"
        />
        <div class="min-w-0 flex-1">
          <p class="text-sm font-medium text-[#18181B]">{{ item.title }}</p>
          <p v-if="item.description" class="mt-0.5 text-xs text-[#62626B]">
            {{ item.description }}
          </p>
        </div>
        <button
          type="button"
          class="rounded-[4px] p-0.5 text-[#62626B] hover:bg-[#F4F4F5] hover:text-[#18181B]"
          aria-label="Dismiss notification"
          @click="dismiss(item.id)"
        >
          <X class="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>
    </div>
  </Teleport>
</template>
