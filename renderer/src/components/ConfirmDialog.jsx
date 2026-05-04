import React from 'react'
import { AlertTriangle, X } from 'lucide-react'

export default function ConfirmDialog({ confirm, onConfirm, onCancel }) {
  if (!confirm) return null

  const isRisky = confirm.risk === 'medium'
  const steps   = confirm.steps || []

  return (
    <div className="overlay">
      <div className="confirm-panel">
        {/* Handle bar */}
        <div style={{ width: 36, height: 4, background: 'var(--border-active)', borderRadius: 99, margin: '0 auto 20px' }} />

        {/* Icon + Title */}
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12, marginBottom: 14 }}>
          <div style={{
            width: 40, height: 40, borderRadius: 12, flexShrink: 0,
            background: isRisky ? 'var(--yellow-dim)' : 'var(--green-dim)',
            display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 20
          }}>
            {isRisky ? '⚠️' : '🔧'}
          </div>
          <div>
            <div style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 4 }}>
              {confirm.title || 'Ready to fix this?'}
            </div>
            {isRisky && (
              <span className="badge yellow">Heads up — this changes a setting</span>
            )}
          </div>
        </div>

        {/* Explanation */}
        <div style={{
          fontSize: 14, color: 'var(--text-secondary)', lineHeight: 1.65,
          background: 'var(--bg-elevated)', borderRadius: 'var(--radius-md)',
          padding: '12px 14px', marginBottom: 14, border: '1px solid var(--border)'
        }}>
          {confirm.explanation}
        </div>

        {/* Steps (if present) */}
        {steps.length > 0 && (
          <div style={{ marginBottom: 14 }}>
            <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.6px', marginBottom: 8 }}>
              What I'll do:
            </div>
            {steps.map((step, i) => (
              <div key={i} style={{ display: 'flex', gap: 8, alignItems: 'flex-start', padding: '6px 0', borderBottom: i < steps.length - 1 ? '1px solid var(--border)' : 'none' }}>
                <span style={{ color: 'var(--green)', fontSize: 12, marginTop: 2, flexShrink: 0 }}>✓</span>
                <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                  {step.description || step}
                  {step.reversible === false && (
                    <span className="badge yellow" style={{ marginLeft: 6, fontSize: 10 }}>not reversible</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Detail (package info etc.) */}
        {confirm.detail && !steps.length && (
          <div style={{
            fontSize: 12, color: 'var(--text-muted)', fontFamily: 'monospace',
            background: 'var(--bg-base)', borderRadius: 'var(--radius-sm)',
            padding: '8px 12px', marginBottom: 14, border: '1px solid var(--border)',
            whiteSpace: 'pre-wrap', maxHeight: 100, overflowY: 'auto'
          }}>
            {confirm.detail}
          </div>
        )}

        {/* Warning */}
        {confirm.warning && (
          <div style={{
            display: 'flex', gap: 8, alignItems: 'flex-start',
            background: 'var(--yellow-dim)', border: '1px solid rgba(234,179,8,0.2)',
            borderRadius: 'var(--radius-sm)', padding: '10px 12px', marginBottom: 14
          }}>
            <AlertTriangle size={14} style={{ color: 'var(--yellow)', flexShrink: 0, marginTop: 1 }} />
            <div style={{ fontSize: 12, color: 'var(--yellow)', lineHeight: 1.5 }}>{confirm.warning}</div>
          </div>
        )}

        {/* Action buttons */}
        <div style={{ display: 'flex', gap: 10 }}>
          <button className="btn btn-ghost" style={{ flex: 1 }} onClick={onCancel}>
            Not now
          </button>
          <button className="btn btn-primary" style={{ flex: 2 }} onClick={onConfirm}>
            ✓ {confirm.button || 'Yes, do it'}
          </button>
        </div>

        {/* Reassurance */}
        <div style={{ fontSize: 11, color: 'var(--text-muted)', textAlign: 'center', marginTop: 12, lineHeight: 1.5 }}>
          theITguy will show you exactly what it's doing at each step.
        </div>
      </div>
    </div>
  )
}
