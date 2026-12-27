<script setup lang="ts">
import { ref } from 'vue'
import {
  ArrowRight,
  Check,
  ChevronDown,
  Clock,
  Copy,
  Layers,
  Menu,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  X,
} from 'lucide-vue-next'
import HeroDemoTimeline from '@/components/HeroDemoTimeline.vue'
import UiBadge from '@/components/ui/UiBadge.vue'
import UiButton from '@/components/ui/UiButton.vue'
import UiCard from '@/components/ui/UiCard.vue'

const mobileNavOpen = ref(false)

const steps = [
  {
    number: '1',
    title: 'Connect a test endpoint',
    description:
      'Add your staging webhook URL, a read-only check URL, and your Stripe test signing secret. Verify domain ownership with a single well-known text file.',
  },
  {
    number: '2',
    title: 'Run bad delivery scenarios',
    description:
      'PayParakh sends signed payment_intent.succeeded and charge.refunded events that arrive duplicated, out of order, in parallel, delayed, or badly signed.',
  },
  {
    number: '3',
    title: 'Fix gaps and verify again',
    description:
      'Inspect every delivery payload, response, and resulting order count. Apply the suggested fix code and compare your before and after runs.',
  },
]

const scenarios = [
  {
    icon: Copy,
    title: 'Same event 5 times',
    description: 'Replays the identical Stripe event ID sequentially to catch missing idempotency.',
    rule: 'Pass rule: exactly 1 order created.',
  },
  {
    icon: RefreshCw,
    title: 'Refund arrives before success',
    description: 'Delivers charge.refunded before payment_intent.succeeded to expose ordering bugs.',
    rule: 'Pass rule: final order status is refunded.',
  },
  {
    icon: Layers,
    title: '10 parallel deliveries',
    description: 'Fires 10 identical copies at once to catch check-then-insert race conditions.',
    rule: 'Pass rule: exactly 1 order created.',
  },
  {
    icon: Clock,
    title: 'First delivery delayed, then retried',
    description: 'Delays the initial attempt and retries to verify timeout handling and deduplication.',
    rule: 'Pass rule: exactly 1 order created.',
  },
  {
    icon: ShieldAlert,
    title: 'Wrong signature and old timestamp',
    description: 'Sends a tampered v1 HMAC signature and a stale timestamp outside the 300s window.',
    rule: 'Pass rule: 4xx response and 0 orders.',
  },
]

const plans = [
  {
    name: 'Free',
    price: '$0',
    period: 'per month',
    description: 'Try the chaos suite on the built-in demo shop and your first staging endpoint.',
    features: [
      '1 project',
      '20 runs per month',
      'Built-in demo shop runs do not count',
      'Full delivery payloads and rule-based fixes',
    ],
    cta: 'Start free',
    to: '/signup',
    primary: false,
  },
  {
    name: 'Pro',
    price: 'Test mode',
    period: 'Stripe test checkout',
    description: 'For teams testing multiple services and comparing fixes across deploys.',
    features: [
      '10 projects',
      '500 runs per month',
      'Built-in demo shop runs do not count',
      'Before/after run comparison and share links',
    ],
    cta: 'Get started',
    to: '/signup',
    primary: true,
  },
]

const faqs = [
  {
    question: 'Does PayParakh accept live Stripe API keys?',
    answer:
      'No. Live keys (sk_live_, rk_live_) are explicitly rejected. PayParakh is designed for staging and test-mode webhooks only.',
  },
  {
    question: 'How do you stop someone from testing a domain they do not own?',
    answer:
      'Before any external run is allowed, the target domain must serve a verification token at /.well-known/paychaos-verify.txt. Outbound requests also enforce HTTPS, DNS IP validation, no redirects, and a 10-second timeout.',
  },
  {
    question: 'What does the check URL need to return?',
    answer:
      'Expose a GET endpoint that accepts ?payment_intent={id} and verifies header X-PayChaos-Token, returning {"orders": number, "status": "paid|refunded|none"}.',
  },
  {
    question: 'How are webhook signing secrets protected?',
    answer:
      'Project webhook secrets are encrypted at rest, never logged, and never sent back in full to the browser.',
  },
  {
    question: 'Do I need to set up an app first to try it?',
    answer:
      'No. A built-in demo shop with both a buggy mode and a fixed mode lets you run all five failure scenarios immediately without touching your own server.',
  },
]

