<script setup lang="ts">
withDefaults(
  defineProps<{
    padding?: 'none' | 'sm' | 'md' | 'lg'
  }>(),
  {
    padding: 'md',
  },
)
</script>

<template>
  <div class="rounded-[6px] border border-[#E4E4E7] bg-white text-left">
    <div v-if="$slots.header" class="border-b border-[#E4E4E7] px-5 py-3.5">
      <slot name="header" />
    </div>
    <div
      :class="{
        'p-0': padding === 'none',
        'p-4': padding === 'sm',
        'p-5': padding === 'md',
        'p-6 sm:p-7': padding === 'lg',
      }"
    >
      <slot />
    </div>
    <div v-if="$slots.footer" class="border-t border-[#E4E4E7] bg-[#FAFAF9] px-5 py-3">
      <slot name="footer" />
    </div>
  </div>
</template>
