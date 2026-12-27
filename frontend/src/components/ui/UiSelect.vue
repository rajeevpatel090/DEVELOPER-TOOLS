<script setup lang="ts">
import { computed, useId } from 'vue'

export interface SelectOption {
  value: string
  label: string
  disabled?: boolean
}

const props = withDefaults(
  defineProps<{
    modelValue: string
    options: SelectOption[]
    label?: string
    hint?: string
    error?: string
    required?: boolean
    disabled?: boolean
    id?: string
  }>(),
  {
    required: false,
    disabled: false,
  },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
}>()

const fallbackId = useId()
const selectId = computed(() => props.id ?? fallbackId)
const descId = computed(() => `${selectId.value}-desc`)
</script>

<template>
  <div class="space-y-1.5 text-left">
    <label
      v-if="label"
      :for="selectId"
      class="block text-[13px] font-medium text-[#18181B]"
    >
      {{ label }}
      <span v-if="required" class="text-[#62626B]" aria-hidden="true">*</span>
    </label>
    <select
      :id="selectId"
      :value="modelValue"
      :required="required"
      :disabled="disabled"
      :aria-invalid="Boolean(error) || undefined"
      :aria-describedby="error || hint ? descId : undefined"
      class="w-full rounded-[6px] border bg-white px-3 py-2 text-sm text-[#18181B] transition-colors disabled:bg-[#F4F4F5] disabled:text-[#62626B] disabled:cursor-not-allowed"
      :class="
        error
          ? 'border-[#D92D20] focus:outline-none focus:ring-2 focus:ring-[#FEF3F2]'
          : 'border-[#E4E4E7] hover:border-[#D4D4D8] focus:border-[#2F54EB] focus:outline-none focus:ring-2 focus:ring-[#EEF2FF]'
      "
      @change="emit('update:modelValue', ($event.target as HTMLSelectElement).value)"
    >
      <option
        v-for="opt in options"
        :key="opt.value"
        :value="opt.value"
        :disabled="opt.disabled"
      >
        {{ opt.label }}
      </option>
    </select>
    <p v-if="error" :id="descId" class="text-xs text-[#D92D20]" role="alert">
      {{ error }}
    </p>
    <p v-else-if="hint" :id="descId" class="text-xs text-[#62626B]">
      {{ hint }}
    </p>
  </div>
</template>
