export default function KPICard({ label, value }) {
  return (
    <div className="card text-center py-4 px-3 cursor-default">
      <div className="font-display font-extrabold text-2xl text-vermillion">{value}</div>
      <div className="text-xs text-inkSoft uppercase tracking-wide mt-1">{label}</div>
    </div>
  )
}
