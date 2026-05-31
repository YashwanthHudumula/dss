import api from './client'
import type {
  Berth, BerthAllocation, Crane, CraneUtilizationSummary,
  ConflictInfo, OptimizeRequest, QueueSnapshot,
  ScheduleRun, Truck, TruckTrip, Vessel,
} from '../types'

// ── Vessels ───────────────────────────────────────────────────────────────────
export const vesselApi = {
  list:   (status?: string)         => api.get<Vessel[]>('/vessels', { params: { status } }).then(r => r.data),
  get:    (id: string)              => api.get<Vessel>(`/vessels/${id}`).then(r => r.data),
  create: (data: Partial<Vessel>)   => api.post<Vessel>('/vessels', data).then(r => r.data),
  update: (id: string, d: Partial<Vessel>) => api.patch<Vessel>(`/vessels/${id}`, d).then(r => r.data),
  delete: (id: string)              => api.delete(`/vessels/${id}`),
}

// ── Berths ────────────────────────────────────────────────────────────────────
export const berthApi = {
  list:        ()                      => api.get<Berth[]>('/berths').then(r => r.data),
  get:         (id: string)            => api.get<Berth>(`/berths/${id}`).then(r => r.data),
  create:      (data: Partial<Berth>)  => api.post<Berth>('/berths', data).then(r => r.data),
  update:      (id: string, d: Partial<Berth>) => api.patch<Berth>(`/berths/${id}`, d).then(r => r.data),
  utilization: (id: string, hrs = 24)  => api.get(`/berths/${id}/utilization`, { params: { hours_back: hrs } }).then(r => r.data),
  allocations: (params?: Record<string, string>) =>
    api.get<BerthAllocation[]>('/berths/allocations/all', { params }).then(r => r.data),
  createAllocation: (data: Partial<BerthAllocation>) =>
    api.post<BerthAllocation>('/berths/allocations', data).then(r => r.data),
  updateAllocationStatus: (id: string, status: string) =>
    api.patch<BerthAllocation>(`/berths/allocations/${id}/status`, { status }).then(r => r.data),
  deleteAllocation: (id: string) => api.delete(`/berths/allocations/${id}`),
  conflicts:   () => api.get<ConflictInfo[]>('/berths/allocations/conflicts/scan').then(r => r.data),
}

// ── Trucks ────────────────────────────────────────────────────────────────────
export const truckApi = {
  list:     (status?: string)       => api.get<Truck[]>('/trucks', { params: { status } }).then(r => r.data),
  get:      (id: string)            => api.get<Truck>(`/trucks/${id}`).then(r => r.data),
  create:   (data: Partial<Truck>)  => api.post<Truck>('/trucks', data).then(r => r.data),
  queue:    ()                      => api.get<QueueSnapshot>('/trucks/queue').then(r => r.data),
  trips:    (params?: Record<string, string>) =>
    api.get<TruckTrip[]>('/trucks/trips/all', { params }).then(r => r.data),
  createTrip: (data: Partial<TruckTrip>) => api.post<TruckTrip>('/trucks/trips', data).then(r => r.data),
  gateIn:   (data: { truck_id?: string; rfid_tag?: string; event_time: string }) =>
    api.post<TruckTrip>('/trucks/gate/in', data).then(r => r.data),
  gateOut:  (data: { truck_id?: string; rfid_tag?: string; event_time: string }) =>
    api.post<TruckTrip>('/trucks/gate/out', data).then(r => r.data),
}

// ── Cranes ────────────────────────────────────────────────────────────────────
export const craneApi = {
  list:         (status?: string)       => api.get<Crane[]>('/cranes', { params: { status } }).then(r => r.data),
  get:          (id: string)            => api.get<Crane>(`/cranes/${id}`).then(r => r.data),
  create:       (data: Partial<Crane>)  => api.post<Crane>('/cranes', data).then(r => r.data),
  updateStatus: (id: string, status: string) =>
    api.patch<Crane>(`/cranes/${id}/status`, { status }).then(r => r.data),
  utilization:  (hrs = 24) =>
    api.get<CraneUtilizationSummary>('/cranes/utilization', { params: { hours_back: hrs } }).then(r => r.data),
}

// ── Schedule ──────────────────────────────────────────────────────────────────
export const scheduleApi = {
  optimize:     (req: OptimizeRequest)  => api.post<ScheduleRun>('/schedule/optimize', req).then(r => r.data),
  listRuns:     (limit = 20)            => api.get<ScheduleRun[]>('/schedule/runs', { params: { limit } }).then(r => r.data),
  getRun:       (id: string)            => api.get<ScheduleRun>(`/schedule/runs/${id}`).then(r => r.data),
  getExplanation: (id: string)          => api.get(`/schedule/runs/${id}/explanation`).then(r => r.data),
}
