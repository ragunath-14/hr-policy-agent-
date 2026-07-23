import { useState } from 'react'
import { answerTicket, deleteTicket } from '../lib/api'
import { TicketIcon, TrashIcon } from './Icons'

export default function TicketList({ tickets, adminToken, currentUser, onTicketAnswered, onToast }) {
  const [answering, setAnswering] = useState(null)
  const [response, setResponse] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (!tickets || tickets.length === 0) {
    return (
      <div className="empty-state">
        <div className="empty-icon-wrap">
          <TicketIcon size={28} />
        </div>
        <div className="empty-title">No tickets yet</div>
        <div className="empty-sub">
          When the assistant cannot answer a question, a ticket will appear here for HR review.
        </div>
      </div>
    )
  }

  async function handleSubmit(e, ticketId) {
    e.preventDefault()
    setSubmitting(true)
    try {
      await answerTicket(ticketId, response, adminToken, 'text')
      onToast(`Ticket #${ticketId} answered successfully`, 'success')
      setAnswering(null)
      setResponse('')
      onTicketAnswered()
    } catch (err) {
      onToast(err.message, 'error')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleQuickAnswer(ticketId, ansText, type) {
    setSubmitting(true)
    try {
      await answerTicket(ticketId, ansText, adminToken, type)
      onToast(`Ticket #${ticketId} answered successfully`, 'success')
      setAnswering(null)
      setResponse('')
      onTicketAnswered()
    } catch (err) {
      onToast(err.message, 'error')
    } finally {
      setSubmitting(false)
    }
  }


  async function handleDelete(ticketId) {
    if (!window.confirm(`Delete ticket #${ticketId}?`)) return
    try {
      await deleteTicket(ticketId, adminToken)
      onToast(`Ticket #${ticketId} deleted`, 'success')
      onTicketAnswered()
    } catch (err) {
      onToast(err.message, 'error')
    }
  }

  const openTickets = tickets.filter(t => t.status === 'open')
  const closedTickets = tickets.filter(t => t.status !== 'open')
  const sorted = [...openTickets, ...closedTickets]

  return (
    <div className="ticket-list">
      {sorted.map(t => {
        const canReply = !t.group_id || 
                         (currentUser && (
                           (t.group_creator_id && (currentUser.id === t.group_creator_id || currentUser.user_id === t.group_creator_id)) ||
                           (t.group_created_by && currentUser.username === t.group_created_by)
                         ));
        return (
          <div key={t.ticket_id} className="ticket-item">
          <div className="ticket-header">
            <div className="ticket-header-left">
              <div className="ticket-icon-wrap">
                <TicketIcon size={18} />
              </div>
              <div>
                <div className="ticket-id" style={{ fontWeight: 700, fontSize: '15px' }}>
                  {t.employee_name || `Ticket #${t.ticket_id}`}
                </div>
                <div className="ticket-date" style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                  {t.employee_name ? `Ticket #${t.ticket_id} · ` : ''}
                  {new Date(t.created_at).toLocaleString()}
                </div>
              </div>
            </div>
            <div className="ticket-header-actions">
              {t.status === 'open' ? (
                <span className="ticket-badge-open">Open</span>
              ) : (
                <div className="ticket-status-group">
                  <span className="ticket-badge-closed">Resolved</span>
                  {t.employee_viewed ? (
                    <span className="ticket-badge-info">Viewed</span>
                  ) : (
                    <span className="ticket-badge-pending">Sent</span>
                  )}
                </div>
              )}
              {t.status === 'open' && answering !== t.ticket_id && (
                canReply ? (
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => setAnswering(t.ticket_id)}
                  >
                    Reply
                  </button>
                ) : (
                  <span
                    style={{
                      padding: '4px 8px',
                      borderRadius: '4px',
                      fontSize: '11px',
                      fontWeight: 'bold',
                      backgroundColor: 'rgba(239, 68, 68, 0.15)',
                      color: '#f87171',
                      border: '1px solid rgba(239, 68, 68, 0.3)',
                      display: 'inline-flex',
                      alignItems: 'center',
                      cursor: 'not-allowed'
                    }}
                    title={`Only the admin who created this group chat (@${t.group_created_by}) can reply to this ticket`}
                  >
                    🔒 Locked
                  </span>
                )
              )}
              <button
                type="button"
                className="icon-btn icon-btn-danger"
                onClick={() => handleDelete(t.ticket_id)}
                title="Delete ticket"
              >
                <TrashIcon size={16} />
              </button>
            </div>
          </div>

          <div className="ticket-question">
            <span className="field-label">Employee question</span>
            {t.question}
          </div>

          {(t.team_name || t.group_name) && (
            <div className="ticket-employee-info">
              {t.team_name && (
                <span className="ticket-emp-badge">🏢 {t.team_name}</span>
              )}
              {t.group_name && (
                <span className="ticket-emp-badge" style={{ backgroundColor: 'rgba(99, 102, 241, 0.15)', color: '#818cf8', border: '1px solid rgba(99, 102, 241, 0.3)' }}>
                  👥 Group: {t.group_name}
                </span>
              )}
            </div>
          )}

          {t.status === 'closed' && (
            <div className="hr-answer-box">
              <span className="field-label field-label-success">HR response</span>
              {t.hr_response}
            </div>
          )}

          {answering === t.ticket_id && (
            <div className="ticket-reply-container" style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', marginTop: '1rem', padding: '1rem', background: 'var(--bg-hover)', borderRadius: '8px', border: '1px solid var(--border)' }}>
              <div className="quick-replies-row" style={{ display: 'flex', gap: '10px' }}>
                <button
                  type="button"
                  className="btn btn-success btn-sm"
                  disabled={submitting}
                  onClick={() => handleQuickAnswer(t.ticket_id, 'Yes', 'yes')}
                  style={{ flex: 1 }}
                >
                  ✓ Quick Answer: YES
                </button>
                <button
                  type="button"
                  className="btn btn-danger btn-sm"
                  disabled={submitting}
                  onClick={() => handleQuickAnswer(t.ticket_id, 'No', 'no')}
                  style={{ flex: 1 }}
                >
                  ✗ Quick Answer: NO
                </button>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', margin: '4px 0', color: 'var(--text-muted)', fontSize: '12px' }}>
                <span style={{ flex: 1, height: '1px', background: 'var(--border)' }}></span>
                <span style={{ padding: '0 8px' }}>or write custom response</span>
                <span style={{ flex: 1, height: '1px', background: 'var(--border)' }}></span>
              </div>
              <form className="ticket-reply-form" onSubmit={(e) => handleSubmit(e, t.ticket_id)} style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                <textarea
                  className="form-textarea"
                  placeholder="Write a custom response to the employee..."
                  value={response}
                  onChange={e => setResponse(e.target.value)}
                  required
                  autoFocus
                  style={{ minHeight: '80px' }}
                />
                <div className="ticket-reply-actions" style={{ display: 'flex', justifyContent: 'flex-end', gap: '8px' }}>
                  <button type="button" className="btn btn-ghost btn-sm" onClick={() => setAnswering(null)} disabled={submitting}>
                    Cancel
                  </button>
                  <button type="submit" className="btn btn-primary btn-sm" disabled={submitting || !response.trim()}>
                    {submitting ? 'Sending...' : 'Send custom reply'}
                  </button>
                </div>
              </form>
            </div>
          )}
        </div>
        );
      })}
    </div>
  )
}
