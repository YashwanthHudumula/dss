import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import Layout from './components/shared/Layout'
import Dashboard    from './pages/Dashboard'
import BerthPage    from './pages/BerthPage'
import VesselPage   from './pages/VesselPage'
import TruckPage    from './pages/TruckPage'
import CranePage    from './pages/CranePage'
import SchedulePage from './pages/SchedulePage'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/"          element={<Dashboard />}    />
          <Route path="/berths"    element={<BerthPage />}    />
          <Route path="/vessels"   element={<VesselPage />}   />
          <Route path="/trucks"    element={<TruckPage />}    />
          <Route path="/cranes"    element={<CranePage />}    />
          <Route path="/schedule"  element={<SchedulePage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </React.StrictMode>,
)
