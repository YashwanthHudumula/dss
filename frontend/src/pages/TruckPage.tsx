import { useEffect, useState } from 'react'
import { Truck, RefreshCw, Clock } from 'lucide-react'
import { format } from 'date-fns'
import { truckApi } from '../api'
import type { TruckTrip, Truck as TruckType, QueueSnapshot } from '../types'
import StatusBadge from '../components/shared/StatusBadge'

export default function TruckPage() {
  const [trucks, setTrucks]     = useState<TruckType[]>([])
  const [trips, setTrips]       = useState<TruckTrip[]>([])
  const [queue, setQueue]       = useState<QueueSnapshot | null>(null)
  const [loading, setLoading]   = useState(true)
  const [tab, setTab]           = useState<'queue' | 'trucks' | 'trips'>('queue')

  const load = async () => {
    setLoading(true)
    const [t, tr, q] = await Promise.all([
      truckApi.list(),
      truckApi.trips(),
      truckApi.queue(),
    ])
    setTrucks(t)
    setTrips(tr)
    setQueue(q)
    setLoading(false)
  }

  useEffect(() => { load() }, [])

  const TABS = ['queue', 'trucks', 'trips'] as const

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Truck className="text-amber-400" size={20} />
          <h1 className="text-lg font-semibold text-white">Truck Management</h1>
        </div>
        <button onClick={load} className="flex items-center gap-2 text-sm text-gray-400 hover:text-white">
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} /> Refresh
        </button>
      </div>

      {/* KPI row */}
      {queue && (
        <div className="grid grid-cols-3 gap-4">
          {[
            { label: 'Trucks Queued', value: queue.trucks_queued,        color: 'amber' },
            { label: 'At Gate',       value: queue.trucks_at_gate,       color: 'blue' },
            { label: 'Avg Wait',      value: `${queue.avg_wait_minutes.toFixed(0)} min`, color: queue.avg_wait_minutes > 30 ? 'red' : 'green' },
          ].map(({ label, value, color }) => (
            <div key={label} className={`rounded-xl border p-4 bg-${color}-900/30 border-${color}-800`}>
              <div className="text-2xl font-bold text-white">{value}</div>
              <div className="text-xs text-gray-400 mt-1">{label}</div>
            </div>
          ))}
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-2 border-b border-gray-800 pb-0">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 text-sm font-medium capitalize rounded-t-lg transition-colors ${
              tab === t ? 'bg-gray-800 text-white border border-b-gray-800 border-gray-700' : 'text-gray-500 hover:text-gray-300'
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {/* Queue tab */}
      {tab === 'queue' && queue && (
        <div className="bg-gray-900 border border-gray-800 rounded-xl overflow-hidden">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-gray-800 bg-gray-800/50">
                {['#', 'Truck ID', 'Priority', 'Scheduled Gate-In', 'Wait (min)', 'Containers'].map((h) => (
                  <th key={h} className="text-left py-3 px-4 text-gray-400 font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800">
              {queue.queue.length === 0 ? (
                <tr><td colSpan={6} className="text-center py-10 text-gray-600">Queue is empty</td></tr>
              ) : queue.queue.map((item, i) => (
                <tr key={item.trip_id} className="hover:bg-gray-800/40">
                  <td className="py-3 px-4 text-gray-500">{i + 1}</td>
                  <td className="py-3 px-4 text-gray-300 font-mono">{item.truck_id.slice(0, 12)}…</td>
                  <td className="py-3 px-4">
                    <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold border ${item.priority <= 2 ? 'bg-red-900/50 text-red-300 border-red-700' : item.priority <= 4 ? 'bg-amber-900/50 text-amber-300 border-amber-700' : 'bg-gray-700 text-gray-400 border-gray-600'}`}>
                      P{item.priority}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-gray-400 font-mono">
                    {item.scheduled_at ? format(new Date(item.scheduled_at), 'HH:mm dd/MM') : '—'}
                  </td>
                  <td className={`py-3 px-4 font-medium ${item.wait_minutes > 30 ? 'text-red-400' : 'text-gray-300'}`}>
                    <span className="flex items-center gap-1">
                      <Clock size={11} /> {item.wait_minutes}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-gray-400">{item.containers}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Trucks tab */}
      {tab === 'trucks' && (
        <div className="bg-gray-900 border border-gray-800 rounded-xl overflow-hidden">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-gray-800 bg-gray-800/50">
                {['Plate', 'Carrier', 'Driver', 'Capacity', 'Status', 'RFID'].map((h) => (
                  <th key={h} className="text-left py-3 px-4 text-gray-400 font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800">
              {trucks.map((t) => (
                <tr key={t.id} className="hover:bg-gray-800/40">
                  <td className="py-3 px-4 text-white font-mono font-medium">{t.license_plate}</td>
                  <td className="py-3 px-4 text-gray-300">{t.carrier_name}</td>
                  <td className="py-3 px-4 text-gray-400">{t.driver_name ?? '—'}</td>
                  <td className="py-3 px-4 text-gray-400">{(t.weight_capacity_kg / 1000).toFixed(0)}t</td>
                  <td className="py-3 px-4"><StatusBadge status={t.status} /></td>
                  <td className="py-3 px-4 text-gray-500 font-mono">{t.rfid_tag ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Trips tab */}
      {tab === 'trips' && (
        <div className="bg-gray-900 border border-gray-800 rounded-xl overflow-hidden">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-gray-800 bg-gray-800/50">
                {['Truck', 'Priority', 'Scheduled In', 'Actual In', 'Actual Out', 'Wait', 'Status'].map((h) => (
                  <th key={h} className="text-left py-3 px-4 text-gray-400 font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800">
              {trips.map((t) => (
                <tr key={t.id} className="hover:bg-gray-800/40">
                  <td className="py-3 px-4 text-gray-300 font-mono">{t.truck_id.slice(0, 8)}…</td>
                  <td className="py-3 px-4 text-gray-400">P{t.priority}</td>
                  <td className="py-3 px-4 text-gray-400 font-mono">{t.scheduled_gate_in ? format(new Date(t.scheduled_gate_in), 'HH:mm dd/MM') : '—'}</td>
                  <td className="py-3 px-4 text-gray-400 font-mono">{t.actual_gate_in ? format(new Date(t.actual_gate_in), 'HH:mm') : '—'}</td>
                  <td className="py-3 px-4 text-gray-400 font-mono">{t.actual_gate_out ? format(new Date(t.actual_gate_out), 'HH:mm') : '—'}</td>
                  <td className={`py-3 px-4 ${(t.actual_wait_minutes ?? 0) > 30 ? 'text-red-400' : 'text-gray-400'}`}>
                    {t.actual_wait_minutes != null ? `${t.actual_wait_minutes}m` : '—'}
                  </td>
                  <td className="py-3 px-4"><StatusBadge status={t.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
