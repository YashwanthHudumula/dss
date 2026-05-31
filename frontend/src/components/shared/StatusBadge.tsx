interface Props {
  status: string
  className?: string
}

const STATUS_STYLES: Record<string, string> = {
  // Vessel
  expected:  'bg-blue-900/50 text-blue-300 border-blue-700',
  anchored:  'bg-yellow-900/50 text-yellow-300 border-yellow-700',
  berthed:   'bg-green-900/50 text-green-300 border-green-700',
  departed:  'bg-gray-700/50 text-gray-400 border-gray-600',
  cancelled: 'bg-red-900/30 text-red-400 border-red-800',
  // Allocation
  proposed:  'bg-indigo-900/50 text-indigo-300 border-indigo-700',
  confirmed: 'bg-teal-900/50 text-teal-300 border-teal-700',
  active:    'bg-green-900/50 text-green-300 border-green-700',
  completed: 'bg-gray-700/50 text-gray-400 border-gray-600',
  // Crane
  available:   'bg-green-900/50 text-green-300 border-green-700',
  assigned:    'bg-teal-900/50 text-teal-300 border-teal-700',
  maintenance: 'bg-amber-900/50 text-amber-300 border-amber-700',
  breakdown:   'bg-red-900/50 text-red-300 border-red-700',
  // Solver
  optimal:    'bg-green-900/50 text-green-300 border-green-700',
  feasible:   'bg-teal-900/50 text-teal-300 border-teal-700',
  pending:    'bg-gray-700/50 text-gray-400 border-gray-600',
  running:    'bg-blue-900/50 text-blue-300 border-blue-700',
  infeasible: 'bg-red-900/50 text-red-300 border-red-700',
  timeout:    'bg-orange-900/50 text-orange-300 border-orange-700',
  error:      'bg-red-900/50 text-red-300 border-red-700',
  // Truck
  queued:     'bg-amber-900/50 text-amber-300 border-amber-700',
  at_gate:    'bg-blue-900/50 text-blue-300 border-blue-700',
  in_yard:    'bg-purple-900/50 text-purple-300 border-purple-700',
}

export default function StatusBadge({ status, className = '' }: Props) {
  const style = STATUS_STYLES[status] ?? 'bg-gray-700 text-gray-300 border-gray-600'
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border ${style} ${className}`}>
      {status.replace(/_/g, ' ')}
    </span>
  )
}
