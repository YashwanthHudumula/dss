import { useEffect, useRef, useCallback } from 'react'
import type { WSMessage } from '../types'

type Handler = (payload: unknown) => void

export function useWebSocket(clientId: string) {
  const ws = useRef<WebSocket | null>(null)
  const handlers = useRef<Map<string, Handler[]>>(new Map())
  const reconnectTimer = useRef<ReturnType<typeof setTimeout>>()

  const connect = useCallback(() => {
    const base = import.meta.env.VITE_WS_URL ?? 'ws://localhost:8000'
    const url  = `${base}/api/v1/ws/${clientId}`

    ws.current = new WebSocket(url)

    ws.current.onopen = () => {
      console.log('[WS] connected')
    }

    ws.current.onmessage = (e) => {
      try {
        const msg: WSMessage = JSON.parse(e.data)
        const list = handlers.current.get(msg.event) ?? []
        list.forEach((h) => h(msg.payload))
        // Also fire wildcard handlers
        ;(handlers.current.get('*') ?? []).forEach((h) => h(msg))
      } catch {
        // ignore malformed messages
      }
    }

    ws.current.onclose = () => {
      console.log('[WS] disconnected – reconnecting in 3s')
      reconnectTimer.current = setTimeout(connect, 3000)
    }

    ws.current.onerror = () => {
      ws.current?.close()
    }
  }, [clientId])

  useEffect(() => {
    connect()
    return () => {
      clearTimeout(reconnectTimer.current)
      ws.current?.close()
    }
  }, [connect])

  const on = useCallback((event: string, handler: Handler) => {
    const list = handlers.current.get(event) ?? []
    handlers.current.set(event, [...list, handler])
    return () => {
      handlers.current.set(
        event,
        (handlers.current.get(event) ?? []).filter((h) => h !== handler),
      )
    }
  }, [])

  const send = useCallback((data: unknown) => {
    if (ws.current?.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify(data))
    }
  }, [])

  return { on, send }
}
