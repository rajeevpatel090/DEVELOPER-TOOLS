<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Check, Copy, MessageSquare, Send, Square, Trash2, X } from 'lucide-vue-next'
import UiButton from '@/components/ui/UiButton.vue'
import { renderSafeTextHtml, splitMarkdownBlocks } from '@/lib/markdown'
import { useAuthStore } from '@/stores/auth'

interface ChatItem {
  id: string
  role: 'user' | 'assistant'
  content: string
}

const route = useRoute()
const auth = useAuthStore()

const open = ref(false)
const input = ref('')
const messages = ref<ChatItem[]>([])
const streaming = ref(false)
const error = ref('')
const copiedId = ref<string | null>(null)
const listEl = ref<HTMLElement | null>(null)
let abortController: AbortController | null = null

const currentRunId = computed(() => {
  if (route.name === 'run-detail' && typeof route.params.id === 'string') {
    return route.params.id
  }
  return null
})

function scrollToBottom() {
  nextTick(() => {
    if (listEl.value) {
      listEl.value.scrollTop = listEl.value.scrollHeight
    }
  })
}

async function loadHistory() {
  if (!auth.isAuthenticated) return
  try {
    const resp = await fetch('/api/chat/history', { credentials: 'include' })
    if (resp.ok) {
      const items = (await resp.json()) as Array<{ id: string; role: 'user' | 'assistant'; content: string }>
      messages.value = items
      scrollToBottom()
    }
  } catch {
    // Keep panel usable even if history fetch fails.
  }
}

watch(open, (isOpen) => {
  if (isOpen && messages.value.length === 0) {
    loadHistory()
  }
})

watch(
  () => auth.isAuthenticated,
  (signedIn) => {
    if (!signedIn) {
      messages.value = []
    }
  },
)

onMounted(() => {
  if (open.value) loadHistory()
})

function stopStream() {
  if (abortController) {
    abortController.abort()
    abortController = null
  }
  streaming.value = false
}

async function clearHistory() {
  stopStream()
  messages.value = []
  error.value = ''
  if (auth.isAuthenticated) {
    try {
      const match = document.cookie.match(/(?:^|; )pp_csrf=([^;]*)/)
      await fetch('/api/chat/history', {
        method: 'DELETE',
        credentials: 'include',
        headers: match ? { 'X-CSRF-Token': decodeURIComponent(match[1]) } : {},
      })
    } catch {
      // Ignore clear failure.
    }
  }
}

async function copyCode(key: string, text: string) {
  try {
    await navigator.clipboard.writeText(text)
    copiedId.value = key
    window.setTimeout(() => {
      if (copiedId.value === key) copiedId.value = null
    }, 1500)
  } catch {
    // Ignore clipboard error.
  }
}

async function sendMessage(preset?: string) {
  const text = (preset ?? input.value).trim()
  if (!text || streaming.value) return
  if (!preset) input.value = ''
  error.value = ''

  messages.value.push({ id: `u-${Date.now()}`, role: 'user', content: text })
  const assistantId = `a-${Date.now()}`
  messages.value.push({ id: assistantId, role: 'assistant', content: '' })
  scrollToBottom()

  abortController = new AbortController()
  streaming.value = true

  try {
    const match = document.cookie.match(/(?:^|; )pp_csrf=([^;]*)/)
    const headers: Record<string, string> = { 'Content-Type': 'application/json' }
    if (match) headers['X-CSRF-Token'] = decodeURIComponent(match[1])

    const resp = await fetch('/api/chat/stream', {
      method: 'POST',
      credentials: 'include',
      headers,
      signal: abortController.signal,
      body: JSON.stringify({
        message: text,
        run_id: currentRunId.value,
      }),
    })

    if (!resp.ok || !resp.body) {
      let msg = `Assistant unavailable (${resp.status}).`
      try {
        const errJson = await resp.json()
        if (errJson?.error?.message) msg = String(errJson.error.message)
      } catch {
        // Keep status message.
      }
      error.value = msg
      messages.value = messages.value.filter((m) => m.id !== assistantId)
      return
    }

    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const chunks = buffer.split('\n\n')
      buffer = chunks.pop() ?? ''

      for (const chunk of chunks) {
        const eventLine = chunk.split('\n').find((l) => l.startsWith('event: '))
        const dataLine = chunk.split('\n').find((l) => l.startsWith('data: '))
        if (!dataLine) continue
        const ev = eventLine ? eventLine.slice(7).trim() : 'message'
        let data: Record<string, unknown> = {}
        try {
          data = JSON.parse(dataLine.slice(6)) as Record<string, unknown>
        } catch {
          continue
        }
        const target = messages.value.find((m) => m.id === assistantId)
        if (ev === 'token' && target && typeof data.text === 'string') {
          target.content += data.text
          scrollToBottom()
        } else if (ev === 'error' && typeof data.message === 'string') {
          error.value = data.message
          if (target && !target.content) {
            messages.value = messages.value.filter((m) => m.id !== assistantId)
          }
        }
      }
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      // Stopped by user.
    } else {
      error.value = 'Could not reach the AI assistant right now.'
    }
  } finally {
    streaming.value = false
    abortController = null
    scrollToBottom()
  }
}
</script>

