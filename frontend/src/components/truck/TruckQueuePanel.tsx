import { useTruckStore } from '../../store'

const PRIORITY_LABELS: Record<number, { label: string; cls: string }> = {
  1: { label: 'URGENT',  cls: 'bg-red-900 text-red-200 border-red-700' },
  2: { label: 'HIGH',    cls: 'bg-orange-900 text-orange-200 border-orange-700' },
  3: { label: 'HIGH',    cls: 'bg-orange-900 text-orange-200 border-orange-700' },
  4: { label: 'MED',     cls: 'bg-amber-900 text-amber-200 border-amber-700' },
  5: { label: 'MED',     cls: 'bg-amber-900 text-amber-200 border-amber-700' },
}

export default function TruckQueuePanel() {
  const { queueSnapshot } = useTruckStore()

  if (!queueSnapshot) {
    return <div className="text-center py-8 text-gray-600 text-sm">Loading queue…</div>
  }

  const { trucks_queued, trucks_at_gate, avg_wait_minutes, queue } = queueSnapshot

  return (
    <div>
      {/* Summary stats */}
      <div className="grid grid-cols-3 gap-3 mb-4">
        {[
          { label: 'Queued',    value: trucks_queued,              color: 'amber' },
          { label: 'At Gate',   value: trucks_at_gate,             color: 'blue' },
          { label: 'Avg Wait',  value: `${avg_wait_minutes.toFixed(0)}m`, color: avg_wait_minutes > 30 ? 'red' : 'green' },
        ].map(({ label, value, color }) => (
          <div key={label} className={`rounded-lg p-3 bg-${color}-900/30 border border-${color}-800 text-center`}>
            <div className="text-xl font-bold text-white">{value}</div>
            <div className="text-xs text-gray-400">{label}</div>
          </div>
        ))}
      </div>

      {/* Queue list */}
      {queue.length === 0 ? (
        <div className="text-center py-6 text-gray-600 text-sm">Queue is empty</div>
      ) : (
        <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
          {queue.map((item, idx) => {
            const p    = PRIORITY_LABELS[item.priority] ?? { label: 'LOW', cls: 'bg-gray-700 text-gray-300 border-gray-600' }
            const wait = item.wait_minutes
            return (
              <div
                key={item.trip_id}
                className="flex items-center gap-3 bg-gray-800 rounded-lg px-3 py-2 border border-gray-700"
              >
                <span className="text-xs text-gray-500 w-5 text-right font-mono">{idx + 1}</span>
                <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${p.cls}`}>
                  {p.label}
                </span>
                <span className="text-xs text-gray-300 font-mono flex-1 truncate">
                  {item.truck_id.slice(0, 8)}…
                </span>
                <span className="text-xs text-gray-400">{item.containers} ctn</span>
                <span className={`text-xs font-medium ${wait > 30 ? 'text-red-400' : 'text-gray-400'}`}>
                  {wait}m
                </span>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
