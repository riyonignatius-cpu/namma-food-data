import { useEffect, useState } from 'react'
import { api } from '../api'

export default function PredictTab() {
  const [options, setOptions] = useState(null)
  const [form, setForm] = useState({
    location: '', rest_type: '', listed_in_type: '',
    cost_for_two: 600, votes: 100, cuisine_count: 2,
    online_order: true, book_table: false,
  })
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    api.predictOptions().then((o) => {
      setOptions(o)
      setForm((f) => ({
        ...f,
        location: o.locations.includes('Indiranagar') ? 'Indiranagar' : o.locations[0],
        rest_type: o.rest_types[0],
        listed_in_type: o.listed_types[0],
      }))
    }).catch((e) => setError(e.message))
  }, [])

  async function handlePredict() {
    setLoading(true)
    setError(null)
    try {
      const r = await api.predict(form)
      setResult(r)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  if (error && !options) return <div className="text-vermillion">Couldn't load form options: {error}</div>
  if (!options) return (
    <div className="space-y-3 max-w-md">
      {[...Array(4)].map((_, i) => <div key={i} className="skeleton h-9" />)}
    </div>
  )

  return (
    <div>
      <div className="eyebrow mb-1">Phase 4 classifier, live</div>
      <p className="text-sm text-inkSoft mb-4">Predicts rating &gt; 4.0, using the RandomForest classifier trained in Phase 4.</p>

      <div className="grid md:grid-cols-2 gap-6 mb-4">
        <div className="space-y-4">
          <Field label="Location">
            <select className="input" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })}>
              {options.locations.map((l) => <option key={l}>{l}</option>)}
            </select>
          </Field>
          <Field label="Restaurant type">
            <select className="input" value={form.rest_type} onChange={(e) => setForm({ ...form, rest_type: e.target.value })}>
              {options.rest_types.map((t) => <option key={t}>{t}</option>)}
            </select>
          </Field>
          <Field label="Listed as">
            <select className="input" value={form.listed_in_type} onChange={(e) => setForm({ ...form, listed_in_type: e.target.value })}>
              {options.listed_types.map((t) => <option key={t}>{t}</option>)}
            </select>
          </Field>
          <Field label={`Cost for two (INR): ${form.cost_for_two}`}>
            <input type="range" min={100} max={3000} step={50} value={form.cost_for_two}
              onChange={(e) => setForm({ ...form, cost_for_two: +e.target.value })} className="w-full accent-vermillion" />
          </Field>
        </div>

        <div className="space-y-4">
          <Field label={`Expected votes: ${form.votes}`}>
            <input type="range" min={0} max={2000} step={10} value={form.votes}
              onChange={(e) => setForm({ ...form, votes: +e.target.value })} className="w-full accent-vermillion" />
          </Field>
          <Field label={`Number of cuisines offered: ${form.cuisine_count}`}>
            <input type="range" min={1} max={8} value={form.cuisine_count}
              onChange={(e) => setForm({ ...form, cuisine_count: +e.target.value })} className="w-full accent-vermillion" />
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.online_order} className="accent-vermillion"
              onChange={(e) => setForm({ ...form, online_order: e.target.checked })} />
            Accepts online orders
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.book_table} className="accent-vermillion"
              onChange={(e) => setForm({ ...form, book_table: e.target.checked })} />
            Accepts table bookings
          </label>
        </div>
      </div>

      <button onClick={handlePredict} disabled={loading}
        className="btn-primary px-6 py-2 mb-4">
        {loading ? 'Predicting...' : 'Predict'}
      </button>

      {error && <div className="text-vermillion text-sm mb-4">{error}</div>}

      {result && (
        <div className="receipt-card max-w-md">
          <div className="font-display font-extrabold text-5xl text-vermillion leading-none my-1">
            {(result.probability * 100).toFixed(0)}%
          </div>
          <div className="font-semibold mb-3">{result.verdict}</div>
          <div className="text-xs uppercase tracking-wide text-inkSoft mb-2">Top factors behind this prediction</div>
          <div>
            {result.factors.map((f) => (
              <span key={f.feature} className={`tag-chip ${f.direction}`}>
                {f.direction === 'toward' ? '↑' : '↓'} {f.feature}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

function Field({ label, children }) {
  return (
    <div>
      <label className="block text-sm mb-1">{label}</label>
      {children}
    </div>
  )
}
