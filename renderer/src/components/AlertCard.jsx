import React from 'react'
import { X, Zap } from 'lucide-react'

export default function AlertCard({ alert, onDismiss, onFix }) {
  const severity = alert.severity || 'warning'

  const icons = { critical: '🚨', warning: '⚠️', info: 'ℹ️' }
  const icon  = icons[severity] || '⚠️'

  return (
    <div className={`alert-card ${severity === 'critical' ? 'critical' : severity === 'info' ? 'info' : 'warning'}`}>
      {/* Top row */}
      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10 }}>
        <span style={{ fontSize: 18, flexShrink: 0 }}>{icon}</span>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', lineHeight: 1.4, marginBottom: 3 }}>
            {alert.message || alert.user_friendly || 'Something needs your attention'}
          </div>
          {alert.why_it_matters && (
            <div style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
              {alert.why_it_matters}
            </div>
          )}
        </div>
        <button
          onClick={onDismiss}
          style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)', padding: 2, flexShrink: 0 }}
          title="Dismiss"
        >
          <X size={14} />
        </button>
      </div>

      {/* Actions */}
      <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        {alert.fix_available !== false && (
          <button className="btn btn-primary" style={{ padding: '7px 14px', fontSize: 12, flex: 1 }} onClick={onFix}>
            <Zap size={12} />
            {alert.fix_label || 'Fix this now'}
          </button>
        )}
        <button className="btn btn-ghost" style={{ padding: '7px 14px', fontSize: 12 }} onClick={onDismiss}>
          Later
        </button>
      </div>
    </div>
  )
}
