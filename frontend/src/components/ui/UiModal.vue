<script setup lang="ts">
import { onBeforeUnmount, watch } from 'vue'
import { X } from 'lucide-vue-next'

const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    description?: string
    maxWidth?: string
  }>(),
  {
    maxWidth: '32rem',
  },
)

const emit = defineEmits<{
  close: []
}>()

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && props.open) {
    emit('close')
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      window.addEventListener('keydown', onKeydown)
    } else {
      window.removeEventListener('keydown', onKeydown)
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-[#18181B]/25 p-4 sm:items-center"
      role="dialog"
      aria-modal="true"
      :aria-label="title"
      @click.self="emit('close')"
    >
      <div
        class="w-full rounded-[6px] border border-[#E4E4E7] bg-white text-left"
        :style="{ maxWidth }"
      >
        <div class="flex items-start justify-between gap-4 border-b border-[#E4E4E7] px-5 py-4">
          <div>
            <h2 class="text-base font-semibold text-[#18181B]">{{ title }}</h2>
            <p v-if="description" class="mt-1 text-sm text-[#62626B]">{{ description }}</p>
          </div>
          <button
            type="button"
            class="rounded-[6px] p-1 text-[#62626B] hover:bg-[#F4F4F5] hover:text-[#18181B]"
            aria-label="Close modal"
            @click="emit('close')"
          >
            <X class="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <div class="p-5">
          <slot />
        </div>
        <div
          v-if="$slots.footer"
          class="flex flex-wrap items-center justify-end gap-2 border-t border-[#E4E4E7] bg-[#FAFAF9] px-5 py-3"
        >
          <slot name="footer" />
        </div>
      </div>
    </div>
  </Teleport>
</template>
