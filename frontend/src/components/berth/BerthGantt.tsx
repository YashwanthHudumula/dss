import { useMemo } from 'react'
import { format, addHours, startOfHour } from 'date-fns'
import { useBerthStore, useVesselStore } from '../../store'
import type { BerthAllocation } from '../../types'

const STATUS_COLORS: Record<string, string> = {
  proposed:  'bg-blue-700/60 border-blue-500',
  confirmed: 'bg-teal-700/60 border-teal-500',
  active:    'bg-green-700/60 border-green-500',
  completed: 'bg-gray-700/40 border-gray-600',
  cancelled: 'bg-red-900/30 border-red-800 opacity-50',
}

const HORIZON_HOURS = 24
const BERTH_NAMES: Record<string, string> = {}

export default function BerthGantt() {
  const { allocations } = useBerthStore()
  const { vessels }     = useVesselStore()

  const vesselMap = useMemo(() =>
    Object.fromEntries(vessels.map((v) => [v.id, v.name])),
    [vessels],
  )

  const now    = useMemo(() => startOfHour(new Date()), [])
  const end    = useMemo(() => addHours(now, HORIZON_HOURS), [now])
  const hourMs = 3_600_000

  // Get unique berths from allocations
  const berths = useMemo(() => {
    const ids = [...new Set(allocations.map((a) => a.berth_id))]
    return ids
  }, [allocations])

  // Time axis labels
  const hours = useMemo(() =>
    Array.from({ length: HORIZON_HOURS + 1 }, (_, i) => addHours(now, i)),
    [now],
  )

  const toPercent = (dt: string) => {
    const ms    = new Date(dt).getTime() - now.getTime()
    const total = HORIZON_HOURS * hourMs
    return Math.max(0, Math.min(100, (ms / total) * 100))
  }

  const toWidthPercent = (start: string, end: string) => {
    const s   = new Date(start).getTime()
    const e   = new Date(end).getTime()
    const dur = Math.max(0, e - s)
    return Math.min(100 - toPercent(start), (dur / (HORIZON_HOURS * hourMs)) * 100)
  }

  const visible = (a: BerthAllocation) =>
    new Date(a.end_time) >= now && new Date(a.start_time) <= end

  if (berths.length === 0) {
    return (
      <div className="text-center py-12 text-gray-600 text-sm">
        No berth allocations in the next {HORIZON_HOURS}h.
        Run the optimizer to generate a schedule.
      </div>
    )
  }

  return (
    <div className="overflow-x-auto">
      {/* Time axis */}
      <div className="flex mb-2 ml-32">
        {hours.filter((_, i) => i % 4 === 0).map((h) => (
          <div
            key={h.toISOString()}
            className="text-xs text-gray-500 flex-1 text-center"
            style={{ width: `${(4 / HORIZON_HOURS) * 100}%` }}
          >
            {format(h, 'HH:mm')}
          </div>
        ))}
      </div>

      {/* Now indicator line */}
      <div className="relative">
        <div
          className="absolute top-0 bottom-0 w-px bg-teal-500/60 z-10"
          style={{ left: `calc(128px + ${(0 / HORIZON_HOURS) * (100 - 128 / 16)}%)` }}
        />

        {/* Berth rows */}
        <div className="space-y-2">
          {berths.map((berthId) => {
            const berthAllocs = allocations.filter(
              (a) => a.berth_id === berthId && visible(a)
            )
            return (
              <div key={berthId} className="flex items-center gap-2 h-10">
                <div className="w-28 shrink-0 text-right pr-2">
                  <span className="text-xs text-gray-400 font-mono truncate block">
                    {berthId.slice(0, 8)}…
                  </span>
                </div>
                <div className="flex-1 relative h-8 bg-gray-800 rounded overflow-hidden border border-gray-700">
                  {berthAllocs.map((a) => (
                    <div
                      key={a.id}
                      title={`${vesselMap[a.vessel_id] ?? a.vessel_id}\n${a.status}\n${format(new Date(a.start_time), 'HH:mm')} – ${format(new Date(a.end_time), 'HH:mm')}`}
                      className={`absolute top-0.5 bottom-0.5 rounded border text-xs flex items-center px-1 overflow-hidden cursor-pointer hover:brightness-110 transition-all ${STATUS_COLORS[a.status] ?? 'bg-gray-700'}`}
                      style={{
                        left:  `${toPercent(a.start_time)}%`,
                        width: `${toWidthPercent(a.start_time, a.end_time)}%`,
                      }}
                    >
                      <span className="truncate text-white/80 text-[10px]">
                        {vesselMap[a.vessel_id] ?? 'Vessel'}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {/* Legend */}
      <div className="flex gap-4 mt-3 flex-wrap">
        {Object.entries(STATUS_COLORS).map(([status, cls]) => (
          <div key={status} className="flex items-center gap-1">
            <div className={`w-3 h-3 rounded border ${cls}`} />
            <span className="text-xs text-gray-500 capitalize">{status}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
