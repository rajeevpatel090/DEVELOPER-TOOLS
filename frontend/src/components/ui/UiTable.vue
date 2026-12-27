<script setup lang="ts">
export interface TableColumn {
  key: string
  label: string
  class?: string
}

defineProps<{
  columns: TableColumn[]
  minWidth?: string
}>()
</script>

<template>
  <div class="w-full overflow-x-auto rounded-[6px] border border-[#E4E4E7] bg-white">
    <table
      class="w-full border-collapse text-left text-sm"
      :style="minWidth ? { minWidth } : undefined"
    >
      <thead class="border-b border-[#E4E4E7] bg-[#FAFAF9]">
        <tr>
          <th
            v-for="col in columns"
            :key="col.key"
            scope="col"
            class="px-4 py-2.5 text-xs font-medium text-[#62626B]"
            :class="col.class"
          >
            {{ col.label }}
          </th>
        </tr>
      </thead>
      <tbody class="divide-y divide-[#E4E4E7]">
        <slot />
      </tbody>
    </table>
  </div>
</template>
