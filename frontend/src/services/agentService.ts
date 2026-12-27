import { api } from './api'
import { API_URL } from './api'

export interface AgentToolCall {
  name: string
  arguments: Record<string, unknown>
  status: string
  result?: unknown
  result_summary?: string
}

export interface AgentResponse {
  conversation_id: string
  reply: string
  tool_calls: AgentToolCall[]
  cart: Record<string, unknown> | null
  requires_confirmation: boolean
}

export class AgentRequestError extends Error {
  readonly retryAfterSeconds: number
  readonly conversationId?: string
  readonly retryAllowed: boolean

  constructor(
    message: string,
    retryAfterSeconds = 0,
    conversationId?: string,
    retryAllowed = true,
  ) {
    super(message)
    this.name = 'AgentRequestError'
    this.retryAfterSeconds = retryAfterSeconds
    this.conversationId = conversationId
    this.retryAllowed = retryAllowed
  }
}

function retryDelay(response: Response): number {
  const value = response.headers.get('Retry-After')
  if (!value) return 0
  const seconds = Number(value)
  if (Number.isFinite(seconds)) return Math.max(0, Math.ceil(seconds))
  const retryAt = Date.parse(value)
  return Number.isNaN(retryAt)
    ? 0
    : Math.max(0, Math.ceil((retryAt - Date.now()) / 1000))
}

function parseAgentResponse(value: unknown): AgentResponse {
  if (!value || typeof value !== 'object') {
    throw new Error('The assistant returned an invalid response. Please try again.')
  }

  const response = value as Partial<AgentResponse>
  if (typeof response.reply !== 'string' || typeof response.conversation_id !== 'string') {
    throw new Error('The assistant response was incomplete. Please try again.')
  }

  let reply = response.reply
  try {
    const parsedReply: unknown = JSON.parse(reply)
    if (parsedReply && typeof parsedReply === 'object') reply = ''
  } catch {
    // Conversational text is shown normally; structured results are rendered from tool calls.
  }

  return {
    conversation_id: response.conversation_id,
    reply,
    tool_calls: Array.isArray(response.tool_calls) ? response.tool_calls.filter(
      (tool): tool is AgentToolCall => Boolean(
        tool &&
        typeof tool.name === 'string' &&
        typeof tool.status === 'string' &&
        tool.arguments &&
        typeof tool.arguments === 'object' &&
        !Array.isArray(tool.arguments),
      ),
    ) : [],
    cart: response.cart && typeof response.cart === 'object' && !Array.isArray(response.cart)
      ? response.cart
      : null,
    requires_confirmation: response.requires_confirmation === true,
  }
}

export const agentService = {
  async send(message: string, conversationId?: string): Promise<AgentResponse> {
    const response = await api.post<unknown>('/api/agent/chat', {
      message,
      conversation_id: conversationId,
    })
    return parseAgentResponse(response.data)
  },
  async sendStream(
    message: string,
    conversationId: string | undefined,
    onEvent: (event: { type: 'tool'; tool: AgentToolCall } | { type: 'token'; text: string } | { type: 'done'; response: unknown } | { type: 'error'; message: string }) => void,
    retry = false,
  ): Promise<AgentResponse> {
    const token = localStorage.getItem('twiggy_token')
    const response = await fetch(`${API_URL}/api/agent/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ message, conversation_id: conversationId, retry }),
    })
    if (!response.ok) {
      const retryableStatuses = new Set([408, 425, 429, 500, 502, 503, 504])
      throw new AgentRequestError(
        'Twiggy could not complete that request. Please try again.',
        retryDelay(response),
        undefined,
        retryableStatuses.has(response.status),
      )
    }
    if (!response.body) {
      throw new Error('Streaming is unavailable for this assistant response.')
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let finalResponse: unknown = null
    while (true) {
      const { value, done } = await reader.read()
      buffer += decoder.decode(value || new Uint8Array(), { stream: !done })
      const frames = buffer.split('\n\n')
      buffer = frames.pop() || ''
      for (const frame of frames) {
        const line = frame.split('\n').find(item => item.startsWith('data: '))
        if (!line) continue
        try {
          const event = JSON.parse(line.slice(6)) as
            | { type: 'tool'; tool: AgentToolCall }
            | { type: 'token'; text: string }
            | { type: 'done'; response: unknown }
            | {
                type: 'error'
                message: string
                retry_after_seconds?: number
                conversation_id?: string
                retry_allowed?: boolean
              }
          onEvent(event)
          if (event.type === 'done') finalResponse = event.response
          if (event.type === 'error') {
            throw new AgentRequestError(
              event.message,
              event.retry_after_seconds || 0,
              event.conversation_id,
              event.retry_allowed !== false,
            )
          }
        } catch (error) {
          if (error instanceof Error) throw error
        }
      }
      if (done) break
    }
    if (!finalResponse) throw new Error('The assistant stream ended before a response was returned.')
    return parseAgentResponse(finalResponse)
  },
}
