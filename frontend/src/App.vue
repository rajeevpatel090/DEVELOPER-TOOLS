<script setup lang="ts">
import ChatDrawer from '@/components/ChatDrawer.vue'
import UiToast from '@/components/ui/UiToast.vue'
</script>

<template>
  <router-view />
  <ChatDrawer />
  <UiToast />
</template>