<template>
  <!-- Floating launcher button on every screen -->
  <button
    v-if="!open"
    type="button"
    class="fixed bottom-4 right-4 z-40 inline-flex cursor-pointer items-center gap-2 rounded-[6px] border border-[#2F54EB] bg-[#2F54EB] px-3.5 py-2 text-sm font-medium text-white hover:bg-[#2341C4]"
    aria-label="Open AI webhook assistant"
    @click="open = true"
  >
    <MessageSquare class="h-4 w-4" aria-hidden="true" />
    <span>Ask assistant</span>
  </button>

  <!-- Side panel on desktop, full screen on mobile -->
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex justify-end bg-[#18181B]/20"
      role="dialog"
      aria-modal="true"
      aria-label="PayParakh AI assistant"
      @click.self="open = false"
    >
      <aside class="flex h-full w-full flex-col border-l border-[#E4E4E7] bg-white sm:max-w-md">
        <div class="flex h-14 items-center justify-between border-b border-[#E4E4E7] px-4">
          <div class="flex items-center gap-2">
            <MessageSquare class="h-4 w-4 text-[#2F54EB]" aria-hidden="true" />
            <span class="text-sm font-semibold text-[#18181B]">Webhook assistant</span>
          </div>
          <div class="flex items-center gap-1">
            <button
              type="button"
              class="rounded-[6px] p-1.5 text-[#62626B] hover:bg-[#F4F4F5] hover:text-[#18181B]"
              aria-label="Clear chat history"
              @click="clearHistory"
            >
              <Trash2 class="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              class="rounded-[6px] p-1.5 text-[#62626B] hover:bg-[#F4F4F5] hover:text-[#18181B]"
              aria-label="Close assistant"
              @click="open = false"
            >
              <X class="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>

        <div ref="listEl" class="flex-1 space-y-3 overflow-y-auto bg-[#FAFAF9] p-4">
          <div v-if="messages.length === 0" class="space-y-3 text-left">
            <p class="text-sm text-[#62626B]">
              Ask about PayParakh, Stripe signatures, idempotency, out-of-order refunds, or your
              own runs.
            </p>
            <div class="flex flex-wrap gap-2">
              <button
                v-if="currentRunId"
                type="button"
                class="rounded-[6px] border border-[#2F54EB] bg-[#EEF2FF] px-2.5 py-1.5 text-xs font-medium text-[#2F54EB] hover:bg-[#E0E7FF]"
                @click="sendMessage('Why did this fail?')"
              >
                Why did this fail?
              </button>
              <button
                type="button"
                class="rounded-[6px] border border-[#E4E4E7] bg-white px-2.5 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F4F4F5]"
                @click="sendMessage('How do I verify Stripe-Signature in FastAPI?')"
              >
                How do I verify Stripe-Signature?
              </button>
              <button
                type="button"
                class="rounded-[6px] border border-[#E4E4E7] bg-white px-2.5 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F4F4F5]"
                @click="sendMessage('How do I prevent duplicate orders from parallel webhooks?')"
              >
                Prevent duplicate orders
              </button>
            </div>
          </div>

          <div
            v-for="msg in messages"
            :key="msg.id"
            class="rounded-[6px] border p-3 text-left text-sm"
            :class="
              msg.role === 'user'
                ? 'ml-6 border-[#C7D4FA] bg-[#EEF2FF]/70 text-[#18181B]'
                : 'mr-2 border-[#E4E4E7] bg-white text-[#18181B]'
            "
          >
            <template v-if="msg.role === 'user'">
              <p class="whitespace-pre-wrap">{{ msg.content }}</p>
            </template>
            <template v-else>
              <template v-if="msg.content">
                <template
                  v-for="(block, bIdx) in splitMarkdownBlocks(msg.content)"
                  :key="`${msg.id}-${bIdx}`"
                >
                  <div
                    v-if="block.type === 'text'"
                    class="text-sm text-[#18181B]"
                    v-html="renderSafeTextHtml(block.content)"
                  />
                  <div
                    v-else
                    class="my-2 overflow-hidden rounded-[6px] border border-[#E4E4E7] bg-[#FAFAF9]"
                  >
                    <div class="flex items-center justify-between border-b border-[#E4E4E7] px-2.5 py-1 text-[11px] text-[#62626B]">
                      <span>{{ block.language }}</span>
                      <button
                        type="button"
                        class="inline-flex items-center gap-1 font-medium text-[#2F54EB] hover:underline"
                        @click="copyCode(`${msg.id}-${bIdx}`, block.content)"
                      >
                        <Check v-if="copiedId === `${msg.id}-${bIdx}`" class="h-3 w-3 text-[#12A150]" aria-hidden="true" />
                        <Copy v-else class="h-3 w-3" aria-hidden="true" />
                        <span>{{ copiedId === `${msg.id}-${bIdx}` ? 'Copied' : 'Copy' }}</span>
                      </button>
                    </div>
                    <pre class="overflow-x-auto p-2.5 text-xs text-[#18181B]"><code>{{ block.content }}</code></pre>
                  </div>
                </template>
              </template>
              <p v-else class="text-xs text-[#62626B]">Thinking...</p>
            </template>
          </div>

          <div
            v-if="error"
            class="rounded-[6px] border border-[#F6C8C4] bg-[#FEF3F2] px-3 py-2 text-xs text-[#D92D20]"
            role="alert"
          >
            {{ error }}
          </div>
        </div>

        <form
          class="border-t border-[#E4E4E7] bg-white p-3"
          @submit.prevent="sendMessage()"
        >
          <div class="flex items-end gap-2">
            <textarea
              v-model="input"
              rows="2"
              maxlength="1200"
              placeholder="Ask about Stripe webhooks..."
              class="min-w-0 flex-1 resize-none rounded-[6px] border border-[#E4E4E7] bg-white px-3 py-2 text-sm text-[#18181B] focus:border-[#2F54EB] focus:outline-none focus:ring-2 focus:ring-[#EEF2FF]"
              @keydown.enter.exact.prevent="sendMessage()"
            />
            <UiButton v-if="streaming" variant="danger" size="sm" @click="stopStream">
              <Square class="h-3.5 w-3.5" aria-hidden="true" />
              <span>Stop</span>
            </UiButton>
            <UiButton v-else type="submit" variant="primary" size="sm" :disabled="!input.trim()">
              <Send class="h-3.5 w-3.5" aria-hidden="true" />
            </UiButton>
          </div>
          <p class="mt-1.5 text-[11px] text-[#62626B]">
            {{
              auth.isAuthenticated
                ? currentRunId
                  ? 'Includes this run’s findings as untrusted data. Never sends secrets.'
                  : 'Chat history saved to your account. Never paste secrets.'
                : 'Signed-out mode: no account data, lower hourly limit.'
            }}
          </p>
        </form>
      </aside>
    </div>
  </Teleport>
</template>
