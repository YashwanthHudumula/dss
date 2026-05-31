import { useEffect, useState } from 'react'
import { Ship, RefreshCw } from 'lucide-react'
import { format } from 'date-fns'
import { vesselApi } from '../api'
import type { Vessel } from '../types'
import StatusBadge from '../components/shared/StatusBadge'

export default function VesselPage() {
  const [vessels, setVessels] = useState<Vessel[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter]   = useState('all')

  const load = async () => {
    setLoading(true)
    const v = await vesselApi.list(filter === 'all' ? undefined : filter)
    setVessels(v)
    setLoading(false)
  }

  useEffect(() => { load() }, [filter])

  const STATUSES = ['all', 'expected', 'anchored', 'berthed', 'departed']

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Ship className="text-blue-400" size={20} />
          <h1 className="text-lg font-semibold text-white">Vessel Registry</h1>
          <span className="text-xs bg-gray-800 text-gray-400 px-2 py-0.5 rounded-full">{vessels.length} vessels</span>
        </div>
        <button onClick={load} className="flex items-center gap-2 text-sm text-gray-400 hover:text-white">
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} /> Refresh
        </button>
      </div>

      {/* Filter */}
      <div className="flex gap-2 flex-wrap">
        {STATUSES.map((s) => (
          <button
            key={s}
            onClick={() => setFilter(s)}
            className={`text-xs px-3 py-1.5 rounded-full border transition-colors capitalize ${
              filter === s
                ? 'bg-blue-900/50 text-blue-300 border-blue-700'
                : 'bg-gray-800 text-gray-400 border-gray-700 hover:border-gray-500'
            }`}
          >
            {s}
          </button>
        ))}
      </div>

      <div className="bg-gray-900 border border-gray-800 rounded-xl overflow-hidden">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-gray-800 bg-gray-800/50">
              {['IMO', 'Name', 'Flag', 'LOA', 'Draft', 'Cargo', 'ETA', 'Status'].map((h) => (
                <th key={h} className="text-left py-3 px-4 text-gray-400 font-medium">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-800">
            {vessels.length === 0 ? (
              <tr><td colSpan={8} className="text-center py-10 text-gray-600">No vessels found</td></tr>
            ) : vessels.map((v) => (
              <tr key={v.id} className="hover:bg-gray-800/40">
                <td className="py-3 px-4 text-gray-300 font-mono">{v.imo_number}</td>
                <td className="py-3 px-4 text-white font-medium">{v.name}</td>
                <td className="py-3 px-4 text-gray-400">{v.flag ?? '—'}</td>
                <td className="py-3 px-4 text-gray-400">{v.loa_meters}m</td>
                <td className="py-3 px-4 text-gray-400">{v.draft_meters}m</td>
                <td className="py-3 px-4">
                  <span className="text-[11px] bg-gray-800 text-gray-300 px-2 py-0.5 rounded border border-gray-700">
                    {v.cargo_type}
                  </span>
                </td>
                <td className="py-3 px-4 text-gray-400 font-mono">{format(new Date(v.eta), 'dd/MM HH:mm')}</td>
                <td className="py-3 px-4"><StatusBadge status={v.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
