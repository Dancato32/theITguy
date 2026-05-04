import React, { useState, useEffect, useRef, useCallback } from 'react'
import HealthScore from './components/HealthScore.jsx'
import DiagnosticView from './components/DiagnosticView.jsx'
import AlertCard from './components/AlertCard.jsx'
import RepairFlow from './components/RepairFlow.jsx'
import ConfirmDialog from './components/ConfirmDialog.jsx'
import HealthGraph from './components/HealthGraph.jsx'
import { X, Minus, RefreshCw, Send, Mic, Activity, Clock, MessageSquare } from 'lucide-react'

const BACKEND = 'http://localhost:8765'
const WS_URL  = 'ws://localhost:8765/ws'

// ─── Views ───────────────────────────────────────────────────────────────
const VIEWS = { IDLE: 'idle', REACTIVE: 'reactive', DIAGNOSING: 'diagnosing', RESULTS: 'results', REPAIRING: 'repairing', HISTORY: 'history', ONBOARDING: 'onboarding' }

export default function App() {
  const [view, setView]               = useState(VIEWS.ONBOARDING)
  const [tab, setTab]                 = useState('dashboard') // dashboard | history | ask
  const [health, setHealth]           = useState(null)
  const [alerts, setAlerts]           = useState([])
  const [scanResult, setScanResult]   = useState(null)
  const [repairSteps, setRepairSteps] = useState([])
  const [confirm, setConfirm]         = useState(null)
  const [chatInput, setChatInput]     = useState('')
  const [chatHistory, setChatHistory] = useState([])
  const [isBusy, setIsBusy]           = useState(false)
  const [statusLine, setStatusLine]   = useState('')
  const [diagnosis, setDiagnosis]     = useState(null)
  const [celebration, setCelebration] = useState(null)
  const [historyData, setHistoryData] = useState([])
  const [toast, setToast]             = useState(null)
  const [onboarded, setOnboarded]     = useState(false)

  const wsRef      = useRef(null)
  const pingRef    = useRef(null)
  const inputRef   = useRef(null)
  const repairRef  = useRef(null)

  // ── WebSocket connection ────────────────────────────────────────────────
  const connectWS = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return
    try {
      const ws = new WebSocket(WS_URL)
      wsRef.current = ws

      ws.onopen = () => {
        console.log('[theITguy] WS connected')
        setStatusLine('Connected — monitoring your computer')
      }

      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data)
          handleServerMessage(msg)
        } catch (e) {
          console.error('WS parse error', e)
        }
      }

      ws.onclose = () => {
        console.log('[theITguy] WS closed — retrying in 3s')
        setTimeout(connectWS, 3000)
      }

      ws.onerror = () => ws.close()
    } catch (e) {
      setTimeout(connectWS, 3000)
    }
  }, [])

  // ── Handle server messages ──────────────────────────────────────────────
  const handleServerMessage = (msg) => {
    switch (msg.type) {
      case 'health_update':
        setHealth(msg.data)
        window.taskpilot?.updateTrayStatus(
          msg.data.health_score >= 70 ? 'healthy' :
          msg.data.health_score >= 40 ? 'warning' : 'critical'
        )
        break

      case 'proactive_alert':
        setAlerts(prev => {
          const exists = prev.find(a => a.issue_id === msg.issue_id)
          if (exists) return prev
          return [{ ...msg, id: Date.now() }, ...prev].slice(0, 3)
        })
        window.taskpilot?.updateTrayStatus(
          msg.severity === 'critical' ? 'critical' : 'warning'
        )
        break

      case 'status':
        setStatusLine(msg.message)
        break

      case 'diagnosis':
        setDiagnosis(msg.data)
        setScanResult(msg.data)
        setView(VIEWS.RESULTS)
        setIsBusy(false)
        break

      case 'repair_step':
        setRepairSteps(prev => [...prev, msg])
        setTimeout(() => repairRef.current?.scrollIntoView({ behavior: 'smooth' }), 50)
        break

      case 'repair_complete':
        setCelebration(msg.message)
        setView(VIEWS.REPAIRING)
        setIsBusy(false)
        fetchHistory()
        break

      case 'confirm_required':
        setConfirm(msg)
        break

      case 'scan_start':
        setView(VIEWS.DIAGNOSING)
        setScanResult(null)
        setDiagnosis(null)
        setRepairSteps([])
        break

      case 'scan_complete':
        setScanResult(msg.data)
        setView(VIEWS.RESULTS)
        setIsBusy(false)
        break

      case 'chat_response':
        setChatHistory(prev => [...prev, {
          role: 'aria',
          content: msg.message,
          action_type: msg.action_type,
          action_name: msg.action_name,
          params: msg.params
        }])
        setIsBusy(false)
        break

      case 'error':
        showToast('⚠ ' + msg.message, 'warning')
        setIsBusy(false)
        break

      default:
        break
    }
  }

  // ── Fetch health history ────────────────────────────────────────────────
  const fetchHistory = async () => {
    try {
      const r = await fetch(`${BACKEND}/health/history`)
      const d = await r.json()
      setHistoryData(d)
    } catch (_) {}
  }

  // ── Live health polling (fallback for when WS isn't streaming) ──────────
  const pollHealth = async () => {
    try {
      const r = await fetch(`${BACKEND}/health/live`)
      const d = await r.json()
      setHealth(d)
    } catch (_) {}
  }

  // ── Init ────────────────────────────────────────────────────────────────
  useEffect(() => {
    connectWS()
    pollHealth()
    fetchHistory()

    const interval = setInterval(pollHealth, 5000)

    // Listen for Electron events
    window.taskpilot?.onRunScan(() => runScan())
    window.taskpilot?.onActivateReactiveMode(() => {
      setTab('ask')
      setView(VIEWS.REACTIVE)
      setTimeout(() => inputRef.current?.focus(), 100)
    })

    // Show onboarding only on first launch
    const seen = localStorage.getItem('itguy_onboarded')
    if (seen) setOnboarded(true)

    return () => {
      clearInterval(interval)
      window.taskpilot?.removeAllListeners('run-scan')
      window.taskpilot?.removeAllListeners('activate-reactive-mode')
    }
  }, [connectWS])

  // ── Actions ─────────────────────────────────────────────────────────────
  const send = (msg) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(msg))
    }
  }

  const runScan = () => {
    setView(VIEWS.DIAGNOSING)
    setRepairSteps([])
    setScanResult(null)
    setCelebration(null)
    send({ type: 'run_scan' })
  }

  const sendUserCommand = () => {
    // We now use chat_message instead of user_command
    const text = chatInput.trim()
    if (!text || isBusy) return
    
    setChatHistory(prev => [...prev, { role: 'user', content: text }])
    setChatInput('')
    setIsBusy(true)
    setRepairSteps([])
    setCelebration(null)
    
    send({ type: 'chat_message', text })
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendUserCommand()
    }
  }

  const runQuickFix = (issue_id) => {
    setRepairSteps([])
    setCelebration(null)
    setView(VIEWS.REPAIRING)
    setIsBusy(true)
    send({ type: 'quick_fix', issue_id })
  }

  const runAction = (action, params = {}) => {
    setRepairSteps([])
    setCelebration(null)
    setView(VIEWS.REPAIRING)
    setIsBusy(true)
    send({ type: 'run_action', action, params })
  }

  const confirmAction = (action_id, confirmed) => {
    setConfirm(null)
    send({ type: 'confirm', action_id, confirmed })
    if (confirmed) {
      setView(VIEWS.REPAIRING)
      setIsBusy(true)
    }
  }

  const dismissAlert = (id) => setAlerts(prev => prev.filter(a => a.id !== id))

  const showToast = (msg, type = 'info') => {
    setToast({ msg, type })
    setTimeout(() => setToast(null), 3500)
  }

  const completeOnboarding = () => {
    localStorage.setItem('itguy_onboarded', '1')
    setOnboarded(true)
    runScan()
  }

  // ── Render ───────────────────────────────────────────────────────────────
  return (
    <div className="app-shell">
      {/* Header */}
      <div className="header">
        <div className="header-brand">
          <div className="header-logo">🤖</div>
          <div>
            <div className="header-title">theITguy</div>
            <div className="header-sub">{statusLine || 'AI Computer Doctor'}</div>
          </div>
        </div>
        <div className="header-actions">
          <button className="icon-btn" onClick={runScan} title="Run scan">
            <RefreshCw size={13} className={isBusy ? 'anim-spin' : ''} />
          </button>
          <button className="icon-btn" onClick={() => window.taskpilot?.hideWindow()} title="Hide">
            <Minus size={13} />
          </button>
        </div>
      </div>

      {/* Proactive alerts */}
      {alerts.length > 0 && (
        <div style={{ padding: '8px 16px 0', display: 'flex', flexDirection: 'column', gap: 6 }}>
          {alerts.map(alert => (
            <AlertCard key={alert.id} alert={alert} onDismiss={() => dismissAlert(alert.id)} onFix={() => runQuickFix(alert.issue_id)} />
          ))}
        </div>
      )}

      {/* Toast */}
      {toast && (
        <div className="toast">
          <span>{toast.msg}</span>
        </div>
      )}

      {/* Confirm dialog */}
      {confirm && (
        <ConfirmDialog
          confirm={confirm}
          onConfirm={() => confirmAction(confirm.action_id, true)}
          onCancel={() => confirmAction(confirm.action_id, false)}
        />
      )}

      {/* Nav tabs (after onboarding) */}
      {onboarded && (
        <div className="nav-tabs" style={{ marginTop: 8 }}>
          <button className={`nav-tab ${tab === 'dashboard' ? 'active' : ''}`} onClick={() => setTab('dashboard')}>
            <Activity size={11} style={{ marginRight: 4, verticalAlign: 'middle' }} />
            Dashboard
          </button>
          <button className={`nav-tab ${tab === 'ask' ? 'active' : ''}`} onClick={() => { setTab('ask'); setTimeout(() => inputRef.current?.focus(), 100) }}>
            <MessageSquare size={11} style={{ marginRight: 4, verticalAlign: 'middle' }} />
            Ask theITguy
          </button>
          <button className={`nav-tab ${tab === 'history' ? 'active' : ''}`} onClick={() => { setTab('history'); fetchHistory() }}>
            <Clock size={11} style={{ marginRight: 4, verticalAlign: 'middle' }} />
            History
          </button>
        </div>
      )}

      {/* Content */}
      <div className="content">
        {/* ── Onboarding ── */}
        {!onboarded && (
          <div className="onboarding">
            <div className="logo-big">🤖</div>
            <h1>Meet theITguy</h1>
            <p>Your computer now has an AI that watches over it — catching problems before they slow you down, and fixing them automatically.</p>
            <div className="feature-list">
              <div className="feature-item">
                <span className="feature-icon">🛡️</span>
                <div className="feature-text"><strong>24/7 Monitoring</strong><br/>Quietly watches your computer's health in the background</div>
              </div>
              <div className="feature-item">
                <span className="feature-icon">🔧</span>
                <div className="feature-text"><strong>Auto Repair</strong><br/>Fixes common issues before you even notice them</div>
              </div>
              <div className="feature-item">
                <span className="feature-icon">💬</span>
                <div className="feature-text"><strong>Just Ask</strong><br/>"My computer is slow" — and it diagnoses the cause</div>
              </div>
            </div>
            <button className="btn btn-primary btn-full" onClick={completeOnboarding}>
              ✓ Start Monitoring My Computer
            </button>
          </div>
        )}

        {/* ── Dashboard tab ── */}
        {onboarded && tab === 'dashboard' && (
          <>
            {/* Health score */}
            <HealthScore score={health?.health_score ?? health?.score} />

            {/* Live diagnostics */}
            {(view === VIEWS.IDLE || view === VIEWS.RESULTS || view === VIEWS.REPAIRING) && (
              <DiagnosticView health={health} scanResult={scanResult} onFix={runQuickFix} />
            )}

            {/* Diagnosing animation */}
            {view === VIEWS.DIAGNOSING && (
              <div className="card" style={{ textAlign: 'center', padding: '24px 16px' }}>
                <div className="scanning-dots" style={{ marginBottom: 12 }}>
                  <div className="scanning-dot" />
                  <div className="scanning-dot" />
                  <div className="scanning-dot" />
                </div>
                <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-primary)', marginBottom: 6 }}>Scanning your computer…</div>
                <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>{statusLine || 'Checking everything...'}</div>
              </div>
            )}

            {/* Repair flow */}
            {(view === VIEWS.REPAIRING || repairSteps.length > 0) && (
              <RepairFlow steps={repairSteps} celebration={celebration} ref={repairRef} />
            )}

            {/* Quick scan button */}
            {view !== VIEWS.DIAGNOSING && (
              <button className="btn btn-primary btn-full" onClick={runScan} disabled={isBusy}>
                {isBusy ? <><span className="spinner" style={{ borderTopColor: '#fff' }} /> Working…</> : '🔍 Run Full Scan'}
              </button>
            )}
          </>
        )}

        {/* ── Ask tab ── */}
        {onboarded && tab === 'ask' && (
          <div className="chat-container" style={{ padding: '16px', display: 'flex', flexDirection: 'column', gap: '12px', height: '100%', overflowY: 'auto' }}>
            {chatHistory.length === 0 ? (
              <div className="empty-state" style={{ marginTop: '40px' }}>
                <span className="emoji">💬</span>
                <h3>Talk to ARIA</h3>
                <p>Tell me in plain English — like texting a friend. I'll figure out what's going on and fix it.</p>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6, width: '100%', textAlign: 'left', marginTop: 16 }}>
                  {["My computer is really slow lately", "Install VLC for me", "What accounts do you manage?"].map(ex => (
                    <button key={ex} className="btn btn-ghost" style={{ justifyContent: 'flex-start', fontSize: 13, padding: '10px 14px', borderRadius: 8, backgroundColor: 'var(--bg-secondary)' }}
                      onClick={() => { setChatInput(ex); setTimeout(() => inputRef.current?.focus(), 50) }}>
                      "{ex}"
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              chatHistory.map((msg, i) => (
                <div key={i} style={{ display: 'flex', justifyContent: msg.role === 'user' ? 'flex-end' : 'flex-start' }}>
                  <div style={{ 
                    maxWidth: '85%', 
                    padding: '10px 14px', 
                    borderRadius: '12px', 
                    backgroundColor: msg.role === 'user' ? 'var(--blue)' : 'var(--bg-secondary)',
                    color: msg.role === 'user' ? '#fff' : 'var(--text-primary)',
                    fontSize: '14px',
                    lineHeight: '1.5'
                  }}>
                    {msg.content}
                    
                    {/* Render action button if Brain is requesting permission */}
                    {msg.role === 'aria' && msg.action_type === 'request_permission' && (
                      <div style={{ marginTop: 12, borderTop: '1px solid rgba(255,255,255,0.1)', paddingTop: 12 }}>
                        <button 
                          className="btn btn-primary" 
                          style={{ padding: '6px 12px', fontSize: '13px', width: '100%', backgroundColor: 'var(--green)', border: 'none' }}
                          onClick={() => {
                            setChatHistory(prev => [...prev, { role: 'user', content: 'Yes, go ahead.' }])
                            setIsBusy(true)
                            send({ type: 'chat_message', text: 'yes' })
                          }}
                        >
                          ✓ Approve Action
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              ))
            )}
            
            {(view === VIEWS.REPAIRING || repairSteps.length > 0) && (
              <RepairFlow steps={repairSteps} celebration={celebration} ref={repairRef} />
            )}
          </div>
        )}

        {/* ── History tab ── */}
        {onboarded && tab === 'history' && (
          <HealthGraph data={historyData} />
        )}
      </div>

      {/* Chat bar (Ask tab only) */}
      {onboarded && tab === 'ask' && (
        <div className="chat-bar">
          <textarea
            ref={inputRef}
            className="chat-input"
            placeholder="What's wrong with your computer?"
            value={chatInput}
            onChange={e => setChatInput(e.target.value)}
            onKeyDown={handleKeyDown}
            rows={1}
            disabled={isBusy}
          />
          <button className="send-btn" onClick={sendUserCommand} disabled={isBusy || !chatInput.trim()}>
            {isBusy ? <span className="spinner" style={{ width: 14, height: 14, borderTopColor: '#fff' }} /> : <Send size={15} />}
          </button>
        </div>
      )}
    </div>
  )
}
