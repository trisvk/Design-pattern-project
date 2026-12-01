// Realtime dashboard channel (Phase 12).
// One shared WebSocket to WS /api/ws. Components subscribe to events and to
// the connection status. If the socket drops, it reconnects with backoff.

import { useSyncExternalStore } from "react"

export type RealtimeEvent = {
  type: string
  payload: unknown
}

export type RealtimeHandler = (event: RealtimeEvent) => void

export type ConnectionStatus = "connected" | "connecting" | "down"

// Same base URL as api.ts, http → ws (https → wss)
const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
const WS_URL = API_BASE_URL.replace(/^http/, "ws") + "/api/ws"

const handlers = new Set<RealtimeHandler>()
const statusListeners = new Set<() => void>()

let socket: WebSocket | null = null
let status: ConnectionStatus = "down"
let retryDelay = 1000
let retryTimer: number | undefined

function isWanted(): boolean {
  return handlers.size + statusListeners.size > 0
}

function setStatus(next: ConnectionStatus): void {
  status = next
  statusListeners.forEach((listener) => listener())
}

function connect(): void {
  if (socket || !isWanted()) return

  setStatus("connecting")
  const ws = new WebSocket(WS_URL)
  socket = ws

  ws.onopen = () => {
    retryDelay = 1000
    setStatus("connected")
  }

  ws.onmessage = (message) => {
    let event: RealtimeEvent
    try {
      event = JSON.parse(message.data)
    } catch {
      return // ignore anything that isn't JSON
    }
    handlers.forEach((handler) => handler(event))
  }

  ws.onclose = () => {
    socket = null
    setStatus("down")
    if (isWanted()) {
      retryTimer = window.setTimeout(connect, retryDelay)
      retryDelay = Math.min(retryDelay * 2, 10000) // 1s, 2s, 4s, 8s, 10s…
    }
  }
}

function closeIfUnused(): void {
  if (isWanted()) return
  window.clearTimeout(retryTimer)
  socket?.close()
}

/** Listen to server events. Returns an unsubscribe function. */
export function subscribeRealtime(handler: RealtimeHandler): () => void {
  handlers.add(handler)
  connect()
  return () => {
    handlers.delete(handler)
    closeIfUnused()
  }
}

/** Listen to connection status changes. Returns an unsubscribe function. */
export function subscribeStatus(listener: () => void): () => void {
  statusListeners.add(listener)
  connect()
  return () => {
    statusListeners.delete(listener)
    closeIfUnused()
  }
}

export function getStatus(): ConnectionStatus {
  return status
}

/** React hook: re-renders when the socket status changes. */
export function useRealtimeStatus(): ConnectionStatus {
  return useSyncExternalStore(subscribeStatus, getStatus)
}
