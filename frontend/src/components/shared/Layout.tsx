import { NavLink, Outlet } from 'react-router-dom'
import {
  Anchor, LayoutDashboard, Ship, Truck, Cpu, Activity, Settings,
} from 'lucide-react'

const NAV = [
  { to: '/',          icon: LayoutDashboard, label: 'Dashboard'  },
  { to: '/berths',    icon: Anchor,          label: 'Berths'     },
  { to: '/vessels',   icon: Ship,            label: 'Vessels'    },
  { to: '/trucks',    icon: Truck,           label: 'Trucks'     },
  { to: '/cranes',    icon: Activity,        label: 'Cranes'     },
  { to: '/schedule',  icon: Cpu,             label: 'Schedule'   },
]

export default function Layout() {
  return (
    <div className="flex h-screen bg-gray-950 overflow-hidden">
      {/* Sidebar */}
      <aside className="w-56 shrink-0 border-r border-gray-800 flex flex-col">
        {/* Logo */}
        <div className="px-4 py-5 border-b border-gray-800 flex items-center gap-3">
          <div className="w-8 h-8 bg-teal-600 rounded-lg flex items-center justify-center">
            <Anchor size={16} className="text-white" />
          </div>
          <div>
            <div className="text-sm font-bold text-white">Port DSS</div>
            <div className="text-[10px] text-gray-500 uppercase tracking-wider">Decision Support</div>
          </div>
        </div>

        {/* Nav links */}
        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {NAV.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-teal-900/50 text-teal-300 border border-teal-800'
                    : 'text-gray-400 hover:text-gray-200 hover:bg-gray-800'
                }`
              }
            >
              <Icon size={16} />
              {label}
            </NavLink>
          ))}
        </nav>

        {/* Footer */}
        <div className="px-3 py-4 border-t border-gray-800">
          <NavLink
            to="/settings"
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-gray-500 hover:text-gray-300 hover:bg-gray-800"
          >
            <Settings size={15} />
            Settings
          </NavLink>
          <div className="px-3 mt-3">
            <div className="text-[10px] text-gray-600">Port DSS v1.0.0</div>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  )
}
