import { useEffect, useState } from 'react'
import { Anchor, RefreshCw } from 'lucide-react'
import { format } from 'date-fns'
import { berthApi, vesselApi } from '../api'
import type { Berth, BerthAllocation, Vessel } from '../types'
import StatusBadge from '../components/shared/StatusBadge'

export default function BerthPage() {
  const [berths, setBerths]           = useState<Berth[]>([])
  const [allocations, setAllocations] = useState<BerthAllocation[]>([])
  const [vessels, setVessels]         = useState<Record<string, Vessel>>({})
  const [loading, setLoading]         = useState(true)
  const [selected, setSelected]       = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    const [b, a, v] = await Promise.all([
      berthApi.list(),
      berthApi.allocations(),
      vesselApi.list(),
    ])
    setBerths(b)
    setAllocations(a)
    setVessels(Object.fromEntries(v.map((x) => [x.id, x])))
    setLoading(false)
  }

  useEffect(() => { load() }, [])

  const berthAllocs = (id: string) => allocations.filter((a) => a.berth_id === id)

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Anchor className="text-teal-400" size={20} />
          <h1 className="text-lg font-semibold text-white">Berth Management</h1>
          <span className="text-xs bg-gray-800 text-gray-400 px-2 py-0.5 rounded-full">{berths.length} berths</span>
        </div>
        <button onClick={load} className="flex items-center gap-2 text-sm text-gray-400 hover:text-white transition-colors">
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} /> Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Berth list */}
        <div className="space-y-3">
          {berths.map((b) => (
            <button
              key={b.id}
              onClick={() => setSelected(b.id === selected ? null : b.id)}
              className={`w-full text-left p-4 rounded-xl border transition-all ${
                selected === b.id
                  ? 'bg-teal-900/30 border-teal-700'
                  : 'bg-gray-900 border-gray-800 hover:border-gray-600'
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-semibold text-white">{b.code}</span>
                <span className={`text-xs px-2 py-0.5 rounded-full border ${b.is_active ? 'bg-green-900/40 text-green-300 border-green-700' : 'bg-gray-700 text-gray-400 border-gray-600'}`}>
                  {b.is_active ? 'Active' : 'Inactive'}
                </span>
              </div>
              <p className="text-xs text-gray-400 mb-2">{b.name}</p>
              <div className="grid grid-cols-2 gap-1 text-[11px] text-gray-500">
                <span>Length: {b.length_meters}m</span>
                <span>Depth: {b.depth_meters}m</span>
                <span>Max LOA: {b.max_vessel_loa}m</span>
                <span>Cranes: {b.max_cranes}</span>
              </div>
              <div className="mt-2 flex flex-wrap gap-1">
                {b.supported_cargo.map((c) => (
                  <span key={c} className="text-[10px] bg-gray-800 text-gray-400 px-1.5 py-0.5 rounded border border-gray-700">
                    {c}
                  </span>
                ))}
              </div>
              <div className="mt-2 text-[11px] text-teal-400">
                {berthAllocs(b.id).length} allocation(s)
              </div>
            </button>
          ))}
        </div>

        {/* Allocation detail */}
        <div className="lg:col-span-2">
          {selected ? (
            <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
              <h2 className="text-sm font-semibold text-white mb-4">
                Allocations — {berths.find((b) => b.id === selected)?.name}
              </h2>
              {berthAllocs(selected).length === 0 ? (
                <div className="text-center py-12 text-gray-600 text-sm">No allocations for this berth</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b border-gray-800">
                        {['Vessel', 'Start', 'End', 'Status', 'Score'].map((h) => (
                          <th key={h} className="text-left py-2 px-3 text-gray-500 font-medium">{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-800">
                      {berthAllocs(selected).map((a) => (
                        <tr key={a.id} className="hover:bg-gray-800/50">
                          <td className="py-2.5 px-3 text-gray-300">{vessels[a.vessel_id]?.name ?? a.vessel_id.slice(0, 8)}</td>
                          <td className="py-2.5 px-3 text-gray-400 font-mono">{format(new Date(a.start_time), 'dd/MM HH:mm')}</td>
                          <td className="py-2.5 px-3 text-gray-400 font-mono">{format(new Date(a.end_time), 'dd/MM HH:mm')}</td>
                          <td className="py-2.5 px-3"><StatusBadge status={a.status} /></td>
                          <td className="py-2.5 px-3 text-gray-500">{a.solver_score?.toFixed(1) ?? '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ) : (
            <div className="bg-gray-900 border border-gray-800 rounded-xl flex items-center justify-center h-64">
              <p className="text-gray-600 text-sm">Select a berth to view its allocations</p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
