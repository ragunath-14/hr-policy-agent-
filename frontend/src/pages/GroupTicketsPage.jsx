import { useState, useEffect } from 'react'
import { listTickets } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import TicketList from '../components/TicketList'
import { TicketIcon } from '../components/Icons'

function Toast({ toasts }) {
  return (
    <div className="toast-container">
      {toasts.map((t) => (
        <div key={t.id} className={`toast ${t.type}`}>{t.message}</div>
      ))}
    </div>
  )
}

export default function GroupTicketsPage() {
  const { token, user } = useAuth()
  const [tickets, setTickets] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [toasts, setToasts] = useState([])

  function showToast(message, type = 'info') {
    const id = Date.now()
    setToasts((prev) => [...prev, { id, message, type }])
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 4000)
  }

  async function load() {
    setLoading(true)
    setError('')
    try {
      const data = await listTickets(token)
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

  // Filter to show only tickets originating from group chats created by the current admin
  const groupTickets = tickets.filter((t) => {
    if (!t.group_id) return false;
    
    // Check if the current user is the group creator
    const isCreator = (
      (t.group_creator_id && (user?.id === t.group_creator_id || user?.user_id === t.group_creator_id)) ||
      (t.group_created_by && user?.username === t.group_created_by)
    );
    return isCreator;
  });

  return (
    <div className="main-content" style={{ overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
      <div className="admin-page">
        <div className="admin-header">
          <div className="admin-title-section">
            <h1>Group Support Tickets</h1>
            <p>View and reply to fallback tickets from group chats you created</p>
          </div>
          <div className="admin-user-bar">
            <div className="admin-user-avatar">
              {(user?.full_name || user?.username || 'A').charAt(0).toUpperCase()}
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
              <div className="card-title">Group Tickets ({groupTickets.length})</div>
              <div className="card-sub">Tickets generated from your group chats requiring HR review</div>
            </div>
            <button className="btn btn-ghost" style={{ marginLeft: 'auto' }} onClick={load} disabled={loading}>
              {loading ? 'Refreshing...' : 'Refresh'}
            </button>
          </div>

          <div className="card-body" style={{ flex: 1, overflowY: 'auto', padding: '1.5rem' }}>
            {error && groupTickets.length > 0 && (
              <div className="error-banner" style={{ marginBottom: '1.5rem' }}>
                <span>{error}</span>
              </div>
            )}

            {loading && groupTickets.length === 0 ? (
              <div className="auth-loading" style={{ height: '200px', background: 'transparent' }}>
                <div className="auth-loading-spinner" />
              </div>
            ) : error && groupTickets.length === 0 ? (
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
            ) : groupTickets.length === 0 ? (
              <div className="empty-state" style={{ padding: '3rem 1.5rem' }}>
                <div className="empty-icon-wrap">
                  <TicketIcon size={28} />
                </div>
                <div className="empty-title">No group support tickets found</div>
                <div className="empty-sub">
                  Only fallback tickets from group chats you created will appear here.
                </div>
              </div>
            ) : (
              <TicketList
                tickets={groupTickets}
                adminToken={token}
                currentUser={user}
                onTicketAnswered={load}
                onToast={showToast}
              />
            )}
          </div>
        </div>
      </div>
      <Toast toasts={toasts} />
    </div>
  )
}
