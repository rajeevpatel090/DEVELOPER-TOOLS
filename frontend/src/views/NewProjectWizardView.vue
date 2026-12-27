<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowLeft, Check, CheckCircle2, Copy, PlugZap, ShieldCheck, XCircle } from 'lucide-vue-next'
import UiBadge from '@/components/ui/UiBadge.vue'
import UiButton from '@/components/ui/UiButton.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiInput from '@/components/ui/UiInput.vue'
import { api } from '@/lib/api'
import type { ConnectionTestResult, Project } from '@/types/api'

const router = useRouter()
const step = ref<1 | 2 | 3>(1)

const name = ref('')
const webhookUrl = ref('')
const checkUrl = ref('')
const checkToken = ref('')
const webhookSecret = ref('')
const formError = ref('')

const testing = ref(false)
const testResult = ref<ConnectionTestResult | null>(null)
const creating = ref(false)
const createdProject = ref<Project | null>(null)
const verifying = ref(false)
const verifyMessage = ref('')
const verifyOk = ref(false)
const copied = ref(false)

const liveKeyError = computed(() => {
  const secret = webhookSecret.value.toLowerCase()
  const token = checkToken.value.toLowerCase()
  return (
    secret.includes('sk_live_') ||
    secret.includes('rk_live_') ||
    token.includes('sk_live_') ||
    token.includes('rk_live_')
  )
})

function goToStep2() {
  formError.value = ''
  if (!name.value.trim() || !webhookUrl.value.trim() || !checkUrl.value.trim()) {
    formError.value = 'Fill in project name, webhook URL, and check URL.'
    return
  }
  if (!checkToken.value.trim() || checkToken.value.trim().length < 4) {
    formError.value = 'Enter a check token (at least 4 characters).'
    return
  }
  if (!webhookSecret.value.trim() || webhookSecret.value.trim().length < 8) {
    formError.value = 'Enter your Stripe test webhook signing secret (whsec_...).'
    return
  }
  if (liveKeyError.value) {
    formError.value = 'Live Stripe keys (sk_live_, rk_live_) are rejected. Use test mode only.'
    return
  }
  step.value = 2
}

async function runConnectionPreview() {
  testing.value = true
  testResult.value = null
  try {
    testResult.value = await api.testConnectionPreview({
      check_url: checkUrl.value.trim(),
      check_token: checkToken.value.trim(),
    })
  } catch (err) {
    testResult.value = {
      reachable: false,
      contract_valid: false,
      status_code: null,
      latency_ms: 0,
      sample_response: null,
      message: err instanceof Error ? err.message : 'Connection test failed.',
    }
  } finally {
    testing.value = false
  }
}

async function createAndContinue() {
  creating.value = true
  formError.value = ''
  try {
    createdProject.value = await api.createProject({
      name: name.value.trim(),
      webhook_url: webhookUrl.value.trim(),
      check_url: checkUrl.value.trim(),
      check_token: checkToken.value.trim(),
      webhook_secret: webhookSecret.value.trim(),
    })
    step.value = 3
  } catch (err) {
    formError.value = err instanceof Error ? err.message : 'Unable to create project.'
  } finally {
    creating.value = false
  }
}

async function copyToken() {
  if (!createdProject.value) return
  try {
    await navigator.clipboard.writeText(createdProject.value.verification_token)
    copied.value = true
    window.setTimeout(() => {
      copied.value = false
    }, 1500)
  } catch {
    // Ignore clipboard error.
  }
}

async function verifyNow() {
  if (!createdProject.value) return
  verifying.value = true
  verifyMessage.value = ''
  try {
    const res = await api.verifyDomain(createdProject.value.id)
    createdProject.value = res.project
    verifyOk.value = res.verified
    verifyMessage.value = res.message
  } catch (err) {
    verifyOk.value = false
    verifyMessage.value = err instanceof Error ? err.message : 'Verification failed.'
  } finally {
    verifying.value = false
  }
}
</script>

