import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { useCraneStore } from '../../store'

const STATUS_DOT: Record<string, string> = {
  available:   'bg-green-400',
  assigned:    'bg-teal-400',
  maintenance: 'bg-amber-400',
  breakdown:   'bg-red-400',
}

export default function CraneUtilizationPanel() {
  const { utilization } = useCraneStore()

  if (!utilization) {
    return <div className="text-center py-8 text-gray-600 text-sm">Loading crane data…</div>
  }

  const chartData = utilization.cranes.map((c) => ({
    name:           c.code,
    utilization:    c.utilization_pct,
    moves_per_hour: c.moves_per_hour,
    status:         c.status,
  }))

  return (
    <div>
      {/* Summary */}
      <div className="grid grid-cols-2 gap-3 mb-4">
        <div className="bg-purple-900/30 border border-purple-800 rounded-lg p-3 text-center">
          <div className="text-2xl font-bold text-white">{utilization.cranes_active}</div>
          <div className="text-xs text-gray-400">Active / {utilization.cranes_total}</div>
        </div>
        <div className="bg-indigo-900/30 border border-indigo-800 rounded-lg p-3 text-center">
          <div className="text-2xl font-bold text-white">{utilization.utilization_pct.toFixed(1)}%</div>
          <div className="text-xs text-gray-400">Fleet Utilization</div>
        </div>
      </div>

      {/* Bar chart */}
      <ResponsiveContainer width="100%" height={140}>
        <BarChart data={chartData} barSize={18}>
          <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#9ca3af' }} />
          <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: '#6b7280' }} unit="%" />
          <Tooltip
            contentStyle={{ background: '#111827', border: '1px solid #374151', borderRadius: 8 }}
            labelStyle={{ color: '#e5e7eb' }}
            formatter={(v: number) => [`${v.toFixed(1)}%`, 'Utilization']}
          />
          <Bar dataKey="utilization" radius={[4, 4, 0, 0]}>
            {chartData.map((entry, idx) => (
              <Cell
                key={idx}
                fill={
                  entry.status === 'breakdown'   ? '#ef4444' :
                  entry.status === 'maintenance' ? '#f59e0b' :
                  entry.utilization_pct > 80     ? '#14b8a6' :
                  entry.utilization_pct > 50     ? '#6366f1' :
                  '#4b5563'
                }
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>

      {/* Status legend */}
      <div className="mt-3 space-y-1 max-h-28 overflow-y-auto">
        {utilization.cranes.map((c) => (
          <div key={c.crane_id} className="flex items-center gap-2 text-xs">
            <span className={`w-2 h-2 rounded-full shrink-0 ${STATUS_DOT[c.status] ?? 'bg-gray-500'}`} />
            <span className="text-gray-300 font-mono w-16 shrink-0">{c.code}</span>
            <div className="flex-1 bg-gray-800 rounded-full h-1.5">
              <div
                className="h-1.5 rounded-full bg-teal-500"
                style={{ width: `${c.utilization_pct}%` }}
              />
            </div>
            <span className="text-gray-500 w-10 text-right">{c.utilization_pct.toFixed(0)}%</span>
          </div>
        ))}
      </div>
    </div>
  )
}
