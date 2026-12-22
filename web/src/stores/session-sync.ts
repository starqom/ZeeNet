export type SessionEvent =
  | { type: 'logout' }
  | { type: 'session-change' }

type SessionMessage = SessionEvent & { source: string }

const CHANNEL = 'zeenet-panel-session'
const TAB_ID =
  typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
    ? crypto.randomUUID()
    : Math.random().toString(36).slice(2) + Date.now().toString(36)

export function broadcastSession(event: SessionEvent) {
  if (typeof BroadcastChannel === 'undefined') return
  const channel = new BroadcastChannel(CHANNEL)
  channel.postMessage({ ...event, source: TAB_ID } satisfies SessionMessage)
  channel.close()
}

export function subscribeSession(onEvent: (event: SessionEvent) => void) {
  if (typeof BroadcastChannel === 'undefined') return () => {}
  const channel = new BroadcastChannel(CHANNEL)
  channel.onmessage = (message: MessageEvent) => {
    const event = message.data as SessionMessage | null
    if (!event || typeof event.source !== 'string' || event.source === TAB_ID)
      return
    if (event.type === 'logout' || event.type === 'session-change') {
      onEvent({ type: event.type })
    }
  }
  return () => channel.close()
}
