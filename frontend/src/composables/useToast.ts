import { ref } from 'vue'

export interface ToastItem {
  id: number
  title: string
  description?: string
  variant: 'neutral' | 'cobalt' | 'pass' | 'fail'
}

const toasts = ref<ToastItem[]>([])
let nextId = 1

export function useToast() {
  function dismiss(id: number) {
    toasts.value = toasts.value.filter((item) => item.id !== id)
  }

  function push(options: Omit<ToastItem, 'id'> & { durationMs?: number }) {
    const id = nextId++
    const item: ToastItem = {
      id,
      title: options.title,
      description: options.description,
      variant: options.variant,
    }
    toasts.value = [...toasts.value, item]
    const delay = options.durationMs ?? 3800
    if (delay > 0 && typeof window !== 'undefined') {
      window.setTimeout(() => dismiss(id), delay)
    }
    return id
  }

  return {
    toasts,
    push,
    dismiss,
  }
}
