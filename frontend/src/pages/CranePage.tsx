import { useEffect, useState } from 'react'
import { Activity, RefreshCw, Wrench } from 'lucide-react'
import { craneApi } from '../api'
import type { Crane, CraneUtilizationSummary } from '../types'
import StatusBadge from '../components/shared/StatusBadge'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'

const CRANE_TYPE_ICONS: Record<string, string> = {
  sts: '🏗️', rtg: '🔲', reach_stacker: '🔧', mobile: '🚛',
}

export default function CranePage() {
  const [cranes, setCranes]       = useState<Crane[]>([])
  const [util, setUtil]           = useState<CraneUtilizationSummary | null>(null)
  const [loading, setLoading]     = useState(true)

  const load = async () => {
    setLoading(true)
    const [c, u] = await Promise.all([craneApi.list(), craneApi.utilization()])
    setCranes(c)
    setUtil(u)
    setLoading(false)
  }

  const handleStatusChange = async (id: string, status: string) => {
    await craneApi.updateStatus(id, status)
    load()
  }

  useEffect(() => { load() }, [])

  const chartData = util?.cranes.map((c) => ({
    name: c.code, util: c.utilization_pct, status: c.status,
  })) ?? []

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Activity className="text-purple-400" size={20} />
          <h1 className="text-lg font-semibold text-white">Crane Management</h1>
          <span className="text-xs bg-gray-800 text-gray-400 px-2 py-0.5 rounded-full">{cranes.length} cranes</span>
        </div>
        <button onClick={load} className="flex items-center gap-2 text-sm text-gray-400 hover:text-white">
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} /> Refresh
        </button>
      </div>

      {/* Summary KPIs */}
      {util && (
        <div className="grid grid-cols-3 gap-4">
          <div className="bg-purple-900/30 border border-purple-800 rounded-xl p-4 text-center">
            <div className="text-2xl font-bold text-white">{util.cranes_active}</div>
            <div className="text-xs text-gray-400 mt-1">Active Cranes</div>
          </div>
          <div className="bg-indigo-900/30 border border-indigo-800 rounded-xl p-4 text-center">
            <div className="text-2xl font-bold text-white">{util.cranes_total}</div>
            <div className="text-xs text-gray-400 mt-1">Total Fleet</div>
          </div>
          <div className="bg-teal-900/30 border border-teal-800 rounded-xl p-4 text-center">
            <div className="text-2xl font-bold text-white">{util.utilization_pct.toFixed(1)}%</div>
            <div className="text-xs text-gray-400 mt-1">Fleet Utilization (24h)</div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Utilization chart */}
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-gray-300 mb-4">Utilization by Crane (24h)</h2>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={chartData} barSize={24}>
              <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#9ca3af' }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#6b7280' }} unit="%" />
              <Tooltip
                contentStyle={{ background: '#111827', border: '1px solid #374151', borderRadius: 8 }}
                formatter={(v: number) => [`${v.toFixed(1)}%`, 'Utilization']}
              />
              <Bar dataKey="util" radius={[4, 4, 0, 0]}>
                {chartData.map((d, i) => (
                  <Cell
                    key={i}
                    fill={
                      d.status === 'breakdown'   ? '#ef4444' :
                      d.status === 'maintenance' ? '#f59e0b' :
                      d.util > 70 ? '#14b8a6' : '#6366f1'
                    }
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Crane cards */}
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-gray-300 mb-4">Crane Status Control</h2>
          <div className="space-y-3 max-h-64 overflow-y-auto pr-1">
            {cranes.map((c) => (
              <div key={c.id} className="flex items-center gap-3 bg-gray-800 rounded-lg px-3 py-2.5 border border-gray-700">
                <span className="text-base">{CRANE_TYPE_ICONS[c.crane_type] ?? '🔧'}</span>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium text-white">{c.code}</span>
                    <StatusBadge status={c.status} />
                  </div>
                  <div className="text-xs text-gray-500 mt-0.5">{c.moves_per_hour} moves/hr · {c.crane_type.toUpperCase()}</div>
                </div>
                <select
                  value={c.status}
                  onChange={(e) => handleStatusChange(c.id, e.target.value)}
                  className="text-xs bg-gray-700 border border-gray-600 text-gray-300 rounded px-2 py-1"
                >
                  {['available', 'assigned', 'maintenance', 'breakdown'].map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Full crane table */}
      <div className="bg-gray-900 border border-gray-800 rounded-xl overflow-hidden">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-gray-800 bg-gray-800/50">
              {['Code', 'Name', 'Type', 'Moves/hr', 'Home Berth', 'Status', 'Last Maintenance'].map((h) => (
                <th key={h} className="text-left py-3 px-4 text-gray-400 font-medium">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-800">
            {cranes.map((c) => (
              <tr key={c.id} className="hover:bg-gray-800/40">
                <td className="py-3 px-4 text-white font-mono font-medium">{c.code}</td>
                <td className="py-3 px-4 text-gray-300">{c.name}</td>
                <td className="py-3 px-4 text-gray-400 uppercase">{c.crane_type}</td>
                <td className="py-3 px-4 text-gray-300">{c.moves_per_hour}</td>
                <td className="py-3 px-4 text-gray-500 font-mono">{c.home_berth_id?.slice(0, 8) ?? '—'}…</td>
                <td className="py-3 px-4"><StatusBadge status={c.status} /></td>
                <td className="py-3 px-4 text-gray-500">{c.last_maintenance ? new Date(c.last_maintenance).toLocaleDateString() : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
