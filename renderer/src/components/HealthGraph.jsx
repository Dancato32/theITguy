import React from 'react'
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'

function scoreColor(score) {
  if (score >= 70) return '#22c55e'
  if (score >= 40) return '#eab308'
  return '#ef4444'
}

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  const val = payload[0]?.value
  const color = scoreColor(val)
  return (
    <div style={{
      background: 'var(--bg-elevated)', border: '1px solid var(--border-active)',
      borderRadius: 'var(--radius-md)', padding: '10px 14px',
      boxShadow: 'var(--shadow-md)'
    }}>
      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 4 }}>{label}</div>
      <div style={{ fontSize: 22, fontWeight: 800, color, lineHeight: 1 }}>{val}</div>
      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>health score</div>
    </div>
  )
}

export default function HealthGraph({ data }) {
  if (!data || data.length === 0) {
    return (
      <div className="card">
        <div className="card-title">Health History</div>
        <div className="empty-state">
          <span className="emoji">📊</span>
          <h3>No history yet</h3>
          <p>theITguy tracks your computer's health score over time. Check back after a day of monitoring.</p>
        </div>
      </div>
    )
  }

  // Format timestamps to readable labels
  const formatted = data.map(d => ({
    ...d,
    label: new Date(d.timestamp || d.time).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' }),
    shortLabel: new Date(d.timestamp || d.time).toLocaleDateString('en-US', { weekday: 'short' }),
    score: Math.round(d.score || d.health_score || 0)
  }))

  const latest  = formatted[formatted.length - 1]
  const oldest  = formatted[0]
  const delta   = latest?.score - oldest?.score
  const deltaColor = delta >= 0 ? '#22c55e' : '#ef4444'
  const deltaLabel = delta >= 0 ? `+${delta} pts improvement` : `${delta} pts decline`

  const minScore = Math.max(0, Math.min(...formatted.map(d => d.score)) - 10)
  const gradColor = scoreColor(latest?.score)

  return (
    <div className="card">
      <div className="card-title" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <span>7-Day Health History</span>
        {data.length > 1 && (
          <span style={{ fontSize: 11, color: deltaColor, fontWeight: 600 }}>{deltaLabel}</span>
        )}
      </div>

      {/* Summary row */}
      <div style={{ display: 'flex', gap: 10, marginBottom: 16 }}>
        {[
          { label: 'Today', value: latest?.score, color: scoreColor(latest?.score) },
          { label: 'Avg', value: Math.round(formatted.reduce((a, b) => a + b.score, 0) / formatted.length), color: 'var(--text-secondary)' },
          { label: 'Low', value: Math.min(...formatted.map(d => d.score)), color: 'var(--text-muted)' },
        ].map(stat => (
          <div key={stat.label} style={{
            flex: 1, textAlign: 'center', padding: '10px 6px',
            background: 'var(--bg-elevated)', borderRadius: 'var(--radius-sm)',
            border: '1px solid var(--border)'
          }}>
            <div style={{ fontSize: 20, fontWeight: 800, color: stat.color, lineHeight: 1 }}>{stat.value}</div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 3 }}>{stat.label}</div>
          </div>
        ))}
      </div>

      {/* Chart */}
      <div style={{ height: 140 }}>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={formatted} margin={{ top: 5, right: 4, left: -20, bottom: 0 }}>
            <defs>
              <linearGradient id="scoreGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%"  stopColor={gradColor} stopOpacity={0.3} />
                <stop offset="95%" stopColor={gradColor} stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
            <XAxis
              dataKey="shortLabel"
              tick={{ fontSize: 10, fill: '#525252', fontFamily: 'Inter' }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              domain={[minScore, 100]}
              tick={{ fontSize: 10, fill: '#525252', fontFamily: 'Inter' }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip content={<CustomTooltip />} cursor={{ stroke: 'var(--border-active)', strokeWidth: 1 }} />
            <Area
              type="monotone"
              dataKey="score"
              stroke={gradColor}
              strokeWidth={2}
              fill="url(#scoreGrad)"
              dot={{ r: 3, fill: gradColor, strokeWidth: 0 }}
              activeDot={{ r: 5, fill: gradColor, strokeWidth: 2, stroke: 'var(--bg-base)' }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* Repair history */}
      {data.some(d => d.repairs_done) && (
        <div style={{ marginTop: 14 }}>
          <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.6px', marginBottom: 8 }}>
            Recent repairs
          </div>
          {data.filter(d => d.repairs_done).slice(-5).reverse().map((d, i) => (
            <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '6px 0', borderBottom: '1px solid var(--border)' }}>
              <span style={{ fontSize: 12, color: 'var(--green)' }}>✓</span>
              <div style={{ flex: 1, fontSize: 12, color: 'var(--text-secondary)' }}>{d.repairs_done}</div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{d.shortLabel}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
