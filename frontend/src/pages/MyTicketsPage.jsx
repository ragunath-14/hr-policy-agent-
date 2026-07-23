import { useState, useEffect } from 'react'
import { listMyTickets } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import { TicketIcon } from '../components/Icons'

function StatusBadge({ status }) {
  const isOpen = status === 'open'
  return (
    <span className={`status-badge-pill ${isOpen ? 'status-open' : 'status-resolved'}`}>
      <span className="status-dot-inner" />
      {isOpen ? 'Open / Under Review' : 'Resolved'}
    </span>
  )
}

export default function MyTicketsPage() {
  const { token, user } = useAuth()
  const [tickets, setTickets] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  async function load() {
    setLoading(true)
    setError('')
    try {
      const data = await listMyTickets(token)
      setTickets(data.tickets || [])
    } catch (err) {
      setError(err.message || 'Failed to load tickets')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (token) {
      load()
    }
  }, [token])

  return (
    <div className="main-content" style={{ overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
      <div className="admin-page">
        <div className="admin-header">
          <div className="admin-title-section">
            <h1>My Support Tickets</h1>
            <p>View the status and answers for tickets you have submitted to HR</p>
          </div>
          <div className="admin-user-bar">
            <div className="admin-user-avatar">
              {(user?.full_name || user?.username || 'U').charAt(0).toUpperCase()}
            </div>
            <div>
              <div className="admin-user-name">{user?.full_name || user?.username}</div>
              {user?.team_name && <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{user.team_name}</div>}
            </div>
          </div>
        </div>

        <div className="card" style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
          <div className="card-header">
            <span className="card-icon card-icon-ticket">TK</span>
            <div>
              <div className="card-title">Submitted Tickets ({tickets.length})</div>
              <div className="card-sub">Real-time status of your queries reviewed by HR</div>
            </div>
            <button className="btn btn-ghost" style={{ marginLeft: 'auto' }} onClick={load} disabled={loading}>
              {loading ? 'Refreshing...' : 'Refresh'}
            </button>
          </div>

          <div className="card-body" style={{ flex: 1, overflowY: 'auto', padding: '1.5rem' }}>
            {error && tickets.length > 0 && (
              <div className="error-banner" style={{ marginBottom: '1.5rem' }}>
                <span>{error}</span>
              </div>
            )}

            {loading && tickets.length === 0 ? (
              <div className="auth-loading" style={{ height: '200px', background: 'transparent' }}>
                <div className="auth-loading-spinner" />
              </div>
            ) : error && tickets.length === 0 ? (
              <div className="empty-state error-state" style={{ padding: '3.5rem 1.5rem' }}>
                <div className="empty-icon-wrap" style={{ background: 'rgba(239, 68, 68, 0.08)', color: 'var(--error)', borderColor: 'rgba(239, 68, 68, 0.2)' }}>
                  <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <circle cx="12" cy="12" r="10" />
                    <line x1="12" y1="8" x2="12" y2="12" />
                    <line x1="12" y1="16" x2="12.01" y2="16" />
                  </svg>
                </div>
                <div className="empty-title" style={{ color: 'var(--text-primary)' }}>Failed to load tickets</div>
                <div className="empty-sub" style={{ color: 'var(--text-muted)', marginBottom: '1.25rem' }}>
                  {error}
                </div>
                <button className="btn btn-primary" onClick={load}>
                  Retry Connection
                </button>
              </div>
            ) : tickets.length === 0 ? (
              <div className="empty-state" style={{ padding: '3rem 1.5rem' }}>
                <div className="empty-icon-wrap">
                  <TicketIcon size={28} />
                </div>
                <div className="empty-title">No support tickets found</div>
                <div className="empty-sub">
                  If the assistant cannot answer your question, you will be given the option to raise a ticket to HR.
                </div>
              </div>
            ) : (
              <div className="ticket-list">
                {tickets.map((t) => (
                  <div key={t.ticket_id} className="ticket-item" style={{ borderLeft: t.status === 'open' ? '3px solid var(--warning)' : '3px solid var(--success)' }}>
                    <div className="ticket-header">
                      <div className="ticket-header-left">
                        <div className="ticket-icon-wrap">
                          <TicketIcon size={18} />
                        </div>
                        <div>
                          <div className="ticket-id" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                            <span>Ticket #{t.ticket_id}</span>
                            <span style={{ fontSize: '11px', color: 'var(--text-muted)', background: 'var(--bg-hover)', padding: '2px 6px', borderRadius: '4px' }}>
                              Token: <code>#{t.ticket_id}</code>
                            </span>
                          </div>
                          <div className="ticket-date">
                            {new Date(t.created_at).toLocaleString()}
                          </div>
                        </div>
                      </div>
                      <div className="ticket-header-actions">
                        <StatusBadge status={t.status} />
                      </div>
                    </div>

                    <div className="ticket-question" style={{ margin: '1rem 0 0.5rem 0' }}>
                      <span className="field-label" style={{ fontSize: '11px', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Your Question</span>
                      <p style={{ margin: '0.25rem 0 0 0', color: 'var(--text-primary)', fontSize: '14px', lineHeight: '1.5' }}>{t.question}</p>
                    </div>

                    {t.status === 'closed' && (
                      <div className="hr-answer-box" style={{ background: 'var(--bg-hover)', padding: '1rem', borderRadius: '8px', border: '1px solid var(--border)', marginTop: '1rem' }}>
                        <span className="field-label field-label-success" style={{ fontSize: '11px', fontWeight: '600', color: 'var(--success)' }}>HR Response</span>
                        <p style={{ margin: '0.5rem 0 0 0', color: 'var(--text-primary)', fontSize: '14px', lineHeight: '1.5', whiteSpace: 'pre-line' }}>{t.hr_response}</p>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
