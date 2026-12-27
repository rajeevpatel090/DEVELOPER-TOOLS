<script setup lang="ts">
import { computed, useId } from 'vue'

const props = withDefaults(
  defineProps<{
    modelValue: string
    label?: string
    hint?: string
    error?: string
    type?: string
    placeholder?: string
    required?: boolean
    disabled?: boolean
    autocomplete?: string
    id?: string
  }>(),
  {
    type: 'text',
    required: false,
    disabled: false,
  },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
}>()

const fallbackId = useId()
const inputId = computed(() => props.id ?? fallbackId)
const descId = computed(() => `${inputId.value}-desc`)
</script>

<template>
  <div class="space-y-1.5 text-left">
    <label
      v-if="label"
      :for="inputId"
      class="block text-[13px] font-medium text-[#18181B]"
    >
      {{ label }}
      <span v-if="required" class="text-[#62626B]" aria-hidden="true">*</span>
    </label>
    <input
      :id="inputId"
      :type="type"
      :value="modelValue"
      :placeholder="placeholder"
      :required="required"
      :disabled="disabled"
      :autocomplete="autocomplete"
      :aria-invalid="Boolean(error) || undefined"
      :aria-describedby="error || hint ? descId : undefined"
      class="w-full rounded-[6px] border bg-white px-3 py-2 text-sm text-[#18181B] placeholder:text-[#8E8E98] transition-colors disabled:bg-[#F4F4F5] disabled:text-[#62626B] disabled:cursor-not-allowed"
      :class="
        error
          ? 'border-[#D92D20] focus:outline-none focus:ring-2 focus:ring-[#FEF3F2]'
          : 'border-[#E4E4E7] hover:border-[#D4D4D8] focus:border-[#2F54EB] focus:outline-none focus:ring-2 focus:ring-[#EEF2FF]'
      "
      @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)"
    />
    <p
      v-if="error"
      :id="descId"
      class="text-xs text-[#D92D20]"
      role="alert"
    >
      {{ error }}
    </p>
    <p v-else-if="hint" :id="descId" class="text-xs text-[#62626B]">
      {{ hint }}
    </p>
  </div>
</template>
