import { useRealtimeStatus, type ConnectionStatus } from "../services/realtime"

const appearance: Record<ConnectionStatus, { label: string; ring: string; dot: string }> = {
  connected: {
    label: "Live: connected",
    ring: "ring-emerald-500",
    dot: "bg-emerald-500",
  },
  connecting: {
    label: "Live: connecting…",
    ring: "ring-amber-500",
    dot: "bg-amber-500 animate-pulse",
  },
  down: {
    label: "Live: down",
    ring: "ring-red-500",
    dot: "bg-red-500",
  },
}

/** Dashboard WebSocket status (WS /api/ws). When down, screens fall back to polling. */
export default function ConnectionBadge() {
  const status = useRealtimeStatus()
  const { label, ring, dot } = appearance[status]

  return (
    <span
      title="Dashboard live connection (WebSocket /api/ws)"
      className={`flex items-center gap-2 rounded-full px-3 py-1 text-sm ring-2 ${ring}`}
    >
      <span className={`h-2 w-2 rounded-full ${dot}`} />
      {label}
    </span>
  )
}
