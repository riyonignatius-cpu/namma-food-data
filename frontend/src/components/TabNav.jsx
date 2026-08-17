const TABS = ['Dashboard', 'Ask a question', 'Predict a rating', 'Eval results']

export default function TabNav({ active, onChange }) {
  return (
    <div className="inline-flex gap-1.5 bg-creamDeep p-1.5 rounded-pill mb-6">
      {TABS.map((tab) => (
        <button
          key={tab}
          onClick={() => onChange(tab)}
          className={`font-display font-bold rounded-pill px-5 py-1.5 text-sm transition-all duration-150 ${
            active === tab
              ? 'bg-vermillion text-cream shadow-sm'
              : 'text-inkSoft hover:text-charcoal hover:bg-white/60'
          }`}
        >
          {tab}
        </button>
      ))}
    </div>
  )
}
