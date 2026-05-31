import { useEffect, useCallback } from 'react'
import { Activity, AlertTriangle, Anchor, Clock, Container, Cpu, Ship, Truck } from 'lucide-react'
import { format } from 'date-fns'

import { berthApi, craneApi, scheduleApi, truckApi, vesselApi } from '../api'
import { useBerthStore, useCraneStore, useScheduleStore, useTruckStore, useVesselStore } from '../store'
import { useWebSocket } from '../hooks/useWebSocket'
import BerthGantt from '../components/berth/BerthGantt'
import TruckQueuePanel from '../components/truck/TruckQueuePanel'
import CraneUtilizationPanel from '../components/crane/CraneUtilizationPanel'
import AlertFeed from '../components/dashboard/AlertFeed'
import KPICard from '../components/dashboard/KPICard'
import type { BerthAllocation, QueueSnapshot } from '../types'

const CLIENT_ID = `dashboard-${Math.random().toString(36).slice(2, 9)}`

export default function Dashboard() {
  const { setAllocations, setConflicts, upsertAllocation, conflicts } = useBerthStore()
  const { setQueue, queueSnapshot }                                    = useTruckStore()
  const { setCranes, setUtilization, utilization }                    = useCraneStore()
  const { setRuns, setLatestRun, kpi, setKPI, isOptimizing, setOptimizing } = useScheduleStore()
  const { setVessels, vessels }                                        = useVesselStore()

  // ── Initial data load ────────────────────────────────────────────────────
  useEffect(() => {
    const load = async () => {
      const [allocs, cranes, util, queue, runs, vsl, cnf] = await Promise.allSettled([
        berthApi.allocations(),
        craneApi.list(),
        craneApi.utilization(),
        truckApi.queue(),
        scheduleApi.listRuns(5),
        vesselApi.list(),
        berthApi.conflicts(),
      ])
      if (allocs.status  === 'fulfilled') setAllocations(allocs.value)
      if (cranes.status  === 'fulfilled') setCranes(cranes.value)
      if (util.status    === 'fulfilled') setUtilization(util.value)
      if (queue.status   === 'fulfilled') setQueue(queue.value)
      if (runs.status    === 'fulfilled') { setRuns(runs.value); if (runs.value[0]) setLatestRun(runs.value[0]) }
      if (vsl.status     === 'fulfilled') setVessels(vsl.value)
      if (cnf.status     === 'fulfilled') setConflicts(cnf.value)
    }
    load()
    const iv = setInterval(load, 30_000)
    return () => clearInterval(iv)
  }, [])

  // ── WebSocket live updates ────────────────────────────────────────────────
  const { on } = useWebSocket(CLIENT_ID)

  useEffect(() => {
    const unsubs = [
      on('berth.allocated',       (p) => upsertAllocation(p as BerthAllocation)),
      on('truck.queue_updated',   (p) => setQueue(p as QueueSnapshot)),
      on('schedule.optimized',    async (p: any) => {
        setOptimizing(false)
        const run = await scheduleApi.getRun(p.run_id)
        setLatestRun(run)
        const allocs = await berthApi.allocations()
        setAllocations(allocs)
      }),
    ]
    return () => unsubs.forEach((u) => u())
  }, [on])

  const handleOptimize = async () => {
    setOptimizing(true)
    await scheduleApi.optimize({ horizon_hours: 48, triggered_by: 'dashboard', async_mode: true })
  }

  const activeVessels   = vessels.filter((v) => ['berthed', 'anchored'].includes(v.status)).length
  const berthUtil       = utilization?.utilization_pct ?? 0
  const trucksQueued    = queueSnapshot?.trucks_queued ?? 0
  const avgWait         = queueSnapshot?.avg_wait_minutes ?? 0
  const cranesActive    = utilization?.cranes_active ?? 0
  const craneUtil       = utilization?.utilization_pct ?? 0

  return (
    <div className="min-h-screen bg-gray-950 text-gray-100">
      {/* ── Header ──────────────────────────────────────────────────────── */}
      <header className="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Anchor className="text-teal-400" size={24} />
          <div>
            <h1 className="text-lg font-semibold text-white">Port DSS</h1>
            <p className="text-xs text-gray-400">Decision Support System</p>
          </div>
        </div>
        <div className="flex items-center gap-4">
          <span className="text-xs text-gray-500">{format(new Date(), 'dd MMM yyyy HH:mm')}</span>
          {conflicts.length > 0 && (
            <span className="flex items-center gap-1 text-xs bg-red-900/50 text-red-300 px-2 py-1 rounded-full border border-red-700">
              <AlertTriangle size={12} />
              {conflicts.length} conflict{conflicts.length > 1 ? 's' : ''}
            </span>
          )}
          <button
            onClick={handleOptimize}
            disabled={isOptimizing}
            className="flex items-center gap-2 bg-teal-600 hover:bg-teal-500 disabled:opacity-50 text-white text-sm font-medium px-4 py-2 rounded-lg transition-colors"
          >
            <Cpu size={14} />
            {isOptimizing ? 'Optimizing…' : 'Run Optimizer'}
          </button>
        </div>
      </header>

      <main className="p-6 space-y-6">
        {/* ── KPI Bar ──────────────────────────────────────────────────── */}
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4">
          <KPICard icon={Ship}      label="Active Vessels"    value={activeVessels}              color="blue" />
          <KPICard icon={Anchor}    label="Berth Utilization" value={`${berthUtil.toFixed(1)}%`} color="teal" />
          <KPICard icon={Truck}     label="Trucks Queued"     value={trucksQueued}               color="amber" />
          <KPICard icon={Clock}     label="Avg Wait (min)"    value={avgWait.toFixed(1)}         color={avgWait > 30 ? 'red' : 'green'} />
          <KPICard icon={Activity}  label="Cranes Active"     value={cranesActive}               color="purple" />
          <KPICard icon={Container} label="Crane Utilization" value={`${craneUtil.toFixed(1)}%`} color="indigo" />
        </div>

        {/* ── Main grid ─────────────────────────────────────────────────── */}
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          {/* Berth Gantt – spans 2 cols */}
          <div className="xl:col-span-2 bg-gray-900 border border-gray-800 rounded-xl p-4">
            <h2 className="text-sm font-semibold text-gray-300 mb-3 flex items-center gap-2">
              <Anchor size={14} className="text-teal-400" /> Berth Schedule
            </h2>
            <BerthGantt />
          </div>

          {/* Alert feed */}
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
            <AlertFeed />
          </div>
        </div>

        {/* ── Bottom row ─────────────────────────────────────────────────── */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
            <h2 className="text-sm font-semibold text-gray-300 mb-3 flex items-center gap-2">
              <Truck size={14} className="text-amber-400" /> Truck Queue
            </h2>
            <TruckQueuePanel />
          </div>

          <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
            <h2 className="text-sm font-semibold text-gray-300 mb-3 flex items-center gap-2">
              <Activity size={14} className="text-purple-400" /> Crane Utilization
            </h2>
            <CraneUtilizationPanel />
          </div>
        </div>
      </main>
    </div>
  )
}
