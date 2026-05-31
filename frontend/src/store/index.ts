import { create } from 'zustand'
import type {
  BerthAllocation, ConflictInfo, Crane, CraneUtilizationSummary,
  KPISnapshot, QueueSnapshot, ScheduleRun, Vessel,
} from '../types'

// ── Berth store ───────────────────────────────────────────────────────────────
interface BerthStore {
  allocations:   BerthAllocation[]
  conflicts:     ConflictInfo[]
  setAllocations:(a: BerthAllocation[]) => void
  setConflicts:  (c: ConflictInfo[]) => void
  upsertAllocation:(a: BerthAllocation) => void
}

export const useBerthStore = create<BerthStore>((set) => ({
  allocations:    [],
  conflicts:      [],
  setAllocations: (allocations) => set({ allocations }),
  setConflicts:   (conflicts)   => set({ conflicts }),
  upsertAllocation: (a) =>
    set((s) => ({
      allocations: s.allocations.some((x) => x.id === a.id)
        ? s.allocations.map((x) => (x.id === a.id ? a : x))
        : [...s.allocations, a],
    })),
}))

// ── Truck store ───────────────────────────────────────────────────────────────
interface TruckStore {
  queueSnapshot: QueueSnapshot | null
  setQueue:      (q: QueueSnapshot) => void
}

export const useTruckStore = create<TruckStore>((set) => ({
  queueSnapshot: null,
  setQueue:      (queueSnapshot) => set({ queueSnapshot }),
}))

// ── Crane store ───────────────────────────────────────────────────────────────
interface CraneStore {
  cranes:          Crane[]
  utilization:     CraneUtilizationSummary | null
  setCranes:       (c: Crane[]) => void
  setUtilization:  (u: CraneUtilizationSummary) => void
}

export const useCraneStore = create<CraneStore>((set) => ({
  cranes:         [],
  utilization:    null,
  setCranes:      (cranes)      => set({ cranes }),
  setUtilization: (utilization) => set({ utilization }),
}))

// ── Schedule store ────────────────────────────────────────────────────────────
interface ScheduleStore {
  runs:         ScheduleRun[]
  latestRun:    ScheduleRun | null
  kpi:          KPISnapshot | null
  isOptimizing: boolean
  setRuns:       (r: ScheduleRun[]) => void
  setLatestRun:  (r: ScheduleRun)   => void
  setKPI:        (k: KPISnapshot)   => void
  setOptimizing: (v: boolean)       => void
}

export const useScheduleStore = create<ScheduleStore>((set) => ({
  runs:          [],
  latestRun:     null,
  kpi:           null,
  isOptimizing:  false,
  setRuns:       (runs)         => set({ runs }),
  setLatestRun:  (latestRun)    => set({ latestRun }),
  setKPI:        (kpi)          => set({ kpi }),
  setOptimizing: (isOptimizing) => set({ isOptimizing }),
}))

// ── Vessel store ──────────────────────────────────────────────────────────────
interface VesselStore {
  vessels:    Vessel[]
  setVessels: (v: Vessel[]) => void
}

export const useVesselStore = create<VesselStore>((set) => ({
  vessels:    [],
  setVessels: (vessels) => set({ vessels }),
}))
