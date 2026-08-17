import { useState } from 'react'
import Header from './components/Header'
import TabNav from './components/TabNav'
import Dashboard from './components/Dashboard'
import AskTab from './components/AskTab'
import PredictTab from './components/PredictTab'
import EvalTab from './components/EvalTab'

export default function App() {
  const [active, setActive] = useState('Dashboard')

  return (
    <div className="min-h-screen bg-cream px-4 md:px-8 py-4 font-body text-charcoal max-w-6xl mx-auto">
      <Header />
      <TabNav active={active} onChange={setActive} />

      <div key={active} className="tab-content">
        {active === 'Dashboard' && <Dashboard />}
        {active === 'Ask a question' && <AskTab />}
        {active === 'Predict a rating' && <PredictTab />}
        {active === 'Eval results' && <EvalTab />}
      </div>
    </div>
  )
}
