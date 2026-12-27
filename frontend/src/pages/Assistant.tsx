import { useEffect, useRef, useState } from 'react'
import { ArrowDown, Bot, RefreshCw, Send, ShoppingBag, Trash2, User } from 'lucide-react'
import toast from 'react-hot-toast'
import { AgentRequestError, agentService } from '../services/agentService'
import { getErrorMessage } from '../services/api'
import { useCart } from '../context/useCart'
import type { Restaurant } from '../types'
import CartSummary from '../components/assistant/CartSummary'
import ResponseRenderer from '../components/assistant/ResponseRenderer'
import AssistantMarkdown from '../components/assistant/AssistantMarkdown'

interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  trace?: Array<{ name: string; arguments: Record<string, unknown>; status: string; result?: unknown }>
  retryText?: string
  retryAt?: number
}

const greeting: ChatMessage = {
  role: 'assistant',
  content: 'I’m Twiggy. Tell me what you’re craving, where you are, or what you need to avoid. I’ll help you choose thoughtfully.',
}

function readSavedMessages(): ChatMessage[] {
  try {
    const saved = sessionStorage.getItem('twiggy_agent_messages')
    if (!saved) return [greeting]
    const parsed: unknown = JSON.parse(saved)
    if (!Array.isArray(parsed)) return [greeting]
    const valid = parsed.flatMap(item => {
      if (!item || typeof item !== 'object') return []
      const saved = item as Partial<ChatMessage>
      if ((saved.role !== 'user' && saved.role !== 'assistant') || typeof saved.content !== 'string') return []
      const hasProviderError = /(?:LLM provider returned an error|in_flight_budget_exhausted|OpenRouter.{0,40}\b(?:402|429|503)\b)/i.test(
        saved.content,
      )
      const trace = Array.isArray(saved.trace)
        ? saved.trace.filter(tool => Boolean(
          tool &&
          typeof tool.name === 'string' &&
          typeof tool.status === 'string' &&
          tool.arguments &&
          typeof tool.arguments === 'object' &&
          !Array.isArray(tool.arguments),
        ))
        : undefined
      return [{
        role: saved.role,
        content: hasProviderError
          ? 'This earlier AI request could not be completed. Your conversation is preserved; you can still ask Twiggy to show your cart.'
          : saved.content,
        trace,
        retryText: !hasProviderError && typeof saved.retryText === 'string' ? saved.retryText : undefined,
        retryAt: !hasProviderError && typeof saved.retryAt === 'number' ? saved.retryAt : undefined,
      }]
    })
    return valid.length ? valid : [greeting]
  } catch {
    return [greeting]
  }
}

