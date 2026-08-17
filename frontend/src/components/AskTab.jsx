import { useState } from 'react'
import { api } from '../api'

export default function AskTab() {
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  async function handleAsk() {
    if (!question.trim()) return
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const r = await api.ask(question)
      setResult(r)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div>
      <div className="eyebrow mb-3">Natural language, real SQL</div>

      <div className="flex gap-2 mb-4">
        <input
          className="flex-1 border border-charcoal/15 rounded-xl px-4 py-2 bg-white focus:outline-none focus:ring-2 focus:ring-vermillion/40"
          placeholder="top rated restaurants in Indiranagar"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleAsk()}
        />
        <button
          onClick={handleAsk}
          disabled={loading}
          className="btn-primary px-6"
        >
          {loading ? 'Thinking...' : 'Ask'}
        </button>
      </div>

      {error && (
        <div className="bg-vermillion/10 text-vermillion border border-vermillion/30 rounded-xl px-4 py-3 text-sm">
          {error === 'ANTHROPIC_API_KEY is not set on the server.'
            ? 'Set ANTHROPIC_API_KEY on the backend to use this tab (see README). The other tabs work without it.'
            : error}
        </div>
      )}

      {result && !result.answerable && (
        <div className="bg-turmeric/10 text-charcoal border border-turmeric/30 rounded-xl px-4 py-3 text-sm">
          This isn't something the data can answer — try asking about restaurant ratings, cost, location, or cuisine in Bengaluru.
        </div>
      )}

      {result && result.answerable && result.blocked && (
        <div className="bg-vermillion/10 text-vermillion border border-vermillion/30 rounded-xl px-4 py-3 text-sm">
          Blocked by the safety guardrail: {result.block_reason}
        </div>
      )}

      {result && result.answerable && !result.blocked && (
        <div className="card p-5">
          <details className="mb-3">
            <summary className="cursor-pointer text-sm font-semibold text-inkSoft">Generated SQL</summary>
            <pre className="bg-charcoal text-cream text-xs rounded-lg p-3 mt-2 overflow-x-auto">{result.sql}</pre>
          </details>

          <div className="overflow-x-auto mb-3">
            <table className="w-full text-sm">
              <thead>
                <tr>
                  {result.columns.map((c) => (
                    <th key={c} className="bg-creamDeep text-left px-3 py-2 font-display border-b-2 border-vermillion">{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.rows.map((row, i) => (
                  <tr key={i}>
                    {row.map((val, j) => (
                      <td key={j} className="px-3 py-2 border-b border-charcoal/10">{val === null ? '—' : String(val)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="font-semibold">{result.explanation}</p>
        </div>
      )}
    </div>
  )
}
