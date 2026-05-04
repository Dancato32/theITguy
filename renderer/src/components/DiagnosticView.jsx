import React from 'react'
import { AlertTriangle, CheckCircle, Info, Wrench } from 'lucide-react'

function metricColor(pct) {
  if (pct >= 90) return '#ef4444'
  if (pct >= 75) return '#eab308'
  return '#22c55e'
}

function MetricBar({ icon, label, value, pct, detail }) {
  const color = metricColor(pct)
  return (
    <div className="metric-row">
      <div className="metric-icon" style={{ background: `${color}18` }}>
        <span>{icon}</span>
      </div>
      <div className="metric-info">
        <div className="metric-label">{label}</div>
        <div className="metric-bar-wrap">
          <div className="metric-bar" style={{ width: `${pct}%`, background: color }} />
        </div>
        {detail && <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>{detail}</div>}
      </div>
      <div className="metric-value" style={{ color }}>{value}</div>
    </div>
  )
}

function IssueRow({ issue, onFix }) {
  const icons   = { critical: '🚨', warning: '⚠️', info: 'ℹ️' }
  const classes  = { critical: 'red', warning: 'yellow', info: 'blue' }
  const severity = issue.severity || 'info'

  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10, padding: '9px 0', borderBottom: '1px solid var(--border)' }}>
      <span style={{ fontSize: 16, flexShrink: 0, marginTop: 1 }}>{icons[severity]}</span>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', marginBottom: 3, lineHeight: 1.4 }}>
          {issue.plain_english || issue.description}
        </div>
        {issue.why_it_matters && (
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
            {issue.why_it_matters}
          </div>
        )}
        <div className={`badge ${classes[severity]}`} style={{ marginTop: 5 }}>
          {severity === 'critical' ? 'Needs attention now' : severity === 'warning' ? 'Worth fixing' : 'Minor note'}
        </div>
      </div>
      {issue.auto_fixable && (
        <button
          className="btn btn-primary"
          style={{ padding: '6px 12px', fontSize: 11, flexShrink: 0 }}
          onClick={() => onFix(issue.id)}
        >
          <Wrench size={11} />
          Fix
        </button>
      )}
    </div>
  )
}