export default function Assistant() {
  const [messages, setMessages] = useState<ChatMessage[]>(readSavedMessages)
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [confirmingOrder, setConfirmingOrder] = useState(false)
  const [loadingRestaurantId, setLoadingRestaurantId] = useState<string>()
  const messagesRef = useRef<HTMLDivElement>(null)
  const messageListRef = useRef<HTMLDivElement>(null)
  const shouldStickToLatest = useRef(true)
  const [showJumpToLatest, setShowJumpToLatest] = useState(false)
  const [retryClock, setRetryClock] = useState(0)
  const [conversationId, setConversationId] = useState<string>(() => {
    try {
      return sessionStorage.getItem('twiggy_agent_conversation_id') || ''
    } catch {
      return ''
    }
  })
  const { cart, refreshCart, setIsOpen } = useCart()

  useEffect(() => {
    const container = messagesRef.current
    if (!container) return
    if (shouldStickToLatest.current) {
      container.scrollTop = container.scrollHeight
      setShowJumpToLatest(false)
    } else {
      setShowJumpToLatest(true)
    }
  }, [messages, loading])

  useEffect(() => {
    const messageList = messageListRef.current
    const container = messagesRef.current
    if (!messageList || !container || !('ResizeObserver' in window)) return

    const observer = new ResizeObserver(() => {
      if (shouldStickToLatest.current) {
        container.scrollTop = container.scrollHeight
      } else {
        setShowJumpToLatest(true)
      }
    })
    observer.observe(messageList)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    try {
      sessionStorage.setItem('twiggy_agent_messages', JSON.stringify(messages))
    } catch {
      toast.error('Conversation history could not be saved in this browser session.')
    }
  }, [messages])

  useEffect(() => {
    const initializeClock = window.setTimeout(() => setRetryClock(Date.now()), 0)
    if (!messages.some(message => message.retryAt && message.retryAt > Date.now())) {
      return () => window.clearTimeout(initializeClock)
    }
    const timer = window.setInterval(() => {
      const now = Date.now()
      setRetryClock(now)
      if (!messages.some(message => message.retryAt && message.retryAt > now)) {
        window.clearInterval(timer)
      }
    }, 1000)
    return () => {
      window.clearTimeout(initializeClock)
      window.clearInterval(timer)
    }
  }, [messages])

  const send = async (
    text = input,
    isOrderConfirmation = false,
    retrying = false,
    retryAt?: number,
  ) => {
    const content = text.trim()
    if (!content || loading) return
    if (retrying && retryAt && Date.now() < retryAt) return
    shouldStickToLatest.current = true
    setShowJumpToLatest(false)
    if (!retrying) {
      setMessages(current => [...current, { role: 'user', content }])
    }
    setInput('')
    setLoading(true)
    setConfirmingOrder(isOrderConfirmation)
    try {
    let streamedReply = ''
    let streamedTools: ChatMessage['trace'] = []
    setMessages(current => [...current, { role: 'assistant', content: '' }])
    const response = await agentService.sendStream(
      content,
      conversationId || undefined,
      event => {
        if (event.type === 'token') {
          streamedReply += event.text
          setMessages(current => {
            const next = [...current]
            const assistantIndex = next.findLastIndex(message => message.role === 'assistant')
            if (assistantIndex >= 0) next[assistantIndex] = { role: 'assistant', content: streamedReply, trace: streamedTools }
            return next
          })
        }
        if (event.type === 'tool') {
          streamedTools = [...(streamedTools || []), event.tool]
          setMessages(current => {
            const next = [...current]
            const assistantIndex = next.findLastIndex(message => message.role === 'assistant')
            if (assistantIndex >= 0) {
              next[assistantIndex] = { ...next[assistantIndex], trace: streamedTools }
            }
            return next
          })
        }
      },
      retrying,
    )
      setConversationId(response.conversation_id)
      try {
        sessionStorage.setItem('twiggy_agent_conversation_id', response.conversation_id)
      } catch {
        toast.error('Conversation continuity is unavailable in this browser session.')
      }
      const cartChanged = response.cart || response.tool_calls.some(tool =>
        ['add_to_cart', 'view_cart', 'place_order'].includes(tool.name),
      )
      if (cartChanged) {
        try {
          await refreshCart()
        } catch {
          toast.error('Your message was received, but the cart could not be refreshed.')
        }
      }
      setMessages(current => {
        const next = [...current]
        const assistantIndex = next.findLastIndex(message => message.role === 'assistant')
        if (assistantIndex >= 0) next[assistantIndex] = {
          role: 'assistant',
          content: response.reply,
          trace: response.tool_calls,
        }
        return next
      })
    } catch (error) {
      const message = getErrorMessage(error)
      toast.error(message)
      const providerError = error instanceof AgentRequestError ? error : undefined
      if (providerError?.conversationId) {
        setConversationId(providerError.conversationId)
        try {
          sessionStorage.setItem(
            'twiggy_agent_conversation_id',
            providerError.conversationId,
          )
        } catch {
          toast.error('Conversation continuity is unavailable in this browser session.')
        }
      }
      if (providerError?.retryAllowed === false) {
        try {
          await refreshCart()
        } catch {
          toast.error('Please check your cart before repeating that request.')
        }
      }
      const retryAllowed = providerError?.retryAllowed === true
      const retryAt = providerError?.retryAfterSeconds
        ? Date.now() + providerError.retryAfterSeconds * 1000
        : undefined
      setRetryClock(Date.now())
      setMessages(current => {
        const next = [...current]
        const assistantIndex = next.findLastIndex(item => item.role === 'assistant')
        const failedMessage = {
          role: 'assistant' as const,
          content: message,
          retryText: retryAllowed ? content : undefined,
          retryAt,
        }
        if (assistantIndex >= 0) next[assistantIndex] = failedMessage
        else next.push(failedMessage)
        return next
      })
    } finally {
      setLoading(false)
      setConfirmingOrder(false)
    }
  }

  const viewMenu = async (restaurant: Restaurant) => {
    setLoadingRestaurantId(restaurant.id)
    try {
      await send(`Please use get_menu to retrieve the current menu for ${restaurant.name}, restaurant ID ${restaurant.id}.`)
    } finally {
      setLoadingRestaurantId(undefined)
    }
  }

  const confirmOrder = (highValueAcknowledged: boolean) => {
    const confirmation = highValueAcknowledged
      ? 'Yes, I explicitly confirm this order above ₹2,000. Place the order now.'
      : 'Yes, I confirm the order preview. Place the order now.'
    void send(confirmation, true)
  }

  const clearConversation = () => {
    shouldStickToLatest.current = true
    setShowJumpToLatest(false)
    setMessages([greeting])
    setConversationId('')
    try {
      sessionStorage.removeItem('twiggy_agent_messages')
      sessionStorage.removeItem('twiggy_agent_conversation_id')
    } catch {
      toast.error('Could not clear this browser session’s saved conversation.')
    }
  }

  const handleMessageScroll = () => {
    const container = messagesRef.current
    if (!container) return
    shouldStickToLatest.current =
      container.scrollHeight - container.scrollTop - container.clientHeight < 96
    if (shouldStickToLatest.current) setShowJumpToLatest(false)
  }

  const jumpToLatest = () => {
    const container = messagesRef.current
    if (!container) return
    shouldStickToLatest.current = true
    setShowJumpToLatest(false)
    container.scrollTo({ top: container.scrollHeight, behavior: 'smooth' })
  }

  const showLoadingIndicator = loading && !(
    messages[messages.length - 1]?.role === 'assistant' &&
    messages[messages.length - 1]?.content
  )

  return (
    <div className="chat-page">
      <aside className="chat-aside">
        <div className="chat-brand"><span><Bot size={20} /></span><div><strong>Twiggy</strong><small>Food concierge</small></div></div>
        <div className="suggestion-list"><span className="eyebrow">Try asking</span>{[
          'Find vegetarian food under ₹500',
          'Suggest something with paneer',
          'I want something less spicy',
          'Show my cart',
        ].map(prompt => <button key={prompt} onClick={() => send(prompt)}>{prompt}</button>)}</div>
        <CartSummary />
        <button className="clear-chat" onClick={clearConversation}><Trash2 size={16} />Clear conversation</button>
      </aside>
      <section className="chat-panel">
        <div className="chat-header">
          <div><span className="status-dot" /><span><strong>Twiggy Genie</strong><small>AI food assistant</small></span></div>
          <button className="chat-cart-button" onClick={() => setIsOpen(true)} aria-label="Open cart">
            <ShoppingBag size={17} />Cart{cart.items.length > 0 && <b>{cart.items.reduce((sum, item) => sum + item.quantity, 0)}</b>}
          </button>
        </div>
        <div className="chat-messages" ref={messagesRef} onScroll={handleMessageScroll}>
          <div className="chat-message-list" ref={messageListRef}>
            {messages.map((message, index) => (
              <div className={`chat-message ${message.role}`} key={index}>
                <div className="message-avatar">{message.role === 'assistant' ? <Bot size={18} /> : <User size={18} />}</div>
                <div className="message-content">
                  {message.content && <AssistantMarkdown text={message.content} />}
                  {message.retryText && (() => {
                    const seconds = message.retryAt
                      ? Math.max(0, Math.ceil((message.retryAt - retryClock) / 1000))
                      : 0
                    return <button
                      className="retry-message"
                      disabled={loading || seconds > 0}
                      onClick={() => void send(message.retryText, false, true, message.retryAt)}
                    >
                      <RefreshCw size={13} />{seconds > 0 ? `Retry in ${seconds}s` : 'Retry'}
                    </button>
                  })()}
                  {message.role === 'assistant' && <ResponseRenderer
                    tools={message.trace || []}
                    onViewMenu={viewMenu}
                    loadingRestaurantId={loadingRestaurantId}
                    isLoading={loading}
                    onShowMoreRestaurants={() => void send('Show more restaurants from my last search.')}
                    onConfirmOrder={confirmOrder}
                    confirmingOrder={confirmingOrder}
                  />}
                </div>
              </div>
            ))}
            {showLoadingIndicator && <div className="chat-message assistant"><div className="message-avatar"><Bot size={18} /></div><div className="typing"><span /><span /><span /></div><span className="typing-label">{confirmingOrder ? 'Confirming your order...' : loadingRestaurantId ? 'Loading menu...' : 'Finding the best options...'}</span></div>}
          </div>
          {showJumpToLatest && <button className="jump-to-latest" onClick={jumpToLatest}><ArrowDown size={15} />Jump to latest</button>}
        </div>
        <form className="chat-input" onSubmit={event => { event.preventDefault(); void send() }}>
          <input value={input} onChange={event => setInput(event.target.value)} placeholder="Ask for a dish, restaurant or order update…" />
          <button disabled={!input.trim() || loading} aria-label="Send message"><Send size={18} /></button>
        </form>
      </section>
    </div>
  )
}
