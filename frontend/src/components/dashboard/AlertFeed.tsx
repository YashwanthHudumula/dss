import { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle, Info } from 'lucide-react'
import { formatDistanceToNow } from 'date-fns'
import { useBerthStore } from '../../store'
import { berthApi } from '../../api'

interface Alert {
  id:      string
  type:    'conflict' | 'info' | 'success'
  message: string
  time:    Date
}

export default function AlertFeed() {
  const { conflicts } = useBerthStore()
  const [alerts, setAlerts] = useState<Alert[]>([])

  useEffect(() => {
    const conflictAlerts: Alert[] = conflicts.map((c) => ({
      id:      c.proposed_allocation_id,
      type:    'conflict',
      message: `Berth conflict: proposed allocation overlaps confirmed booking`,
      time:    new Date(),
    }))
    setAlerts((prev) => {
      const existing = prev.filter((a) => a.type !== 'conflict')
      return [...conflictAlerts, ...existing].slice(0, 20)
    })
  }, [conflicts])

  const icon = (type: Alert['type']) => {
    if (type === 'conflict') return <AlertTriangle size={14} className="text-red-400 shrink-0 mt-0.5" />
    if (type === 'success')  return <CheckCircle   size={14} className="text-green-400 shrink-0 mt-0.5" />
    return <Info size={14} className="text-blue-400 shrink-0 mt-0.5" />
  }

  return (
    <div>
      <h2 className="text-sm font-semibold text-gray-300 mb-3 flex items-center gap-2">
        <AlertTriangle size={14} className="text-red-400" /> Alerts
        {alerts.length > 0 && (
          <span className="ml-auto text-xs bg-red-900 text-red-300 px-2 py-0.5 rounded-full">
            {alerts.length}
          </span>
        )}
      </h2>
      {alerts.length === 0 ? (
        <div className="text-center py-8 text-gray-600 text-sm">No active alerts</div>
      ) : (
        <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
          {alerts.map((a) => (
            <div
              key={a.id}
              className={`flex gap-2 p-2 rounded-lg text-xs border ${
                a.type === 'conflict'
                  ? 'bg-red-950/50 border-red-800 text-red-200'
                  : a.type === 'success'
                  ? 'bg-green-950/50 border-green-800 text-green-200'
                  : 'bg-blue-950/50 border-blue-800 text-blue-200'
              }`}
            >
              {icon(a.type)}
              <div className="flex-1 min-w-0">
                <p className="truncate">{a.message}</p>
                <p className="text-gray-500 mt-0.5">{formatDistanceToNow(a.time, { addSuffix: true })}</p>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
