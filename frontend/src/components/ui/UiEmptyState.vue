<script setup lang="ts">
import { Inbox } from 'lucide-vue-next'
import type { Component } from 'vue'

defineProps<{
  title: string
  description?: string
  icon?: Component
}>()
</script>

<template>
  <div class="flex flex-col items-start gap-2.5 rounded-[6px] border border-[#E4E4E7] bg-white p-6 text-left">
    <div class="flex items-center gap-2 text-sm font-semibold text-[#18181B]">
      <component :is="icon ?? Inbox" class="h-4 w-4 text-[#62626B]" aria-hidden="true" />
      <span>{{ title }}</span>
    </div>
    <p v-if="description" class="max-w-lg text-sm leading-relaxed text-[#62626B]">
      {{ description }}
    </p>
    <div v-if="$slots.default" class="mt-1 flex flex-wrap items-center gap-2">
      <slot />
    </div>
  </div>
</template>