export default function DiagnosticView({ health, scanResult, onFix }) {
  if (!health && !scanResult) return null

  const d = scanResult || health
  const cpu    = d.cpu    || {}
  const memory = d.memory || {}
  const disks  = Array.isArray(d.disk) ? d.disk : (d.disk ? [d.disk] : [])
  const issues = d.issues || []
  const aiSum  = d.ai_summary || {}
  const uptime = d.uptime

  const critCount = issues.filter(i => i.severity === 'critical').length
  const warnCount = issues.filter(i => i.severity === 'warning').length

  return (
    <>
      {/* AI Summary */}
      {aiSum.headline && (
        <div className="card anim-slide-up">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 10 }}>
            <span style={{ fontSize: 20 }}>🤖</span>
            <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-primary)' }}>{aiSum.headline}</div>
          </div>
          {aiSum.top_issues?.length > 0 && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4, marginBottom: 8 }}>
              {aiSum.top_issues.map((iss, i) => (
                <div key={i} style={{ fontSize: 12, color: 'var(--text-secondary)', display: 'flex', gap: 6, alignItems: 'flex-start' }}>
                  <span style={{ color: 'var(--yellow)', flexShrink: 0 }}>•</span> {iss}
                </div>
              ))}
            </div>
          )}
          {aiSum.quick_wins?.length > 0 && (
            <div style={{ fontSize: 12, color: 'var(--green)', display: 'flex', gap: 6, alignItems: 'flex-start' }}>
              <span>⚡</span>
              <span>Quick win: {aiSum.quick_wins[0]}</span>
            </div>
          )}
          {aiSum.reassurance && (
            <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 8, fontStyle: 'italic' }}>
              {aiSum.reassurance}
            </div>
          )}
        </div>
      )}

      {/* Vitals */}
      {(cpu.usage !== undefined || memory.percent !== undefined || disks.length > 0) && (
        <div className="card">
          <div className="card-title">System Vitals</div>
          {cpu.usage !== undefined && (
            <MetricBar
              icon="⚡"
              label="Processor"
              value={`${Math.round(cpu.usage)}%`}
              pct={cpu.usage}
              detail={cpu.freq_mhz ? `${Math.round(cpu.freq_mhz)} MHz · ${cpu.cores} cores` : undefined}
            />
          )}
          {memory.percent !== undefined && (
            <MetricBar
              icon="🧠"
              label="Memory"
              value={`${Math.round(memory.percent)}%`}
              pct={memory.percent}
              detail={memory.used_gb !== undefined ? `${memory.used_gb?.toFixed(1)}GB used of ${memory.total_gb?.toFixed(0)}GB` : undefined}
            />
          )}
          {disks.map((disk, i) => (
            <MetricBar
              key={i}
              icon="💾"
              label={`Storage${disks.length > 1 ? ` (${disk.drive})` : ''}`}
              value={`${Math.round(disk.percent)}%`}
              pct={disk.percent}
              detail={disk.free_gb !== undefined ? `${disk.free_gb?.toFixed(1)}GB free of ${disk.total_gb?.toFixed(0)}GB` : undefined}
            />
          ))}
          {d.temps && d.temps.length > 0 && (() => {
            const hottest = d.temps.reduce((a, b) => a.celsius > b.celsius ? a : b)
            return (
              <MetricBar
                icon="🌡️"
                label="Temperature"
                value={`${Math.round(hottest.celsius)}°C`}
                pct={Math.min(100, (hottest.celsius / 100) * 100)}
                detail={hottest.label}
              />
            )
          })()}
          {uptime && (
            <div style={{ marginTop: 10, display: 'flex', alignItems: 'center', gap: 6 }}>
              <span className="uptime-chip">⏱ On for {uptime}</span>
            </div>
          )}
        </div>
      )}

      {/* Issues */}
      {issues.length > 0 && (
        <div className="card">
          <div className="card-title" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span>Issues Found</span>
            <div style={{ display: 'flex', gap: 5 }}>
              {critCount > 0 && <span className="badge red">{critCount} critical</span>}
              {warnCount > 0 && <span className="badge yellow">{warnCount} warnings</span>}
            </div>
          </div>
          <div className="scrollable-list">
            {issues.map((issue, i) => (
              <IssueRow key={i} issue={issue} onFix={onFix} />
            ))}
          </div>
        </div>
      )}

      {/* Top processes */}
      {d.top_processes && d.top_processes.length > 0 && (() => {
        const heavy = d.top_processes.filter(p => p.cpu_percent > 3).slice(0, 5)
        if (!heavy.length) return null
        return (
          <div className="card">
            <div className="card-title">Busiest Programs</div>
            {heavy.map((p, i) => (
              <div key={i} className="process-row">
                <div className="process-name">{p.name}</div>
                <div className="process-cpu" style={{ color: p.cpu_percent > 30 ? 'var(--red)' : 'var(--text-secondary)' }}>
                  {p.cpu_percent?.toFixed(1)}% CPU
                </div>
                {p.memory_percent && (
                  <div className="process-cpu" style={{ marginLeft: 4 }}>
                    {p.memory_percent?.toFixed(1)}% RAM
                  </div>
                )}
              </div>
            ))}
          </div>
        )
      })()}

      {/* All clear */}
      {issues.length === 0 && scanResult && (
        <div className="empty-state" style={{ background: 'var(--bg-card)', borderRadius: 'var(--radius-lg)', border: '1px solid var(--border)' }}>
          <span className="emoji">✅</span>
          <h3>All clear!</h3>
          <p>Your computer is in great shape. I didn't find anything to fix.</p>
        </div>
      )}
    </>
  )
}
