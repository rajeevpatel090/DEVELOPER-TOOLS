<script setup lang="ts">
import { computed } from 'vue'
import { Loader2 } from 'lucide-vue-next'

const props = withDefaults(
  defineProps<{
    variant?: 'primary' | 'secondary' | 'ghost' | 'danger'
    size?: 'sm' | 'md' | 'lg'
    type?: 'button' | 'submit' | 'reset'
    disabled?: boolean
    loading?: boolean
    fullWidth?: boolean
  }>(),
  {
    variant: 'secondary',
    size: 'md',
    type: 'button',
    disabled: false,
    loading: false,
    fullWidth: false,
  },
)

const classes = computed(() => {
  const variantClass = {
    primary:
      'bg-[#2F54EB] text-white border-[#2F54EB] hover:bg-[#2341C4] hover:border-[#2341C4]',
    secondary:
      'bg-white text-[#18181B] border-[#E4E4E7] hover:bg-[#F4F4F5] hover:border-[#D4D4D8]',
    ghost:
      'bg-transparent text-[#62626B] border-transparent hover:bg-[#F4F4F5] hover:text-[#18181B]',
    danger:
      'bg-white text-[#D92D20] border-[#F6C8C4] hover:bg-[#FEF3F2] hover:border-[#D92D20]',
  }[props.variant]

  const sizeClass = {
    sm: 'px-2.5 py-1.5 text-xs',
    md: 'px-3.5 py-2 text-sm',
    lg: 'px-4.5 py-2.5 text-sm',
  }[props.size]

  return [
    'inline-flex items-center justify-center gap-2 rounded-[6px] border font-medium leading-5 transition-colors whitespace-nowrap cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed',
    variantClass,
    sizeClass,
    props.fullWidth ? 'w-full' : '',
  ]
})
</script>

<template>
  <button
    :type="type"
    :disabled="disabled || loading"
    :class="classes"
  >
    <Loader2 v-if="loading" class="h-4 w-4 shrink-0 animate-spin" aria-hidden="true" />
    <slot />
  </button>
</template>
