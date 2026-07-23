import { useState, useRef, useEffect, useCallback } from 'react'
import { v4 as uuidv4 } from 'uuid' 
import MessageBubble from '../components/MessageBubble'
import TypingIndicator from '../components/TypingIndicator'
import TicketDetailsForm from '../components/TicketDetailsForm'
import { SparkIcon } from '../components/Icons'
import { sendMessage, getTicketStatus, submitTicket } from '../lib/api'
import { useAuth } from '../context/AuthContext'

const SUGGESTIONS = [
  { label: 'Annual leave', text: 'How many annual leave days do I get?' },
  { label: 'Remote work', text: 'What is the work from home policy?' },
  { label: 'Maternity leave', text: 'How do I apply for maternity leave?' },
  { label: 'Attendance', text: 'What are the attendance rules?' },
  { label: 'Performance', text: 'How does the performance review work?' },
  { label: 'Notice period', text: 'What is the notice period policy?' },
]

function SendIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M3.478 2.404a.75.75 0 0 0-.926.941l2.432 7.905H13.5a.75.75 0 0 1 0 1.5H4.984l-2.432 7.905a.75.75 0 0 0 .926.94l18.04-8.01a.75.75 0 0 0 0-1.37L3.478 2.404Z"/>
    </svg>
  )
}

