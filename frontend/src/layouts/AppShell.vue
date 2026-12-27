<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Activity,
  CreditCard,
  FlaskConical,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  Plus,
  ShieldCheck,
  X,
} from 'lucide-vue-next'
import UiBadge from '@/components/ui/UiBadge.vue'
import UiButton from '@/components/ui/UiButton.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const mobileOpen = ref(false)

const navItems = [
  { to: '/app', label: 'Dashboard', icon: LayoutDashboard, exact: true },
  { to: '/app/runs', label: 'Runs', icon: Activity, exact: false },
  { to: '/app/projects', label: 'Projects', icon: FolderKanban, exact: false },
  { to: '/app/demo-shop', label: 'Demo shop', icon: FlaskConical, exact: false },
  { to: '/app/billing', label: 'Billing', icon: CreditCard, exact: false },
]

function isActive(to: string, exact: boolean): boolean {
  if (exact) return route.path === to
  return route.path === to || route.path.startsWith(`${to}/`)
}

async function handleLogout() {
  await auth.logout()
  await router.push('/login')
}

watch(
  () => route.path,
  () => {
    mobileOpen.value = false
  },
)
</script>

<template>
  <div class="min-h-screen bg-[#FAFAF9] text-[#18181B]">
    <a
      href="#app-main"
      class="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-[6px] focus:bg-[#2F54EB] focus:px-3 focus:py-2 focus:text-sm focus:font-medium focus:text-white"
    >
      Skip to main content
    </a>

    <!-- Mobile header -->
    <header class="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-[#E4E4E7] bg-white px-4 md:hidden">
      <div class="flex items-center gap-2">
        <button
          type="button"
          class="rounded-[6px] p-1.5 text-[#18181B] hover:bg-[#F4F4F5]"
          :aria-expanded="mobileOpen"
          aria-label="Toggle navigation"
          @click="mobileOpen = !mobileOpen"
        >
          <X v-if="mobileOpen" class="h-5 w-5" aria-hidden="true" />
          <Menu v-else class="h-5 w-5" aria-hidden="true" />
        </button>
        <router-link to="/app" class="flex items-center gap-2 text-sm font-semibold text-[#18181B]">
          <ShieldCheck class="h-5 w-5 text-[#2F54EB]" aria-hidden="true" />
          <span>PayParakh</span>
        </router-link>
      </div>
      <router-link to="/app/projects/new">
        <UiButton variant="primary" size="sm">
          <Plus class="h-3.5 w-3.5" aria-hidden="true" />
          <span>New</span>
        </UiButton>
      </router-link>
    </header>

    <div
      v-if="mobileOpen"
      class="fixed inset-0 z-40 bg-[#18181B]/20 md:hidden"
      aria-hidden="true"
      @click="mobileOpen = false"
    />

    <div class="flex min-h-screen">
      <!-- Desktop sidebar / mobile drawer -->
      <aside
        class="fixed inset-y-0 left-0 z-40 flex w-[236px] flex-col border-r border-[#E4E4E7] bg-white transition-transform duration-150 md:sticky md:top-0 md:h-screen md:translate-x-0"
        :class="mobileOpen ? 'translate-x-0' : '-translate-x-full'"
        aria-label="Workspace navigation"
      >
        <div class="flex h-14 items-center justify-between border-b border-[#E4E4E7] px-4">
          <router-link to="/app" class="flex items-center gap-2 text-sm font-semibold text-[#18181B]">
            <ShieldCheck class="h-5 w-5 text-[#2F54EB]" aria-hidden="true" />
            <span>PayParakh</span>
          </router-link>
          <button
            type="button"
            class="rounded-[6px] p-1 text-[#62626B] hover:bg-[#F4F4F5] md:hidden"
            aria-label="Close navigation"
            @click="mobileOpen = false"
          >
            <X class="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div class="p-3">
          <router-link to="/app/projects/new">
            <UiButton variant="primary" full-width>
              <Plus class="h-4 w-4" aria-hidden="true" />
              <span>New project</span>
            </UiButton>
          </router-link>
        </div>

        <nav class="flex-1 space-y-0.5 px-3 py-1">
          <router-link
            v-for="item in navItems"
            :key="item.to"
            :to="item.to"
            class="flex items-center gap-2.5 rounded-[6px] px-2.5 py-2 text-sm transition-colors"
            :class="
              isActive(item.to, item.exact)
                ? 'bg-[#EEF2FF] font-medium text-[#2F54EB]'
                : 'text-[#62626B] hover:bg-[#F4F4F5] hover:text-[#18181B]'
            "
            :aria-current="isActive(item.to, item.exact) ? 'page' : undefined"
          >
            <component :is="item.icon" class="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{{ item.label }}</span>
          </router-link>
        </nav>

        <div class="space-y-3 border-t border-[#E4E4E7] p-4 text-left">
          <div class="min-w-0">
            <div class="flex items-center justify-between gap-2">
              <p class="truncate text-sm font-medium text-[#18181B]">{{ auth.user?.name }}</p>
              <UiBadge :variant="auth.user?.plan === 'pro' ? 'cobalt' : 'neutral'">
                {{ auth.user?.plan === 'pro' ? 'Pro' : 'Free' }}
              </UiBadge>
            </div>
            <p class="truncate text-xs text-[#62626B]">{{ auth.user?.email }}</p>
          </div>
          <UiButton variant="secondary" size="sm" full-width @click="handleLogout">
            <LogOut class="h-3.5 w-3.5" aria-hidden="true" />
            <span>Sign out</span>
          </UiButton>
        </div>
      </aside>

      <main id="app-main" class="min-w-0 flex-1 px-4 py-6 sm:px-6 lg:px-10 lg:py-8">
        <div class="mx-auto max-w-5xl">
          <router-view />
        </div>
      </main>
    </div>
  </div>
</template>
