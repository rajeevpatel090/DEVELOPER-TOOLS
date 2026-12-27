<script setup lang="ts">
withDefaults(
  defineProps<{
    lines?: number
    height?: string
  }>(),
  {
    lines: 1,
    height: '14px',
  },
)
</script>

<template>
  <div class="space-y-2" role="status" aria-label="Loading">
    <div
      v-for="idx in lines"
      :key="idx"
      class="animate-pulse rounded-[4px] bg-[#E4E4E7]/80"
      :style="{
        height,
        width: lines > 1 && idx === lines ? '68%' : '100%',
      }"
    />
  </div>
</template>