export default function ChatPage({ initialQuestion }) {
  const { token, user } = useAuth()
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [department, setDepartment] = useState('All')
  const [resolvedPopup, setResolvedPopup] = useState(null)

  // Fresh, in-memory-only session per page load — nothing is persisted, so
  // closing or refreshing the tab always starts a clean conversation.
  const [resolvedSessionId] = useState(() => uuidv4())

  const [activeTickets, setActiveTickets] = useState([])
  const bottomRef = useRef(null)
  const textareaRef = useRef(null)
  // Bug fix: keep a ref in sync with messages so handleSend always reads
  // the latest state without needing to be in its dependency array.
  const messagesRef = useRef(messages)
  useEffect(() => { messagesRef.current = messages }, [messages])

  // Auto-dismiss errors after 6 seconds
  useEffect(() => {
    if (error) {
      const timer = setTimeout(() => setError(''), 6000)
      return () => clearTimeout(timer)
    }
  }, [error])

  useEffect(() => {
    if (activeTickets.length === 0) return
    const interval = setInterval(async () => {
      for (const ticketId of activeTickets) {
        try {
          const status = await getTicketStatus(ticketId, resolvedSessionId)
          if (status.status === 'closed') {
            setActiveTickets((prev) => prev.filter((t) => t !== ticketId))
            setResolvedPopup({
              ticketId,
              question: status.question || 'Support Ticket',
              hrResponse: status.hr_response,
            })
            const botMsg = {
              id: uuidv4(),
              role: 'assistant',
              content: `**HR has answered your ticket (#${ticketId}):**\n\n${status.hr_response}`,
              timestamp: new Date().toISOString(),
            }
            setMessages((prev) => [...prev, botMsg])
          }
        } catch (err) {
          console.error('Failed to poll ticket', ticketId, err)
        }
      }
    }, 5000)
    return () => clearInterval(interval)
  }, [activeTickets, resolvedSessionId])


  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  useEffect(() => {
    if (initialQuestion) {
      handleSend(initialQuestion)
    }
  }, [initialQuestion])

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
      textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, 160) + 'px'
    }
  }, [input])

  const handleTicketSubmit = useCallback(async ({ ticketToken, question, employeeName, teamName }) => {
    await submitTicket({ ticketToken, sessionId: resolvedSessionId, question, employeeName, teamName }, token)
    setActiveTickets((prev) => [...prev, ticketToken])
  }, [resolvedSessionId, token])

  const handleDirectTicketSubmit = useCallback(async (ticketToken, question) => {
    try {
      await submitTicket({
        ticketToken,
        sessionId: resolvedSessionId,
        question,
        employeeName: user?.full_name || user?.username || 'Employee',
        teamName: user?.team_name || 'General',
      }, token)
      setMessages((prev) => prev.map((m) => m.ticketToken === ticketToken ? { ...m, role: 'ticket-success' } : m))
      setActiveTickets((prev) => [...prev, ticketToken])
    } catch (err) {
      setError(err.message || 'Failed to submit ticket')
    }
  }, [resolvedSessionId, user, token])

  const handleDeclineTicket = useCallback((ticketToken) => {
    setMessages((prev) => prev.map((m) => m.ticketToken === ticketToken ? { ...m, role: 'ticket-declined' } : m))
  }, [])

  const handleShowTicketForm = useCallback((ticketToken) => {
    setMessages((prev) => prev.map((m) => m.ticketToken === ticketToken ? { ...m, role: 'ticket-form' } : m))
  }, [])


  const handleSend = useCallback(async (question) => {
    const q = (question || input).trim()
    if (!q || loading) return
    setInput('')
    setError('')

    const userMsg = {
      id: uuidv4(),
      role: 'user',
      content: q,
      timestamp: new Date().toISOString(),
    }
    setMessages((prev) => [...prev, userMsg])
    setLoading(true)

    try {
      // Use ref to read latest messages — avoids stale-closure bug
      const historyForApi = messagesRef.current.slice(-6).map((m) => ({
        role: m.role,
        content: m.content,
      }))

      const data = await sendMessage({
        question: q,
        sessionId: resolvedSessionId,
        history: historyForApi,
        department,
        token,   // pass auth token so backend persists messages
      })

      const botMsg = {
        id: uuidv4(),
        role: 'assistant',
        content: data.answer,
        sources: data.sources,
        model: data.model_used,
        fallback: data.fallback_used,
        timestamp: new Date().toISOString(),
      }
      setMessages((prev) => [...prev, botMsg])

      if (data.ticket_token) {
        // Ask user for approval before creating the ticket — do NOT auto-submit
        const askMsg = {
          id: uuidv4(),
          role: 'ticket-ask',
          ticketToken: data.ticket_token,
          question: q,
          timestamp: new Date().toISOString(),
        }
        setMessages((prev) => [...prev, askMsg])
      }
    } catch (err) {
      setError(err.message || 'Failed to get answer. Is the backend running?')
    } finally {
      setLoading(false)
    }
  }, [input, loading, messages, resolvedSessionId, department, token])

  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const isFirstMessage = messages.length === 0

  return (
    <>
      <div className="chat-page">
      <header className="chat-header">
        <div className="chat-header-content">
          <div>
            <h1 className="chat-header-title">Policy Assistant</h1>
            <p className="chat-header-sub">Answers grounded in your company HR documents</p>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            <select
              className="form-input"
              style={{ padding: '6px 10px', fontSize: '13px', width: 'auto', minWidth: '140px', backgroundColor: 'var(--bg-card)', border: '1px solid var(--border-color)', borderRadius: '6px', color: 'var(--text-main)' }}
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              title="Select your department for tailored answers"
            >
              <option value="All">All Departments</option>
              <option value="Engineering">Engineering</option>
              <option value="Sales">Sales</option>
              <option value="HR">HR</option>
              <option value="Finance">Finance</option>
            </select>
            <div className="chat-header-badge">
              <SparkIcon size={13} />
              <span>AI-powered</span>
            </div>
          </div>
        </div>
      </header>

      <div className="messages-area">
        {isFirstMessage ? (
          <div className="welcome-screen">
            <div className="welcome-icon">HR</div>
            <h2 className="welcome-title">How can I help you today?</h2>
            <p className="welcome-sub">
              Ask about leave, attendance, payroll, benefits, and other HR policies.
              Responses are based on your uploaded policy documents.
            </p>
            <div className="suggestion-section">
              <p className="suggestion-label">Suggested questions</p>
              <div className="suggestion-chips">
                {SUGGESTIONS.map((s) => (
                  <button key={s.text} className="chip" onClick={() => handleSend(s.text)}>
                    <span className="chip-label">{s.label}</span>
                    <span className="chip-text">{s.text}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="messages-list">
            {messages.map((msg) => {
              if (msg.role === 'ticket-ask') {
                return (
                  <div key={msg.id} className="message-row message-row-assistant">
                    <div className="ticket-form-wrap" style={{ borderLeft: '3px solid var(--accent)' }}>
                      <div className="ticket-form-header">
                        <span className="ticket-form-icon">🎫</span>
                        <div>
                          <div className="ticket-form-title">Raise a Support Ticket?</div>
                          <div className="ticket-form-sub">
                            I could not find an answer in the policies. Would you like to raise a ticket for HR review?
                          </div>
                        </div>
                      </div>
                      <div className="ticket-ask-actions" style={{ display: 'flex', gap: '10px', marginTop: '1rem' }}>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          style={{ flex: 1 }}
                          onClick={() => {
                            if (user?.username) {
                              handleDirectTicketSubmit(msg.ticketToken, msg.question)
                            } else {
                              handleShowTicketForm(msg.ticketToken)
                            }
                          }}
                        >
                          Yes, raise ticket
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          style={{ flex: 1 }}
                          onClick={() => handleDeclineTicket(msg.ticketToken)}
                        >
                          No, thank you
                        </button>
                      </div>
                    </div>
                  </div>
                )
              }
              if (msg.role === 'ticket-success') {
                return (
                  <div key={msg.id} className="message-row message-row-assistant">
                    <div className="ticket-form-wrap ticket-form-success">
                      <div className="ticket-form-success-icon">✓</div>
                      <div>
                        <div className="ticket-form-success-title">Ticket #{msg.ticketToken} created!</div>
                        <div className="ticket-form-success-sub">
                          Auto-submitted using your profile details. Our HR team will review your query and reply shortly.
                        </div>
                      </div>
                    </div>
                  </div>
                )
              }
              if (msg.role === 'ticket-declined') {
                return (
                  <div key={msg.id} className="message-row message-row-assistant">
                    <div className="ticket-form-wrap" style={{ opacity: 0.7, padding: '1rem' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--text-secondary)', fontSize: '13px' }}>
                        <span>✗ Support ticket was not raised.</span>
                      </div>
                    </div>
                  </div>
                )
              }
              if (msg.role === 'ticket-form') {
                return (
                  <div key={msg.id} className="message-row message-row-assistant">
                    <TicketDetailsForm
                      ticketToken={msg.ticketToken}
                      question={msg.question}
                      onSubmit={({ employeeName, teamName }) =>
                        handleTicketSubmit({
                          ticketToken: msg.ticketToken,
                          question: msg.question,
                          employeeName,
                          teamName,
                        })
                      }
                    />
                  </div>
                )
              }
              return <MessageBubble key={msg.id} message={msg} />
            })}
            {loading && <TypingIndicator />}
          </div>
        )}
        {error && (
          <div className="error-banner" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span>{error}</span>
            <button
              onClick={() => setError('')}
              style={{
                background: 'none',
                border: 'none',
                color: 'inherit',
                cursor: 'pointer',
                fontSize: '16px',
                padding: '0 4px',
                lineHeight: 1,
                opacity: 0.7,
                marginLeft: '8px'
              }}
              onMouseEnter={(e) => e.target.style.opacity = 1}
              onMouseLeave={(e) => e.target.style.opacity = 0.7}
              title="Dismiss error"
            >
              ✕
            </button>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="input-area">
        <form
          className="input-form"
          onSubmit={(e) => { e.preventDefault(); handleSend() }}
        >
          <textarea
            ref={textareaRef}
            className="chat-input"
            placeholder="Ask a question about HR policies..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            rows={1}
            disabled={loading}
          />
          <button
            type="submit"
            className="send-btn"
            disabled={!input.trim() || loading}
            aria-label="Send message"
          >
            <SendIcon />
          </button>
        </form>
        <p className="input-hint">
          Responses are generated from policy documents. Verify critical details with your HR team.
        </p>
      </div>
    </div>

    {/* Ticket resolved popup — rendered as sibling to chat-page, not inside input area */}
    {resolvedPopup && (
      <div className="modal-overlay" style={{ position: 'fixed', top: 0, left: 0, right: 0, bottom: 0, background: 'rgba(0,0,0,0.6)', backdropFilter: 'blur(4px)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000, padding: '1rem' }}>
        <div className="modal-card" style={{ background: 'var(--bg-card)', border: '1px solid var(--border)', borderRadius: '12px', maxWidth: '500px', width: '100%', padding: '1.5rem', boxShadow: 'var(--shadow-lg)', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--success)' }}>
            <span style={{ fontSize: '24px' }}>🎉</span>
            <h3 style={{ margin: 0, fontSize: '18px', fontWeight: '600', color: 'var(--text-primary)' }}>Support Ticket Resolved!</h3>
          </div>
          <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '14px' }}>
            Your ticket <code style={{ color: 'var(--text-accent)' }}>#{resolvedPopup.ticketId}</code> has been answered by HR:
          </p>
          <div style={{ background: 'var(--bg-hover)', padding: '0.75rem 1rem', borderRadius: '6px', fontSize: '13px', color: 'var(--text-muted)', borderLeft: '3px solid var(--border-accent)' }}>
            <strong>Q:</strong> {resolvedPopup.question}
          </div>
          <div style={{ background: 'var(--accent-dim)', padding: '1rem', borderRadius: '8px', border: '1px solid var(--border-accent)' }}>
            <strong style={{ color: 'var(--success)' }}>HR Response:</strong>
            <p style={{ margin: '0.5rem 0 0 0', color: 'var(--text-primary)', fontSize: '14px', lineHeight: '1.5', whiteSpace: 'pre-line' }}>
              {resolvedPopup.hrResponse}
            </p>
          </div>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => setResolvedPopup(null)}
            style={{ alignSelf: 'flex-end', minWidth: '100px' }}
          >
            Close
          </button>
        </div>
      </div>
    )}
  </>
  )
}
