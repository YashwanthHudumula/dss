import type { LucideIcon } from 'lucide-react'

const colorMap: Record<string, string> = {
  blue:   'bg-blue-900/40 border-blue-700 text-blue-300',
  teal:   'bg-teal-900/40 border-teal-700 text-teal-300',
  amber:  'bg-amber-900/40 border-amber-700 text-amber-300',
  red:    'bg-red-900/40 border-red-700 text-red-300',
  green:  'bg-green-900/40 border-green-700 text-green-300',
  purple: 'bg-purple-900/40 border-purple-700 text-purple-300',
  indigo: 'bg-indigo-900/40 border-indigo-700 text-indigo-300',
}

interface Props {
  icon:  LucideIcon
  label: string
  value: string | number
  color: string
  sub?:  string
}

export default function KPICard({ icon: Icon, label, value, color, sub }: Props) {
  const cls = colorMap[color] ?? colorMap.blue
  return (
    <div className={`rounded-xl border p-4 ${cls}`}>
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs text-gray-400 uppercase tracking-wider">{label}</span>
        <Icon size={16} />
      </div>
      <div className="text-2xl font-bold text-white">{value}</div>
      {sub && <div className="text-xs mt-1 opacity-70">{sub}</div>}
    </div>
  )
}
