/**
 * Sanitised minimal markdown renderer.
 * Always escapes raw HTML before formatting, so untrusted output can never execute scripts.
 */

export interface MarkdownBlock {
  type: 'text' | 'code'
  content: string
  language?: string
}

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function formatInline(escaped: string): string {
  let out = escaped.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  out = out.replace(
    /`([^`]+)`/g,
    '<code class="rounded-[4px] bg-[#F4F4F5] px-1 py-0.5 text-[12px] text-[#18181B]">$1</code>',
  )
  return out
}

export function splitMarkdownBlocks(raw: string): MarkdownBlock[] {
  const blocks: MarkdownBlock[] = []
  const fenceRegex = /```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g
  let lastIndex = 0
  let match: RegExpExecArray | null

  while ((match = fenceRegex.exec(raw)) !== null) {
    if (match.index > lastIndex) {
      const textPart = raw.slice(lastIndex, match.index).trim()
      if (textPart) blocks.push({ type: 'text', content: textPart })
    }
    blocks.push({
      type: 'code',
      language: match[1] || 'text',
      content: match[2].replace(/\n$/, ''),
    })
    lastIndex = fenceRegex.lastIndex
  }

  const tail = raw.slice(lastIndex).trim()
  if (tail) blocks.push({ type: 'text', content: tail })
  return blocks
}

export function renderSafeTextHtml(rawText: string): string {
  const lines = escapeHtml(rawText).split('\n')
  const parts: string[] = []
  let inList = false

  for (const line of lines) {
    const trimmed = line.trim()
    if (!trimmed) {
      if (inList) {
        parts.push('</ul>')
        inList = false
      }
      continue
    }
    if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
      if (!inList) {
        parts.push('<ul class="my-1.5 list-disc space-y-1 pl-4">')
        inList = true
      }
      parts.push(`<li>${formatInline(trimmed.slice(2))}</li>`)
    } else {
      if (inList) {
        parts.push('</ul>')
        inList = false
      }
      parts.push(`<p class="my-1.5 leading-relaxed">${formatInline(trimmed)}</p>`)
    }
  }
  if (inList) parts.push('</ul>')
  return parts.join('')
}
