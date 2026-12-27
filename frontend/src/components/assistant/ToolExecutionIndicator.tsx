import { Check, CircleAlert, LoaderCircle, Wrench } from 'lucide-react'
import type { AgentToolCall } from '../../services/agentService'

const toolLabels: Record<string, string> = {
  search_restaurants: 'Finding restaurants',
  get_menu: 'Opening menu',
  add_to_cart: 'Adding to your cart',
  view_cart: 'Checking your cart',
  preview_order: 'Preparing order preview',
  place_order: 'Placing your confirmed order',
  track_order: 'Checking order status',
  cancel_order: 'Cancelling order',
}

export default function ToolExecutionIndicator({ tools }: { tools: AgentToolCall[] }) {
  if (!tools.length) return null
  return (
    <div className="assistant-tool-list" aria-label="Assistant actions">
      {tools.map((tool, index) => {
        const failed = tool.status === 'failed' || tool.status === 'blocked'
        const Icon = failed ? CircleAlert : tool.status === 'completed' ? Check : LoaderCircle
        return (
          <div className={`assistant-tool ${failed ? 'failed' : 'completed'}`} key={`${tool.name}-${index}`}>
            <span className="assistant-tool-icon"><Icon size={13} /></span>
            <span>{toolLabels[tool.name] || 'Updating your order'}</span>
            <Wrench size={12} className="assistant-tool-mark" />
          </div>
        )
      })}
    </div>
  )
}
