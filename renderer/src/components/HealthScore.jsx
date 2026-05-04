import React, { useEffect, useRef } from 'react'

// Animated SVG ring showing health score 0–100
export default function HealthScore({ score }) {
  const scoreVal = typeof score === 'number' ? Math.max(0, Math.min(100, score)) : null
  const prevRef = useRef(0)

  useEffect(() => { if (scoreVal !== null) prevRef.current = scoreVal }, [scoreVal])

  const color =
    scoreVal === null  ? '#525252' :
    scoreVal >= 70     ? '#22c55e' :
    scoreVal >= 40     ? '#eab308' : '#ef4444'

  const glow =
    scoreVal === null  ? 'none' :
    scoreVal >= 70     ? '0 0 20px rgba(34,197,94,0.5)' :
    scoreVal >= 40     ? '0 0 20px rgba(234,179,8,0.5)' :
                         '0 0 20px rgba(239,68,68,0.5)'

  const label =
    scoreVal === null  ? 'Connecting…' :
    scoreVal >= 85     ? 'Your computer is healthy' :
    scoreVal >= 70     ? 'Looking pretty good' :
    scoreVal >= 55     ? 'A few things to look at' :
    scoreVal >= 40     ? 'Some issues need attention' :
    scoreVal >= 20     ? 'Your computer needs help' :
                         'Critical — let\'s fix this now'

  // SVG ring
  const radius = 54
  const circ   = 2 * Math.PI * radius
  const filled = scoreVal !== null ? (scoreVal / 100) * circ : 0
  const dash   = `${filled} ${circ}`

  const pulseAnim =
    scoreVal === null ? '' :
    scoreVal >= 70    ? 'pulse-green 3s ease-in-out infinite' :
    scoreVal >= 40    ? 'pulse-yellow 3s ease-in-out infinite' :
                        'pulse-red 2s ease-in-out infinite'

  return (
    <div className="card score-section" style={{ alignItems: 'center', gap: 10 }}>
      {/* Ring */}
      <div style={{ position: 'relative', width: 140, height: 140 }}>
        <svg width="140" height="140" style={{ transform: 'rotate(-90deg)' }}>
          {/* Track */}
          <circle cx="70" cy="70" r={radius} fill="none" stroke="#1a1a1a" strokeWidth="10" />
          {/* Fill */}
          <circle
            cx="70" cy="70" r={radius}
            fill="none"
            stroke={color}
            strokeWidth="10"
            strokeLinecap="round"
            strokeDasharray={dash}
            strokeDashoffset="0"
            style={{
              transition: 'stroke-dasharray 800ms cubic-bezier(0.4,0,0.2,1), stroke 500ms ease',
              filter: scoreVal !== null ? `drop-shadow(0 0 8px ${color}88)` : 'none'
            }}
          />
        </svg>
        {/* Center text */}
        <div style={{
          position: 'absolute', inset: 0,
          display: 'flex', flexDirection: 'column',
          alignItems: 'center', justifyContent: 'center',
          animation: pulseAnim,
          borderRadius: '50%'
        }}>
          <div style={{ fontSize: scoreVal !== null ? 32 : 20, fontWeight: 800, color, lineHeight: 1, letterSpacing: -1 }}>
            {scoreVal !== null ? scoreVal : '…'}
          </div>
          {scoreVal !== null && (
            <div style={{ fontSize: 11, color: 'var(--text-muted)', fontWeight: 500 }}>/100</div>
          )}
        </div>
      </div>

      {/* Label */}
      <div className="score-label-main" style={{ color }}>
        {scoreVal !== null && (
          <span style={{
            display: 'inline-block',
            width: 8, height: 8,
            borderRadius: '50%',
            background: color,
            boxShadow: glow,
            marginRight: 6,
            verticalAlign: 'middle'
          }} />
        )}
        {label}
      </div>
      <div className="score-subtext">
        {scoreVal === null
          ? 'Connecting to theITguy backend…'
          : scoreVal >= 70
            ? 'Everything looks good. I\'ll keep watching.'
            : 'Run a scan to see what I can fix.'}
      </div>
    </div>
  )
}
