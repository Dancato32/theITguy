import React, { forwardRef } from 'react'
import { CheckCircle, Loader, Circle } from 'lucide-react'

const RepairFlow = forwardRef(function RepairFlow({ steps, celebration }, ref) {
  if (!steps?.length && !celebration) return null

  return (
    <div className="card">
      {celebration ? (
        <div className="celebration">
          <span className="big-emoji">🎉</span>
          <h2>Done!</h2>
          <p>{celebration}</p>
        </div>
      ) : (
        <>
          <div className="card-title">Repairing…</div>
          {steps.map((step, i) => {
            const isLast   = i === steps.length - 1
            const isDone   = !isLast || celebration
            const isActive = isLast && !celebration

            return (
              <div key={i} className="repair-step" style={{ animationDelay: `${i * 60}ms` }}>
                <div className={`step-icon ${isDone ? 'done' : isActive ? 'active' : 'pending'}`}>
                  {isDone
                    ? <CheckCircle size={12} />
                    : isActive
                      ? <Loader size={12} className="anim-spin" />
                      : <Circle size={12} />}
                </div>
                <div className={`step-text ${isDone ? 'done' : isActive ? 'active' : 'pending'}`}>
                  {step.message}
                  {step.detail && (
                    <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>{step.detail}</div>
                  )}
                </div>
              </div>
            )
          })}
          {/* Scroll anchor */}
          <div ref={ref} />
        </>
      )}
    </div>
  )
})

export default RepairFlow
