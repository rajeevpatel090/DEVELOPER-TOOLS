<script setup lang="ts">
import { ArrowLeft } from 'lucide-vue-next'
import UiButton from '@/components/ui/UiButton.vue'
import UiEmptyState from '@/components/ui/UiEmptyState.vue'
</script>

<template>
  <div class="flex min-h-screen items-center justify-center bg-[#FAFAF9] p-4">
    <div class="w-full max-w-md">
      <UiEmptyState
        title="Page not found"
        description="The route you opened does not exist."
      >
        <router-link to="/">
          <UiButton variant="primary" size="sm">
            <ArrowLeft class="h-3.5 w-3.5" aria-hidden="true" />
            <span>Back to home</span>
          </UiButton>
        </router-link>
      </UiEmptyState>
    </div>
  </div>
</template>
