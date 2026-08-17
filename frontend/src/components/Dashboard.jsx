import { useEffect, useState } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  ScatterChart, Scatter, Cell, Legend,
} from 'recharts'
import { api } from '../api'
import KPICard from './KPICard'

const VERMILLION = '#E1481C'
const TURMERIC = '#E8A93D'
const INK = '#6B5A4F'
const CHARCOAL = '#241C1A'

export default function Dashboard() {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    api.dashboard().then(setData).catch((e) => setError(e.message))
  }, [])

  if (error) return <div className="text-vermillion">Couldn't load dashboard data: {error}</div>
  if (!data) return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
      {[...Array(4)].map((_, i) => <div key={i} className="skeleton h-20" />)}
    </div>
  )

  const { kpis, rating_distribution, top_locations, avg_rating_by_location, top_cuisines, cost_vs_rating } = data

  return (
    <div>
      <div className="eyebrow mb-2">Bengaluru restaurants at a glance</div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
        <KPICard label="Restaurants" value={kpis.n.toLocaleString()} />
        <KPICard label="Avg rating" value={kpis.avg_rating.toFixed(2)} />
        <KPICard label="Avg cost for two" value={`₹${Math.round(kpis.avg_cost).toLocaleString()}`} />
        <KPICard label="Accept online orders" value={`${kpis.pct_online.toFixed(0)}%`} />
      </div>

      <div className="grid md:grid-cols-2 gap-6 mb-6">
        <div className="card p-4">
          <h3 className="font-semibold mb-3">Rating distribution</h3>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={rating_distribution}>
              <CartesianGrid strokeDasharray="3 3" stroke={`${CHARCOAL}15`} />
              <XAxis dataKey="bucket" fontSize={12} stroke={INK} />
              <YAxis fontSize={12} stroke={INK} />
              <Tooltip />
              <Bar dataKey="n" fill={VERMILLION} radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="card p-4">
          <h3 className="font-semibold mb-3">Top locations by average rating <span className="text-xs text-inkSoft font-normal">(min. 50 restaurants)</span></h3>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={avg_rating_by_location} layout="vertical" margin={{ left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={`${CHARCOAL}15`} />
              <XAxis type="number" fontSize={12} stroke={INK} />
              <YAxis type="category" dataKey="location" fontSize={12} width={130} stroke={INK} />
              <Tooltip />
              <Bar dataKey="avg_rating" fill={TURMERIC} radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="card p-4">
          <h3 className="font-semibold mb-3">Top 10 locations by restaurant count</h3>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={top_locations} layout="vertical" margin={{ left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={`${CHARCOAL}15`} />
              <XAxis type="number" fontSize={12} stroke={INK} />
              <YAxis type="category" dataKey="location" fontSize={12} width={130} stroke={INK} />
              <Tooltip />
              <Bar dataKey="n" fill={VERMILLION} radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="card p-4">
          <h3 className="font-semibold mb-3">Top 10 cuisines by restaurant count</h3>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={top_cuisines} layout="vertical" margin={{ left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={`${CHARCOAL}15`} />
              <XAxis type="number" fontSize={12} stroke={INK} />
              <YAxis type="category" dataKey="cuisine" fontSize={12} width={110} stroke={INK} />
              <Tooltip />
              <Bar dataKey="n" fill={INK} radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="card p-4">
        <h3 className="font-semibold mb-1">Cost vs. rating</h3>
        <p className="text-xs text-inkSoft mb-3">
          Each point is one restaurant. Table-booking restaurants (turmeric) skew toward higher cost and rating —
          matches what the Phase 4 classifier's SHAP explanation found independently.
        </p>
        <ResponsiveContainer width="100%" height={340}>
          <ScatterChart margin={{ left: 10, right: 20 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={`${CHARCOAL}15`} />
            <XAxis type="number" dataKey="cost_for_two" name="Cost for two" fontSize={12} stroke={INK} />
            <YAxis type="number" dataKey="rating" name="Rating" fontSize={12} stroke={INK} domain={[1, 5]} />
            <Tooltip cursor={{ strokeDasharray: '3 3' }} />
            <Legend />
            <Scatter name="No table booking" data={cost_vs_rating.filter((d) => !d.book_table)} fill={`${CHARCOAL}55`} />
            <Scatter name="Table booking" data={cost_vs_rating.filter((d) => d.book_table)} fill={TURMERIC} />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
