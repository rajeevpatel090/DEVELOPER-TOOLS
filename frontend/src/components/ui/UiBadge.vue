<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    variant?: 'neutral' | 'cobalt' | 'pass' | 'fail'
  }>(),
  {
    variant: 'neutral',
  },
)

const classes = computed(() => {
  switch (props.variant) {
    case 'pass':
      return 'bg-[#ECFDF3] text-[#12A150] border-[#BBF0D1]'
    case 'fail':
      return 'bg-[#FEF3F2] text-[#D92D20] border-[#F6C8C4]'
    case 'cobalt':
      return 'bg-[#EEF2FF] text-[#2F54EB] border-[#C7D4FA]'
    default:
      return 'bg-[#F4F4F5] text-[#62626B] border-[#E4E4E7]'
  }
})
</script>

<template>
  <span
    class="inline-flex items-center gap-1 rounded-[6px] border px-2 py-0.5 text-xs font-medium whitespace-nowrap"
    :class="classes"
  >
    <slot />
  </span>
</template>
