<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { CreditCard } from 'lucide-vue-next'
import UiBadge from '@/components/ui/UiBadge.vue'
import UiButton from '@/components/ui/UiButton.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiSkeleton from '@/components/ui/UiSkeleton.vue'
import { useToast } from '@/composables/useToast'
import { api } from '@/lib/api'

interface BillingStatus {
  plan: string
  projects_used: number
  projects_limit: number
  runs_used_this_month: number
  runs_limit_per_month: number
  stripe_configured: boolean
  has_customer: boolean
}

const toast = useToast()
const loading = ref(true)
const error = ref('')
const status = ref<BillingStatus | null>(null)
const busy = ref(false)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const resp = await fetch('/api/billing/status', { credentials: 'include' })
    if (!resp.ok) throw new Error('Unable to load billing status.')
    status.value = (await resp.json()) as BillingStatus
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Unable to load billing.'
  } finally {
    loading.value = false
  }
}

async function startCheckout() {
  busy.value = true
  try {
    const res = await api.startBillingCheckout()
    window.location.href = res.checkout_url
  } catch (err) {
    toast.push({
      variant: 'fail',
      title: 'Checkout unavailable',
      description: err instanceof Error ? err.message : 'Request failed.',
    })
  } finally {
    busy.value = false
  }
}

async function openPortal() {
  busy.value = true
  try {
    const res = await api.openBillingPortal()
    window.location.href = res.portal_url
  } catch (err) {
    toast.push({
      variant: 'fail',
      title: 'Portal unavailable',
      description: err instanceof Error ? err.message : 'Request failed.',
    })
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="max-w-2xl space-y-6">
    <header class="border-b border-[#E4E4E7] pb-5">
      <h1 class="text-2xl font-semibold tracking-tight text-[#18181B]">Billing</h1>
      <p class="mt-1 text-sm text-[#62626B]">
        Stripe test-mode subscriptions only. Demo shop runs never count toward your monthly quota.
      </p>
    </header>

    <UiCard v-if="loading">
      <UiSkeleton :lines="3" />
    </UiCard>

    <UiCard v-else-if="error">
      <p class="text-sm text-[#D92D20]" role="alert">{{ error }}</p>
    </UiCard>

    <template v-else-if="status">
      <UiCard padding="lg">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p class="text-xs text-[#62626B]">Current plan</p>
            <div class="mt-1 flex items-center gap-2">
              <h2 class="text-xl font-semibold text-[#18181B]">
                {{ status.plan === 'pro' ? 'Pro' : 'Free' }}
              </h2>
              <UiBadge :variant="status.plan === 'pro' ? 'cobalt' : 'neutral'">
                Test mode
              </UiBadge>
            </div>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <UiButton
              v-if="status.plan === 'free'"
              variant="primary"
              :loading="busy"
              :disabled="!status.stripe_configured"
              @click="startCheckout"
            >
              <CreditCard class="h-4 w-4" aria-hidden="true" />
              <span>Upgrade to Pro</span>
            </UiButton>
            <UiButton
              v-if="status.has_customer"
              variant="secondary"
              :loading="busy"
              :disabled="!status.stripe_configured"
              @click="openPortal"
            >
              Manage subscription
            </UiButton>
          </div>
        </div>

        <p v-if="!status.stripe_configured" class="mt-3 text-xs text-[#62626B]">
          Set <code>STRIPE_SECRET_KEY</code>, <code>STRIPE_WEBHOOK_SECRET</code>, and
          <code>STRIPE_PRO_PRICE_ID</code> on the server to enable test-mode checkout. Plan changes
          only apply from verified webhooks.
        </p>

        <div class="mt-6 grid gap-4 sm:grid-cols-2">
          <div>
            <div class="mb-1 flex justify-between text-xs">
              <span class="font-medium text-[#18181B]">External projects</span>
              <span class="tabular-nums text-[#62626B]">
                {{ status.projects_used }} / {{ status.projects_limit }}
              </span>
            </div>
            <div class="h-2 overflow-hidden rounded-[4px] bg-[#E4E4E7]">
              <div
                class="h-full bg-[#2F54EB]"
                :style="{ width: `${Math.min(100, (status.projects_used / status.projects_limit) * 100)}%` }"
              />
            </div>
          </div>
          <div>
            <div class="mb-1 flex justify-between text-xs">
              <span class="font-medium text-[#18181B]">Runs this month</span>
              <span class="tabular-nums text-[#62626B]">
                {{ status.runs_used_this_month }} / {{ status.runs_limit_per_month }}
              </span>
            </div>
            <div class="h-2 overflow-hidden rounded-[4px] bg-[#E4E4E7]">
              <div
                class="h-full bg-[#2F54EB]"
                :style="{ width: `${Math.min(100, (status.runs_used_this_month / status.runs_limit_per_month) * 100)}%` }"
              />
            </div>
          </div>
        </div>
      </UiCard>
    </template>
  </div>
</template>
