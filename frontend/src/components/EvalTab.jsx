import { useEffect, useState } from 'react'
import { api } from '../api'

export default function EvalTab() {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    api.evalReport().then(setData).catch((e) => setError(e.message))
  }, [])

  if (error) return <div className="text-vermillion">Couldn't load eval report: {error}</div>
  if (!data) return <div className="skeleton h-48" />

  return (
    <div>
      <div className="eyebrow mb-3">Phase 5 proof, not a promise</div>

      <div className="card p-5">
        <h2 className="font-display font-bold text-2xl mb-1">Eval report</h2>
        <p className="font-semibold mb-4">
          Overall: {data.overall_pass}/{data.overall_total} passed ({data.overall_pct}%)
        </p>

        <table className="w-full text-sm mb-6">
          <thead>
            <tr>
              <th className="bg-creamDeep text-left px-3 py-2 font-display border-b-2 border-vermillion">Category</th>
              <th className="bg-creamDeep text-left px-3 py-2 font-display border-b-2 border-vermillion">Pass</th>
              <th className="bg-creamDeep text-left px-3 py-2 font-display border-b-2 border-vermillion">Total</th>
            </tr>
          </thead>
          <tbody>
            {data.by_category.map((c) => (
              <tr key={c.category}>
                <td className="px-3 py-2 border-b border-charcoal/10">{c.category}</td>
                <td className="px-3 py-2 border-b border-charcoal/10">{c.pass}</td>
                <td className="px-3 py-2 border-b border-charcoal/10">{c.total}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <h3 className="font-display font-bold text-lg mb-2">Failures</h3>
        {data.failures.length === 0 ? (
          <p>None.</p>
        ) : (
          <ul className="list-disc pl-5 space-y-1 text-sm">
            {data.failures.map((f) => (
              <li key={f.id}>
                <span className="font-semibold">[{f.category}] Q{f.id}</span>: "{f.question}" → {f.detail}
              </li>
            ))}
          </ul>
        )}
      </div>

      <p className="text-xs text-inkSoft mt-3">
        This is from the harness self-test (a mock LLM with known injected mistakes, used to prove the scoring logic
        itself is correct). Run <code>python eval/eval_runner.py --live</code> with your own API key, then reload
        this tab, to see a real score against the live model.
      </p>
    </div>
  )
}