<template>
  <div class="max-w-2xl space-y-6">
    <div>
      <router-link
        to="/app/projects"
        class="inline-flex items-center gap-1.5 text-xs font-medium text-[#62626B] hover:text-[#18181B]"
      >
        <ArrowLeft class="h-3.5 w-3.5" aria-hidden="true" />
        <span>Back to projects</span>
      </router-link>
      <h1 class="mt-3 text-2xl font-semibold tracking-tight text-[#18181B]">
        New project wizard
      </h1>
      <p class="mt-1 text-sm text-[#62626B]">
        Configure your Stripe test endpoint, verify the check URL contract, and prove domain
        ownership.
      </p>
    </div>

    <!-- Step indicator -->
    <ol class="flex flex-wrap items-center gap-3 text-xs">
      <li
        class="flex items-center gap-2 font-medium"
        :class="step >= 1 ? 'text-[#2F54EB]' : 'text-[#62626B]'"
      >
        <span class="inline-flex h-5 w-5 items-center justify-center rounded-full border border-current tabular-nums">
          1
        </span>
        <span>Endpoints & secret</span>
      </li>
      <span class="text-[#D4D4D8]" aria-hidden="true">/</span>
      <li
        class="flex items-center gap-2 font-medium"
        :class="step >= 2 ? 'text-[#2F54EB]' : 'text-[#62626B]'"
      >
        <span class="inline-flex h-5 w-5 items-center justify-center rounded-full border border-current tabular-nums">
          2
        </span>
        <span>Test connection</span>
      </li>
      <span class="text-[#D4D4D8]" aria-hidden="true">/</span>
      <li
        class="flex items-center gap-2 font-medium"
        :class="step >= 3 ? 'text-[#2F54EB]' : 'text-[#62626B]'"
      >
        <span class="inline-flex h-5 w-5 items-center justify-center rounded-full border border-current tabular-nums">
          3
        </span>
        <span>Verify domain</span>
      </li>
    </ol>

    <!-- Step 1 -->
    <UiCard v-if="step === 1" padding="lg">
      <form class="space-y-4" @submit.prevent="goToStep2">
        <div
          v-if="formError"
          class="rounded-[6px] border border-[#F6C8C4] bg-[#FEF3F2] px-3 py-2 text-sm text-[#D92D20]"
          role="alert"
        >
          {{ formError }}
        </div>

        <UiInput
          v-model="name"
          label="Project name"
          placeholder="Checkout API staging"
          required
        />
        <UiInput
          v-model="webhookUrl"
          label="Webhook URL"
          placeholder="https://staging.yourapp.com/webhooks/stripe"
          hint="Must use HTTPS (localhost allowed only in local dev mode)."
          required
        />
        <UiInput
          v-model="checkUrl"
          label="Check URL"
          placeholder="https://staging.yourapp.com/api/payparakh/check"
          hint='GET {check_url}?payment_intent={id} with header X-PayChaos-Token returns {"orders": number, "status": "paid|refunded|none"}.'
          required
        />
        <UiInput
          v-model="checkToken"
          type="password"
          label="Check token"
          placeholder="Sent as X-PayChaos-Token header"
          hint="Encrypted at rest and never returned in full."
          required
        />
        <UiInput
          v-model="webhookSecret"
          type="password"
          label="Stripe test webhook secret"
          placeholder="whsec_..."
          :error="liveKeyError ? 'Live Stripe keys (sk_live_, rk_live_) are rejected.' : undefined"
          hint="Encrypted at rest. Test-mode secret only."
          required
        />

        <div class="flex justify-end pt-2">
          <UiButton type="submit" variant="primary" :disabled="liveKeyError">
            Continue to connection test
          </UiButton>
        </div>
      </form>
    </UiCard>

    <!-- Step 2 -->
    <UiCard v-else-if="step === 2" padding="lg">
      <div class="space-y-4">
        <div>
          <h2 class="text-base font-semibold text-[#18181B]">Test check URL connection</h2>
          <p class="mt-1 text-sm text-[#62626B]">
            Verify that your endpoint answers
            <code>GET {{ checkUrl }}?payment_intent=pi_payparakh_conn_test</code> with valid JSON.
          </p>
        </div>

        <div
          v-if="formError"
          class="rounded-[6px] border border-[#F6C8C4] bg-[#FEF3F2] px-3 py-2 text-sm text-[#D92D20]"
          role="alert"
        >
          {{ formError }}
        </div>

        <div>
          <UiButton variant="secondary" :loading="testing" @click="runConnectionPreview">
            <PlugZap class="h-4 w-4" aria-hidden="true" />
            <span>Test connection</span>
          </UiButton>
        </div>

        <div
          v-if="testResult"
          class="space-y-2 rounded-[6px] border p-4 text-sm"
          :class="
            testResult.contract_valid
              ? 'border-[#BBF0D1] bg-[#ECFDF3]/60'
              : 'border-[#F6C8C4] bg-[#FEF3F2]/70'
          "
          role="status"
        >
          <div class="flex items-center gap-2 font-medium text-[#18181B]">
            <CheckCircle2
              v-if="testResult.contract_valid"
              class="h-4 w-4 text-[#12A150]"
              aria-hidden="true"
            />
            <XCircle v-else class="h-4 w-4 text-[#D92D20]" aria-hidden="true" />
            <span>{{ testResult.message }}</span>
          </div>
          <p class="text-xs text-[#62626B] tabular-nums">
            Status: {{ testResult.status_code ?? 'No response' }} · Latency: {{ testResult.latency_ms }} ms
          </p>
          <pre
            v-if="testResult.sample_response"
            class="overflow-x-auto rounded-[6px] border border-[#E4E4E7] bg-white p-2.5 text-xs text-[#18181B]"
          ><code>{{ JSON.stringify(testResult.sample_response, null, 2) }}</code></pre>
        </div>

        <div class="flex flex-wrap items-center justify-between gap-2 border-t border-[#E4E4E7] pt-4">
          <UiButton variant="secondary" @click="step = 1">Back</UiButton>
          <UiButton variant="primary" :loading="creating" @click="createAndContinue">
            Save project & continue
          </UiButton>
        </div>
      </div>
    </UiCard>

    <!-- Step 3 -->
    <UiCard v-else-if="createdProject" padding="lg">
      <div class="space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-base font-semibold text-[#18181B]">Verify domain ownership</h2>
          <UiBadge :variant="createdProject.is_domain_verified ? 'pass' : 'neutral'">
            {{ createdProject.is_domain_verified ? 'Verified' : 'Pending' }}
          </UiBadge>
        </div>

        <p class="text-sm text-[#62626B]">
          Serve the exact verification token below before running any chaos tests against
          <code>{{ createdProject.domain }}</code>.
        </p>

        <div class="space-y-2 text-xs">
          <p class="font-medium text-[#18181B]">Verification URL</p>
          <code class="block break-all rounded-[6px] border border-[#E4E4E7] bg-[#FAFAF9] px-3 py-2 text-[#18181B]">
            https://{{ createdProject.domain }}{{ createdProject.verification_path }}
          </code>
        </div>

        <div class="space-y-2 text-xs">
          <div class="flex items-center justify-between">
            <p class="font-medium text-[#18181B]">Required file body</p>
            <button
              type="button"
              class="inline-flex items-center gap-1 font-medium text-[#2F54EB] hover:underline"
              @click="copyToken"
            >
              <Check v-if="copied" class="h-3.5 w-3.5 text-[#12A150]" aria-hidden="true" />
              <Copy v-else class="h-3.5 w-3.5" aria-hidden="true" />
              <span>{{ copied ? 'Copied' : 'Copy token' }}</span>
            </button>
          </div>
          <code class="block break-all rounded-[6px] border border-[#E4E4E7] bg-[#FAFAF9] px-3 py-2 text-[#18181B]">
            {{ createdProject.verification_token }}
          </code>
        </div>

        <p
          v-if="verifyMessage"
          class="text-sm"
          :class="verifyOk ? 'text-[#12A150]' : 'text-[#D92D20]'"
          role="status"
        >
          {{ verifyMessage }}
        </p>

        <div class="flex flex-wrap items-center justify-between gap-2 border-t border-[#E4E4E7] pt-4">
          <UiButton variant="secondary" :loading="verifying" @click="verifyNow">
            <ShieldCheck class="h-4 w-4" aria-hidden="true" />
            <span>Verify domain now</span>
          </UiButton>
          <UiButton variant="primary" @click="router.push('/app/projects')">
            Finish & view projects
          </UiButton>
        </div>
      </div>
    </UiCard>
  </div>
</template>
