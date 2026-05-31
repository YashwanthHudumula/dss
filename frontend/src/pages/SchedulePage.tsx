import { useEffect, useState } from 'react'
import { Cpu, Play, ChevronDown, ChevronRight, RefreshCw } from 'lucide-react'
import { format } from 'date-fns'
import { scheduleApi } from '../api'
import type { ScheduleRun } from '../types'
import StatusBadge from '../components/shared/StatusBadge'

export default function SchedulePage() {
  const [runs, setRuns]             = useState<ScheduleRun[]>([])
  const [selected, setSelected]     = useState<ScheduleRun | null>(null)
  const [loading, setLoading]       = useState(true)
  const [optimizing, setOptimizing] = useState(false)
  const [expanded, setExpanded]     = useState<string[]>([])
  const [horizon, setHorizon]       = useState(48)

  const load = async () => {
    setLoading(true)
    const r = await scheduleApi.listRuns(20)
    setRuns(r)
    if (!selected && r[0]) setSelected(r[0])
    setLoading(false)
  }

  useEffect(() => { load() }, [])

  const handleOptimize = async () => {
    setOptimizing(true)
    const run = await scheduleApi.optimize({
      horizon_hours: horizon, triggered_by: 'schedule-page', async_mode: false,
    })
    setRuns((prev) => [run, ...prev])
    setSelected(run)
    setOptimizing(false)
  }

  const toggleSection = (key: string) =>
    setExpanded((p) => p.includes(key) ? p.filter((k) => k !== key) : [...p, key])

  const expBerth  = (selected?.explanation as any)?.berth
  const expTruck  = (selected?.explanation as any)?.truck
  const expCrane  = (selected?.explanation as any)?.crane

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Cpu className="text-teal-400" size={20} />
          <h1 className="text-lg font-semibold text-white">Schedule Optimizer</h1>
        </div>
        <button onClick={load} className="flex items-center gap-2 text-sm text-gray-400 hover:text-white">
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} /> Refresh
        </button>
      </div>

      {/* Optimizer controls */}
      <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-gray-300 mb-4">Run Optimization</h2>
        <div className="flex items-center gap-4 flex-wrap">
          <div>
            <label className="text-xs text-gray-500 block mb-1">Planning Horizon</label>
            <select
              value={horizon}
              onChange={(e) => setHorizon(Number(e.target.value))}
              className="text-sm bg-gray-800 border border-gray-700 text-gray-300 rounded-lg px-3 py-2"
            >
              {[12, 24, 48, 72].map((h) => (
                <option key={h} value={h}>{h} hours</option>
              ))}
            </select>
          </div>
          <div className="flex-1" />
          <button
            onClick={handleOptimize}
            disabled={optimizing}
            className="flex items-center gap-2 bg-teal-600 hover:bg-teal-500 disabled:opacity-50 text-white text-sm font-semibold px-6 py-2.5 rounded-lg transition-colors"
          >
            <Play size={14} />
            {optimizing ? 'Solving…' : 'Run Optimizer'}
          </button>
        </div>
        {optimizing && (
          <div className="mt-4 text-xs text-teal-400 flex items-center gap-2 animate-pulse">
            <Cpu size={12} /> CP-SAT solver running — berth allocation → truck scheduling → crane assignment…
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Run history */}
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
          <h2 className="text-sm font-semibold text-gray-300 mb-3">Run History</h2>
          <div className="space-y-2 max-h-[560px] overflow-y-auto pr-1">
            {runs.map((r) => (
              <button
                key={r.id}
                onClick={() => setSelected(r)}
                className={`w-full text-left p-3 rounded-lg border text-xs transition-all ${
                  selected?.id === r.id
                    ? 'bg-teal-900/30 border-teal-700'
                    : 'bg-gray-800 border-gray-700 hover:border-gray-600'
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <StatusBadge status={r.solver_status} />
                  <span className="text-gray-500">{r.horizon_hours}h</span>
                </div>
                <div className="text-gray-400 font-mono">{format(new Date(r.created_at), 'dd/MM HH:mm:ss')}</div>
                <div className="text-gray-500 mt-1">
                  {r.solve_time_seconds ? `${r.solve_time_seconds.toFixed(2)}s` : '—'} ·
                  by {r.triggered_by}
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Explanation panel */}
        <div className="lg:col-span-2 bg-gray-900 border border-gray-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-gray-300 mb-4">
            Explainability — {selected ? `Run ${selected.id.slice(0, 8)}…` : 'Select a run'}
          </h2>

          {!selected ? (
            <div className="text-center py-16 text-gray-600 text-sm">Select a run from the history</div>
          ) : (
            <div className="space-y-3">
              {/* Summary row */}
              <div className="grid grid-cols-3 gap-3 mb-4">
                <div className="bg-gray-800 rounded-lg p-3 text-center border border-gray-700">
                  <div className="text-lg font-bold text-white">{(selected.objective_value ?? 0).toFixed(0)}</div>
                  <div className="text-[11px] text-gray-500">Objective Value</div>
                </div>
                <div className="bg-gray-800 rounded-lg p-3 text-center border border-gray-700">
                  <div className="text-lg font-bold text-white">{selected.solve_time_seconds?.toFixed(2) ?? '—'}s</div>
                  <div className="text-[11px] text-gray-500">Solve Time</div>
                </div>
                <div className="bg-gray-800 rounded-lg p-3 text-center border border-gray-700">
                  <div className="text-lg font-bold text-white">
                    {(selected.solver_metadata as any)?.berth_allocations ?? '—'}
                  </div>
                  <div className="text-[11px] text-gray-500">Allocations Made</div>
                </div>
              </div>

              {/* Berth section */}
              {expBerth && (
                <ExplainSection title="Berth Allocation" open={expanded.includes('berth')} onToggle={() => toggleSection('berth')}>
                  <div className="grid grid-cols-2 gap-2 text-xs mb-3">
                    <KV k="Status" v={expBerth.solver_status} />
                    <KV k="Vessels Scheduled" v={expBerth.vessels_scheduled} />
                    <KV k="Not Scheduled" v={expBerth.vessels_not_scheduled?.length ?? 0} />
                  </div>
                  <div className="space-y-1 max-h-40 overflow-y-auto">
                    {expBerth.allocations?.map((a: any, i: number) => (
                      <div key={i} className="text-[11px] bg-gray-800 rounded p-2 border border-gray-700">
                        <span className="text-teal-300">Vessel {a.vessel_id?.slice(0, 8)}…</span>
                        <span className="text-gray-500 mx-1">→</span>
                        <span className="text-gray-300">Berth {a.berth_id?.slice(0, 8)}…</span>
                        <span className="text-gray-500 ml-2">Wait: {a.wait_min}min</span>
                      </div>
                    ))}
                  </div>
                </ExplainSection>
              )}

              {/* Truck section */}
              {expTruck && (
                <ExplainSection title="Truck Scheduling" open={expanded.includes('truck')} onToggle={() => toggleSection('truck')}>
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <KV k="Status"          v={expTruck.status} />
                    <KV k="Total Wait"      v={`${expTruck.total_wait_min} min`} />
                    <KV k="Avg Wait"        v={`${expTruck.avg_wait_min} min`} />
                    <KV k="Unscheduled"     v={expTruck.unscheduled?.length ?? 0} />
                  </div>
                </ExplainSection>
              )}

              {/* Crane section */}
              {expCrane && (
                <ExplainSection title="Crane Assignment" open={expanded.includes('crane')} onToggle={() => toggleSection('crane')}>
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <KV k="Status"      v={expCrane.status} />
                    <KV k="Total Moves" v={expCrane.total_moves} />
                    <KV k="Unserved"    v={expCrane.unserved?.length ?? 0} />
                  </div>
                </ExplainSection>
              )}

              {!expBerth && !expTruck && !expCrane && (
                <div className="text-center py-8 text-gray-600 text-sm">No explanation data for this run</div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function ExplainSection({ title, open, onToggle, children }: {
  title: string; open: boolean; onToggle: () => void; children: React.ReactNode
}) {
  return (
    <div className="border border-gray-700 rounded-lg overflow-hidden">
      <button
        onClick={onToggle}
        className="w-full flex items-center gap-2 px-4 py-3 bg-gray-800 text-sm font-medium text-gray-300 hover:bg-gray-750 transition-colors"
      >
        {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        {title}
      </button>
      {open && <div className="p-4 bg-gray-900">{children}</div>}
    </div>
  )
}

function KV({ k, v }: { k: string; v: unknown }) {
  return (
    <div className="bg-gray-800 rounded p-2 border border-gray-700">
      <div className="text-[10px] text-gray-500 uppercase tracking-wider">{k}</div>
      <div className="text-gray-300 font-medium mt-0.5">{String(v)}</div>
    </div>
  )
}
