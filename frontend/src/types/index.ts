// ── Enumerations ──────────────────────────────────────────────────────────────

export type VesselStatus   = 'expected' | 'anchored' | 'berthed' | 'departed' | 'cancelled'
export type CargoType      = 'container' | 'bulk_dry' | 'bulk_liquid' | 'ro_ro' | 'general'
export type AllocationStatus = 'proposed' | 'confirmed' | 'active' | 'completed' | 'cancelled'
export type TruckStatus    = 'available' | 'queued' | 'at_gate' | 'in_yard' | 'departed'
export type TripStatus     = 'scheduled' | 'gate_in' | 'in_progress' | 'gate_out' | 'completed' | 'cancelled'
export type CraneType      = 'sts' | 'rtg' | 'reach_stacker' | 'mobile'
export type CraneStatus    = 'available' | 'assigned' | 'maintenance' | 'breakdown'
export type SolverStatus   = 'pending' | 'running' | 'optimal' | 'feasible' | 'infeasible' | 'timeout' | 'error'

// ── Domain entities ───────────────────────────────────────────────────────────

export interface Vessel {
  id:            string
  imo_number:    string
  name:          string
  flag?:         string
  loa_meters:    number
  beam_meters:   number
  draft_meters:  number
  cargo_type:    CargoType
  teu_capacity?: number
  gross_tonnage?:number
  eta:           string  // ISO datetime
  etd?:          string
  status:        VesselStatus
  agent_name?:   string
  notes?:        string
  created_at:    string
  updated_at:    string
}

export interface Berth {
  id:               string
  code:             string
  name:             string
  length_meters:    number
  depth_meters:     number
  max_vessel_loa:   number
  max_vessel_draft: number
  supported_cargo:  CargoType[]
  max_cranes:       number
  is_active:        boolean
  latitude?:        number
  longitude?:       number
  created_at:       string
  updated_at:       string
}

export interface BerthAllocation {
  id:              string
  vessel_id:       string
  berth_id:        string
  start_time:      string
  end_time:        string
  status:          AllocationStatus
  solver_score?:   number
  explanation?:    string
  schedule_run_id?:string
  created_at:      string
  updated_at:      string
}

export interface Crane {
  id:               string
  code:             string
  name:             string
  crane_type:       CraneType
  home_berth_id?:   string
  reachable_berths: string[]
  moves_per_hour:   number
  status:           CraneStatus
  last_maintenance?:string
  created_at:       string
  updated_at:       string
}

export interface Truck {
  id:                 string
  license_plate:      string
  carrier_name:       string
  driver_name?:       string
  weight_capacity_kg: number
  status:             TruckStatus
  rfid_tag?:          string
  created_at:         string
  updated_at:         string
}

export interface TruckTrip {
  id:                   string
  truck_id:             string
  allocation_id?:       string
  scheduled_gate_in?:   string
  actual_gate_in?:      string
  actual_gate_out?:     string
  status:               TripStatus
  container_ids:        string[]
  priority:             number
  actual_wait_minutes?: number
  created_at:           string
  updated_at:           string
}

export interface ScheduleRun {
  id:                   string
  triggered_by:         string
  solver_status:        SolverStatus
  horizon_hours:        number
  solve_time_seconds?:  number
  objective_value?:     number
  explanation?:         Record<string, unknown>
  solver_metadata?:     Record<string, unknown>
  created_at:           string
  updated_at:           string
}

// ── Dashboard / KPI ───────────────────────────────────────────────────────────

export interface KPISnapshot {
  timestamp:               string
  active_vessels:          number
  berth_utilization_pct:   number
  trucks_in_queue:         number
  avg_truck_wait_minutes:  number
  cranes_active:           number
  crane_utilization_pct:   number
  containers_moved_today:  number
  pending_conflicts:       number
}

export interface QueueItem {
  trip_id:      string
  truck_id:     string
  priority:     number
  scheduled_at: string | null
  wait_minutes: number
  containers:   number
}

export interface QueueSnapshot {
  trucks_queued:        number
  trucks_at_gate:       number
  avg_wait_minutes:     number
  queue:                QueueItem[]
}

export interface CraneUtilization {
  crane_id:        string
  code:            string
  crane_type:      CraneType
  status:          CraneStatus
  moves_per_hour:  number
  busy_hours:      number
  utilization_pct: number
}

export interface CraneUtilizationSummary {
  utilization_pct:  number
  cranes_active:    number
  cranes_total:     number
  cranes:           CraneUtilization[]
}

// ── WebSocket messages ────────────────────────────────────────────────────────

export interface WSMessage<T = unknown> {
  event:   string
  payload: T
}

// ── API helpers ───────────────────────────────────────────────────────────────

export interface OptimizeRequest {
  horizon_hours:       number
  triggered_by:        string
  async_mode:          boolean
  w_truck_wait?:       number
  w_berth_idle?:       number
  w_crane_throughput?: number
}

export interface ConflictInfo {
  proposed_allocation_id: string
  blocking_allocation_id: string
  berth_id:               string
  overlap_start:          string
  overlap_end:            string
}
