<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ShieldCheck } from 'lucide-vue-next'
import UiButton from '@/components/ui/UiButton.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiInput from '@/components/ui/UiInput.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

const name = ref('')
const email = ref('')
const password = ref('')
const submitting = ref(false)
const error = ref('')

async function handleSubmit() {
  submitting.value = true
  error.value = ''
  try {
    await auth.signup({
      name: name.value,
      email: email.value,
      password: password.value,
    })
    await router.push('/app')
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Unable to create account.'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="flex min-h-screen flex-col items-center justify-center bg-[#FAFAF9] px-4 py-10">
    <div class="w-full max-w-sm space-y-6">
      <router-link to="/" class="flex items-center gap-2 text-sm font-semibold text-[#18181B]">
        <ShieldCheck class="h-5 w-5 text-[#2F54EB]" aria-hidden="true" />
        <span>PayParakh</span>
      </router-link>

      <UiCard padding="lg">
        <h1 class="text-xl font-semibold text-[#18181B]">Create account</h1>
        <p class="mt-1 text-sm text-[#62626B]">
          Start testing Stripe webhook delivery failures in test mode.
        </p>

        <form class="mt-5 space-y-4" @submit.prevent="handleSubmit">
          <div
            v-if="error"
            class="rounded-[6px] border border-[#F6C8C4] bg-[#FEF3F2] px-3 py-2 text-sm text-[#D92D20]"
            role="alert"
          >
            {{ error }}
          </div>

          <UiInput
            v-model="name"
            type="text"
            label="Name"
            placeholder="Your name"
            autocomplete="name"
            required
          />

          <UiInput
            v-model="email"
            type="email"
            label="Email"
            placeholder="you@company.com"
            autocomplete="email"
            required
          />

          <UiInput
            v-model="password"
            type="password"
            label="Password"
            placeholder="At least 8 characters"
            hint="Hashed with Argon2id before storing."
            autocomplete="new-password"
            required
          />

          <UiButton type="submit" variant="primary" full-width :loading="submitting">
            Create account
          </UiButton>
        </form>

        <div v-if="auth.googleAuthEnabled" class="mt-4 border-t border-[#E4E4E7] pt-4">
          <a href="/api/auth/google/login" class="block">
            <UiButton variant="secondary" full-width>Continue with Google</UiButton>
          </a>
        </div>
      </UiCard>

      <p class="text-left text-sm text-[#62626B]">
        Already have an account?
        <router-link to="/login" class="font-medium text-[#2F54EB] hover:underline">
          Sign in
        </router-link>
      </p>
    </div>
  </div>
</template>
