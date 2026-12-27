<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowRight, Plus, ShieldCheck } from 'lucide-vue-next'
import UiBadge from '@/components/ui/UiBadge.vue'
import UiButton from '@/components/ui/UiButton.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiEmptyState from '@/components/ui/UiEmptyState.vue'
import UiSkeleton from '@/components/ui/UiSkeleton.vue'
import { api } from '@/lib/api'
import { useAuthStore } from '@/stores/auth'
import type { Project } from '@/types/api'

const auth = useAuthStore()
const loading = ref(true)
const error = ref('')
const projects = ref<Project[]>([])

const verifiedCount = computed(() => projects.value.filter((p) => p.is_domain_verified).length)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const resp = await api.listProjects({ page: 1, page_size: 20 })
    projects.value = resp.items
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Unable to load dashboard.'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-6">
    <header class="flex flex-wrap items-start justify-between gap-4 border-b border-[#E4E4E7] pb-5">
      <div>
        <h1 class="text-2xl font-semibold tracking-tight text-[#18181B]">
          Welcome, {{ auth.user?.name }}
        </h1>
        <p class="mt-1 text-sm text-[#62626B]">
          Manage your Stripe test webhook endpoints and domain verification status.
        </p>
      </div>
      <router-link to="/app/projects/new">
        <UiButton variant="primary">
          <Plus class="h-4 w-4" aria-hidden="true" />
          <span>New project</span>
        </UiButton>
      </router-link>
    </header>

    <UiCard v-if="loading">
      <UiSkeleton :lines="3" />
    </UiCard>

    <UiCard v-else-if="error">
      <p class="text-sm text-[#D92D20]" role="alert">{{ error }}</p>
      <div class="mt-3">
        <UiButton variant="secondary" size="sm" @click="load">Try again</UiButton>
      </div>
    </UiCard>

    <template v-else>
      <section class="grid grid-cols-2 gap-px overflow-hidden rounded-[6px] border border-[#E4E4E7] bg-[#E4E4E7] sm:grid-cols-3">
        <div class="bg-white p-4">
          <p class="text-xs text-[#62626B]">Projects</p>
          <p class="mt-1 text-2xl font-semibold text-[#18181B] tabular-nums">
            {{ projects.length }}
          </p>
        </div>
        <div class="bg-white p-4">
          <p class="text-xs text-[#62626B]">Verified domains</p>
          <p class="mt-1 text-2xl font-semibold text-[#18181B] tabular-nums">
            {{ verifiedCount }}
          </p>
        </div>
        <div class="col-span-2 bg-white p-4 sm:col-span-1">
          <p class="text-xs text-[#62626B]">Plan</p>
          <p class="mt-1 text-2xl font-semibold text-[#18181B]">
            {{ auth.user?.plan === 'pro' ? 'Pro' : 'Free' }}
          </p>
        </div>
      </section>

      <UiEmptyState
        v-if="projects.length === 0"
        :icon="ShieldCheck"
        title="Add your first staging project"
        description="Connect your webhook URL, check URL, and Stripe test signing secret, then verify domain ownership before running tests."
      >
        <router-link to="/app/projects/new">
          <UiButton variant="primary" size="sm">
            <Plus class="h-3.5 w-3.5" aria-hidden="true" />
            <span>Open new project wizard</span>
          </UiButton>
        </router-link>
      </UiEmptyState>

      <UiCard v-else>
        <template #header>
          <div class="flex items-center justify-between gap-2">
            <h2 class="text-sm font-semibold text-[#18181B]">Your projects</h2>
            <router-link
              to="/app/projects"
              class="inline-flex items-center gap-1 text-xs font-medium text-[#2F54EB] hover:underline"
            >
              <span>Manage all</span>
              <ArrowRight class="h-3.5 w-3.5" aria-hidden="true" />
            </router-link>
          </div>
        </template>

        <ul class="divide-y divide-[#E4E4E7]">
          <li
            v-for="project in projects.slice(0, 5)"
            :key="project.id"
            class="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
          >
            <div class="min-w-0">
              <p class="text-sm font-medium text-[#18181B]">{{ project.name }}</p>
              <code class="text-xs text-[#62626B]">{{ project.domain }}</code>
            </div>
            <UiBadge :variant="project.is_domain_verified ? 'pass' : 'neutral'">
              {{ project.is_domain_verified ? 'Domain verified' : 'Verification pending' }}
            </UiBadge>
          </li>
        </ul>
      </UiCard>
    </template>
  </div>
</template>