function closeMobileNav() {
  mobileNavOpen.value = false
}
</script>

<template>
  <div class="min-h-screen bg-[#FAFAF9] text-[#18181B]">
    <a
      href="#main-content"
      class="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-[6px] focus:bg-[#2F54EB] focus:px-3 py-2 focus:text-sm focus:font-medium focus:text-white"
    >
      Skip to content
    </a>

    <!-- Header -->
    <header class="sticky top-0 z-30 border-b border-[#E4E4E7] bg-white">
      <div class="mx-auto flex h-14 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <router-link to="/" class="flex items-center gap-2 text-sm font-semibold text-[#18181B]">
          <ShieldCheck class="h-5 w-5 shrink-0 text-[#2F54EB]" aria-hidden="true" />
          <span>PayParakh</span>
        </router-link>

        <nav class="hidden items-center gap-6 text-sm text-[#62626B] md:flex" aria-label="Main">
          <a href="#how-it-works" class="hover:text-[#18181B]">How it works</a>
          <a href="#scenarios" class="hover:text-[#18181B]">Scenarios</a>
          <a href="#pricing" class="hover:text-[#18181B]">Pricing</a>
          <a href="#faq" class="hover:text-[#18181B]">FAQ</a>
          <router-link to="/design-system" class="hover:text-[#18181B]">UI kit</router-link>
        </nav>

        <div class="hidden items-center gap-2 md:flex">
          <router-link to="/login">
            <UiButton variant="ghost" size="sm">Sign in</UiButton>
          </router-link>
          <router-link to="/signup">
            <UiButton variant="primary" size="sm">
              <span>Start free</span>
              <ArrowRight class="h-3.5 w-3.5" aria-hidden="true" />
            </UiButton>
          </router-link>
        </div>

        <button
          type="button"
          class="inline-flex rounded-[6px] p-1.5 text-[#18181B] hover:bg-[#F4F4F5] md:hidden"
          :aria-expanded="mobileNavOpen"
          aria-label="Toggle menu"
          @click="mobileNavOpen = !mobileNavOpen"
        >
          <X v-if="mobileNavOpen" class="h-5 w-5" aria-hidden="true" />
          <Menu v-else class="h-5 w-5" aria-hidden="true" />
        </button>
      </div>

      <div
        v-if="mobileNavOpen"
        class="border-t border-[#E4E4E7] bg-white px-4 py-3 md:hidden"
      >
        <nav class="flex flex-col gap-2 text-sm text-[#62626B]" aria-label="Mobile">
          <a href="#how-it-works" class="py-1.5 hover:text-[#18181B]" @click="closeMobileNav">How it works</a>
          <a href="#scenarios" class="py-1.5 hover:text-[#18181B]" @click="closeMobileNav">Scenarios</a>
          <a href="#pricing" class="py-1.5 hover:text-[#18181B]" @click="closeMobileNav">Pricing</a>
          <a href="#faq" class="py-1.5 hover:text-[#18181B]" @click="closeMobileNav">FAQ</a>
          <router-link to="/design-system" class="py-1.5 hover:text-[#18181B]" @click="closeMobileNav">
            UI kit
          </router-link>
          <router-link to="/login" class="py-1.5 font-medium text-[#18181B]" @click="closeMobileNav">
            Sign in
          </router-link>
          <router-link to="/signup" class="py-1.5 font-medium text-[#2F54EB]" @click="closeMobileNav">
            Start free
          </router-link>
        </nav>
      </div>
    </header>

    <main id="main-content">
      <!-- Hero -->
      <section class="border-b border-[#E4E4E7] bg-[#FAFAF9]">
        <div class="mx-auto grid max-w-6xl gap-10 px-4 py-12 sm:px-6 sm:py-16 lg:grid-cols-12 lg:items-start lg:gap-12 lg:px-8 lg:py-20">
          <div class="space-y-5 text-left lg:col-span-5">
            <UiBadge variant="cobalt">Stripe webhook resilience testing</UiBadge>
            <h1 class="text-3xl font-semibold tracking-tight text-[#18181B] sm:text-4xl lg:leading-[1.15]">
              Find where your payments break before your customers do
            </h1>
            <p class="max-w-lg text-base leading-relaxed text-[#62626B]">
              PayParakh sends signed test Stripe events — duplicated, reordered, parallel, delayed,
              and badly signed — checks your resulting order state, scores resilience, and shows
              you the exact fix.
            </p>
            <div class="flex flex-wrap items-center gap-3 pt-1">
              <router-link to="/signup">
                <UiButton variant="primary" size="lg">
                  <span>Start free</span>
                  <ArrowRight class="h-4 w-4" aria-hidden="true" />
                </UiButton>
              </router-link>
              <a href="#how-it-works">
                <UiButton variant="secondary" size="lg">How it works</UiButton>
              </a>
            </div>
            <p class="text-xs text-[#62626B]">
              Built for Stripe test mode only. Live API keys are rejected automatically.
            </p>
          </div>

          <div class="min-w-0 lg:col-span-7">
            <HeroDemoTimeline />
          </div>
        </div>
      </section>

      <!-- How it works -->
      <section id="how-it-works" class="border-b border-[#E4E4E7] bg-white">
        <div class="mx-auto max-w-6xl px-4 py-14 sm:px-6 lg:px-8 lg:py-16">
          <div class="max-w-2xl text-left">
            <h2 class="text-2xl font-semibold tracking-tight text-[#18181B]">How it works</h2>
            <p class="mt-2 text-sm leading-relaxed text-[#62626B]">
              Three steps to verify your webhook handler against the delivery failures Stripe warns
              about in production.
            </p>
          </div>

          <div class="mt-8 grid gap-5 md:grid-cols-3">
            <UiCard v-for="step in steps" :key="step.number" padding="md">
              <span class="inline-flex h-6 w-6 items-center justify-center rounded-[6px] border border-[#C7D4FA] bg-[#EEF2FF] text-xs font-semibold text-[#2F54EB] tabular-nums">
                {{ step.number }}
              </span>
              <h3 class="mt-3 text-base font-semibold text-[#18181B]">{{ step.title }}</h3>
              <p class="mt-1.5 text-sm leading-relaxed text-[#62626B]">{{ step.description }}</p>
            </UiCard>
          </div>
        </div>
      </section>

      <!-- 5 failure scenarios -->
      <section id="scenarios" class="border-b border-[#E4E4E7] bg-[#FAFAF9]">
        <div class="mx-auto max-w-6xl px-4 py-14 sm:px-6 lg:px-8 lg:py-16">
          <div class="max-w-2xl text-left">
            <h2 class="text-2xl font-semibold tracking-tight text-[#18181B]">
              Five failure scenarios
            </h2>
            <p class="mt-2 text-sm leading-relaxed text-[#62626B]">
              Each scenario sends real HMAC-SHA256 signed Stripe payloads and verifies the final
              state returned by your check endpoint.
            </p>
          </div>

          <div class="mt-8 overflow-hidden rounded-[6px] border border-[#E4E4E7] bg-white">
            <div
              v-for="item in scenarios"
              :key="item.title"
              class="flex flex-col gap-3 border-b border-[#E4E4E7] p-5 last:border-b-0 sm:flex-row sm:items-start sm:justify-between"
            >
              <div class="flex items-start gap-3">
                <component
                  :is="item.icon"
                  class="mt-0.5 h-4 w-4 shrink-0 text-[#2F54EB]"
                  aria-hidden="true"
                />
                <div class="text-left">
                  <h3 class="text-sm font-semibold text-[#18181B]">{{ item.title }}</h3>
                  <p class="mt-1 text-sm text-[#62626B]">{{ item.description }}</p>
                </div>
              </div>
              <p class="shrink-0 pl-7 text-xs font-medium text-[#18181B] sm:pl-0 sm:text-right">
                {{ item.rule }}
              </p>
            </div>
          </div>
        </div>
      </section>

      <!-- Pricing -->
      <section id="pricing" class="border-b border-[#E4E4E7] bg-white">
        <div class="mx-auto max-w-6xl px-4 py-14 sm:px-6 lg:px-8 lg:py-16">
          <div class="max-w-2xl text-left">
            <h2 class="text-2xl font-semibold tracking-tight text-[#18181B]">Pricing</h2>
            <p class="mt-2 text-sm leading-relaxed text-[#62626B]">
              Simple monthly limits. Built-in demo shop runs never count toward your quota.
            </p>
          </div>

          <div class="mt-8 grid gap-5 md:grid-cols-2">
            <UiCard
              v-for="plan in plans"
              :key="plan.name"
              padding="lg"
              :class="plan.primary ? 'border-[#2F54EB]' : ''"
            >
              <div class="flex items-baseline justify-between gap-3">
                <h3 class="text-lg font-semibold text-[#18181B]">{{ plan.name }}</h3>
                <UiBadge v-if="plan.primary" variant="cobalt">Test mode</UiBadge>
              </div>
              <div class="mt-3 flex items-baseline gap-2">
                <span class="text-3xl font-semibold text-[#18181B] tabular-nums">{{ plan.price }}</span>
                <span class="text-xs text-[#62626B]">{{ plan.period }}</span>
              </div>
              <p class="mt-2 text-sm text-[#62626B]">{{ plan.description }}</p>

              <ul class="mt-5 space-y-2.5 text-sm text-[#18181B]">
                <li v-for="feat in plan.features" :key="feat" class="flex items-start gap-2">
                  <Check class="mt-0.5 h-4 w-4 shrink-0 text-[#2F54EB]" aria-hidden="true" />
                  <span>{{ feat }}</span>
                </li>
              </ul>

              <div class="mt-6">
                <router-link :to="plan.to">
                  <UiButton :variant="plan.primary ? 'primary' : 'secondary'" full-width>
                    {{ plan.cta }}
                  </UiButton>
                </router-link>
              </div>
            </UiCard>
          </div>
        </div>
      </section>

      <!-- FAQ -->
      <section id="faq" class="border-b border-[#E4E4E7] bg-[#FAFAF9]">
        <div class="mx-auto max-w-6xl px-4 py-14 sm:px-6 lg:px-8 lg:py-16">
          <div class="max-w-2xl text-left">
            <h2 class="text-2xl font-semibold tracking-tight text-[#18181B]">
              Frequently asked questions
            </h2>
          </div>

          <div class="mt-8 max-w-3xl divide-y divide-[#E4E4E7] rounded-[6px] border border-[#E4E4E7] bg-white">
            <details v-for="item in faqs" :key="item.question" class="group px-5 py-4 text-left">
              <summary class="flex cursor-pointer list-none items-center justify-between gap-4 text-sm font-medium text-[#18181B]">
                <span>{{ item.question }}</span>
                <ChevronDown
                  class="h-4 w-4 shrink-0 text-[#62626B] transition-transform group-open:rotate-180"
                  aria-hidden="true"
                />
              </summary>
              <p class="mt-2.5 text-sm leading-relaxed text-[#62626B]">{{ item.answer }}</p>
            </details>
          </div>
        </div>
      </section>
    </main>

    <!-- Simple light footer -->
    <footer class="bg-white">
      <div class="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-8 text-left text-xs text-[#62626B] sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
        <div class="flex items-center gap-2 font-medium text-[#18181B]">
          <ShieldCheck class="h-4 w-4 text-[#2F54EB]" aria-hidden="true" />
          <span>PayParakh</span>
          <span class="font-normal text-[#62626B]">— Stripe webhook resilience testing</span>
        </div>
        <div class="flex flex-wrap items-center gap-5">
          <a href="#how-it-works" class="hover:text-[#18181B]">How it works</a>
          <a href="#scenarios" class="hover:text-[#18181B]">Scenarios</a>
          <a href="#pricing" class="hover:text-[#18181B]">Pricing</a>
          <router-link to="/design-system" class="hover:text-[#18181B]">UI kit</router-link>
        </div>
      </div>
    </footer>
  </div>
</template>
