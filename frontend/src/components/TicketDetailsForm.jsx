import { useState } from 'react'

/**
 * TicketDetailsForm
 * Rendered inline inside the chat when the bot needs to raise a ticket.
 * Collects the employee's name and team before the ticket is submitted.
 *
 * Props:
 *   ticketToken  – the pre-generated ticket ID (hex12)
 *   question     – the original question that triggered the ticket
 *   onSubmit     – async fn({ employeeName, teamName }) called on form submit
 */
export default function TicketDetailsForm({ ticketToken, question, onSubmit }) {
  const [employeeName, setEmployeeName] = useState('')
  const [teamName, setTeamName] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [submitted, setSubmitted] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(e) {
    e.preventDefault()
    if (!employeeName.trim() || !teamName.trim()) return
    setSubmitting(true)
    setError('')
    try {
      await onSubmit({ employeeName: employeeName.trim(), teamName: teamName.trim() })
      setSubmitted(true)
    } catch (err) {
      setError(err.message || 'Failed to submit ticket. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  if (submitted) {
    return (
      <div className="ticket-form-wrap ticket-form-success">
        <div className="ticket-form-success-icon">✓</div>
        <div>
          <div className="ticket-form-success-title">Ticket #{ticketToken} created!</div>
          <div className="ticket-form-success-sub">
            Our HR team will review your question and get back to you shortly.
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="ticket-form-wrap">
      <div className="ticket-form-header">
        <span className="ticket-form-icon">🎫</span>
        <div>
          <div className="ticket-form-title">Raise a Support Ticket</div>
          <div className="ticket-form-sub">
            Please provide your details so our HR team can follow up with you.
          </div>
        </div>
      </div>

      <form className="ticket-form" onSubmit={handleSubmit} noValidate>
        <div className="ticket-form-field">
          <label htmlFor="emp-name" className="ticket-form-label">
            Your Name <span className="ticket-form-required">*</span>
          </label>
          <input
            id="emp-name"
            type="text"
            className="ticket-form-input"
            placeholder="e.g. Priya Sharma"
            value={employeeName}
            onChange={(e) => setEmployeeName(e.target.value)}
            disabled={submitting}
            required
            autoFocus
          />
        </div>

        <div className="ticket-form-field">
          <label htmlFor="team-name" className="ticket-form-label">
            Team / Department <span className="ticket-form-required">*</span>
          </label>
          <input
            id="team-name"
            type="text"
            className="ticket-form-input"
            placeholder="e.g. Engineering, Sales, Finance…"
            value={teamName}
            onChange={(e) => setTeamName(e.target.value)}
            disabled={submitting}
            required
          />
        </div>

        {error && <div className="ticket-form-error">{error}</div>}

        <button
          type="submit"
          className="ticket-form-submit"
          disabled={submitting || !employeeName.trim() || !teamName.trim()}
        >
          {submitting ? (
            <span className="ticket-form-spinner" />
          ) : (
            <>Submit Ticket &rarr;</>
          )}
        </button>
      </form>
    </div>
  )
}
