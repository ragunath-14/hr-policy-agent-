import { useState, useEffect, useRef, useCallback } from 'react'
import { useAuth } from '../context/AuthContext'
import {
  listDMThreads, openDMThread, getDMMessages, sendDMMessage, listAllUsers,
} from '../lib/api'

// ── Utility components ──────────────────────────────────────────

function TimeAgo({ iso }) {
  if (!iso) return null
  const d = new Date(iso)
  const diff = Math.floor((Date.now() - d) / 1000)
  if (diff < 60) return <span className="msg-time">just now</span>
  if (diff < 3600) return <span className="msg-time">{Math.floor(diff / 60)}m ago</span>
  if (diff < 86400) return <span className="msg-time">{Math.floor(diff / 3600)}h ago</span>
  return <span className="msg-time">{d.toLocaleDateString()}</span>
}

function Avatar({ name, size = 36 }) {
  const letter = (name || 'U').charAt(0).toUpperCase()
  const colors = ['#6366f1','#8b5cf6','#ec4899','#14b8a6','#f59e0b','#3b82f6','#10b981']
  const color = colors[letter.charCodeAt(0) % colors.length]
  return (
    <div
      style={{
        width: size, height: size, borderRadius: '50%', background: color,
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        fontWeight: 700, color: '#fff', fontSize: size * 0.38, flexShrink: 0,
      }}
    >
      {letter}
    </div>
  )
}

// ── New DM Modal ────────────────────────────────────────────────

function NewDMModal({ token, currentUserId, onOpen, onClose }) {
  const [users, setUsers] = useState([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [opening, setOpening] = useState(null)

  useEffect(() => {
    listAllUsers(token)
      .then(data => setUsers(data.users || []))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [token])

  const filtered = users.filter(u =>
    u.full_name.toLowerCase().includes(search.toLowerCase()) ||
    u.username.toLowerCase().includes(search.toLowerCase())
  )

  async function handleSelect(user) {
    setOpening(user.id)
    try {
      const data = await openDMThread(user.id, token)
      onOpen(data.conversation_id, {
        other_user_id: user.id,
        other_username: user.username,
        other_full_name: user.full_name,
        other_role: user.role,
      })
      onClose()
    } catch {
      setOpening(null)
    }
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box" onClick={e => e.stopPropagation()}>
        <div className="modal-header">
          <span className="modal-title">💬 New Message</span>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        <input
          className="modal-input"
          placeholder="Search people…"
          value={search}
          onChange={e => setSearch(e.target.value)}
          autoFocus
        />

        <div className="invite-user-list" style={{ maxHeight: 320 }}>
          {loading ? (
            <div className="invite-empty">Loading…</div>
          ) : filtered.length === 0 ? (
            <div className="invite-empty">No users found</div>
          ) : filtered.map(u => (
            <button
              key={u.id}
              className="invite-user-item"
              style={{ width: '100%', textAlign: 'left', cursor: 'pointer', border: 'none', background: 'none' }}
              onClick={() => handleSelect(u)}
              disabled={opening === u.id}
            >
              <Avatar name={u.full_name || u.username} size={34} />
              <div className="invite-user-info">
                <div className="invite-user-name">{u.full_name || u.username}</div>
                <div className="invite-user-meta">@{u.username} · {u.role}</div>
              </div>
              {opening === u.id && <div className="gc-loading-dots" style={{ padding: 0 }}><span/><span/><span/></div>}
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}

// ── Main DirectMessagePage ──────────────────────────────────────

export default function DirectMessagePage() {
  const { token, user } = useAuth()
  const [threads, setThreads] = useState([])
  const [activeConv, setActiveConv] = useState(null) // { id, other_user_id, other_username, other_full_name, other_role }
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [loadingMsgs, setLoadingMsgs] = useState(false)
  const [showNewDM, setShowNewDM] = useState(false)
  const [loadingThreads, setLoadingThreads] = useState(false)
  const [errorThreads, setErrorThreads] = useState('')
  const bottomRef = useRef(null)
  const pollRef = useRef(null)
  const textareaRef = useRef(null)

  const myId = user?.id

  // Load thread list
  const loadThreads = useCallback(() => {
    if (!token) return
    setLoadingThreads(true)
    setErrorThreads('')
    listDMThreads(token)
      .then(data => setThreads(data.threads || []))
      .catch((err) => {
        setErrorThreads(err.message || 'Failed to load conversations')
      })
      .finally(() => setLoadingThreads(false))
  }, [token])

  useEffect(() => { loadThreads() }, [loadThreads])

  // Fetch messages
  const fetchMessages = useCallback(async (convId) => {
    if (!token || !convId) return
    try {
      const data = await getDMMessages(convId, token)
      setMessages(data.messages || [])
    } catch {}
  }, [token])

  // Select a conversation
  const handleSelectConv = useCallback((conv) => {
    setActiveConv(conv)
    setMessages([])
    setLoadingMsgs(true)

    if (pollRef.current) clearInterval(pollRef.current)
    fetchMessages(conv.id).finally(() => setLoadingMsgs(false))
    pollRef.current = setInterval(() => fetchMessages(conv.id), 4000)
  }, [fetchMessages])

  // Handle opening a new DM
  function handleOpenDM(convId, otherUser) {
    const conv = {
      id: convId,
      other_user_id: otherUser.other_user_id,
      other_username: otherUser.other_username,
      other_full_name: otherUser.other_full_name,
      other_role: otherUser.other_role,
    }
    loadThreads()
    handleSelectConv(conv)
  }

  // Cleanup polling on unmount
  useEffect(() => {
    return () => { if (pollRef.current) clearInterval(pollRef.current) }
  }, [])

  // Auto-scroll
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function handleSend(e) {
    e.preventDefault()
    if (!input.trim() || !activeConv || sending) return
    setSending(true)
    const content = input.trim()
    setInput('')
    try {
      await sendDMMessage(activeConv.id, content, token)
      await fetchMessages(activeConv.id)
      loadThreads()
    } catch {
      setInput(content)
    } finally {
      setSending(false)
      textareaRef.current?.focus()
    }
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend(e)
    }
  }

  const displayName = (t) => t.other_full_name || t.other_username

  return (
    <div className="gc-layout">
      {showNewDM && (
        <NewDMModal
          token={token}
          currentUserId={myId}
          onOpen={handleOpenDM}
          onClose={() => setShowNewDM(false)}
        />
      )}

      {/* Left panel — thread list */}
      <div className="gc-sidebar">
        <div className="gc-sidebar-header">
          <span className="gc-sidebar-title">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" style={{ marginRight: 6 }}>
              <path d="M8 9h8M8 13h6M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
            </svg>
            Messages
          </span>
          <button
            className="gc-create-btn"
            onClick={() => setShowNewDM(true)}
            title="New message"
            id="new-dm-btn"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
              <path d="M12 5v14M5 12h14"/>
            </svg>
            New
          </button>
        </div>

        {loadingThreads && threads.length === 0 ? (
          <div className="gc-empty-groups" style={{ padding: '20px' }}>
            <div className="auth-loading-spinner" style={{ width: 24, height: 24, margin: '20px auto' }} />
          </div>
        ) : errorThreads && threads.length === 0 ? (
          <div className="gc-empty-groups" style={{ padding: '20px 10px', textAlign: 'center' }}>
            <div style={{ color: 'var(--error)', fontSize: '20px', marginBottom: '8px' }}>⚠️</div>
            <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-primary)' }}>Failed to load messages</div>
            <div style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '4px 0 12px' }}>{errorThreads}</div>
            <button className="btn btn-xs btn-primary" onClick={loadThreads} style={{ padding: '4px 10px', fontSize: '11px' }}>
              Retry
            </button>
          </div>
        ) : threads.length === 0 ? (
          <div className="gc-empty-groups">
            <div style={{ fontSize: 36, marginBottom: 8 }}>✉️</div>
            <div style={{ fontWeight: 600 }}>No messages yet</div>
            <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 6 }}>
              Start a private conversation with any colleague.
            </div>
            <button
              className="btn btn-primary"
              style={{ marginTop: 12, fontSize: 13 }}
              onClick={() => setShowNewDM(true)}
            >
              + New Message
            </button>
          </div>
        ) : (
          <div className="gc-group-list">
            {threads.map((t) => (
              <button
                key={t.id}
                className={`gc-group-item ${activeConv?.id === t.id ? 'active' : ''}`}
                onClick={() => handleSelectConv(t)}
              >
                <Avatar name={displayName(t)} size={36} />
                <div className="gc-group-info" style={{ flex: 1, minWidth: 0 }}>
                  <div className="gc-group-name">{displayName(t)}</div>
                  <div className="gc-group-team" style={{
                    whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', maxWidth: 140,
                  }}>
                    {t.last_message || '@' + t.other_username}
                  </div>
                </div>
                <div style={{ fontSize: 10, color: 'var(--text-muted)', flexShrink: 0, marginLeft: 4 }}>
                  <TimeAgo iso={t.last_message_at} />
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Right panel — chat area */}
      <div className="gc-chat-area">
        {!activeConv ? (
          <div className="gc-no-selection">
            <div className="gc-no-sel-icon">
              <svg width="52" height="52" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.2">
                <path d="M8 9h8M8 13h6M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
              </svg>
            </div>
            <h2 className="gc-no-sel-title">Select a conversation</h2>
            <p className="gc-no-sel-sub">Your messages are private — only you and the recipient can see them.</p>
            <button className="btn btn-primary" style={{ marginTop: 16 }} onClick={() => setShowNewDM(true)}>
              + New Message
            </button>
          </div>
        ) : (
          <>
            {/* Header */}
            <div className="gc-chat-header">
              <div className="gc-header-left">
                <Avatar name={activeConv.other_full_name || activeConv.other_username} size={36} />
                <div style={{ marginLeft: 10 }}>
                  <div className="gc-header-name">
                    {activeConv.other_full_name || activeConv.other_username}
                  </div>
                  <div className="gc-header-team">
                    @{activeConv.other_username} · {activeConv.other_role}
                  </div>
                </div>
              </div>
              <div className="gc-header-badge" style={{ background: 'rgba(99,102,241,0.12)', color: '#6366f1' }}>
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
                  <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
                </svg>
                Private
              </div>
            </div>

            {/* Messages */}
            <div className="gc-messages">
              {loadingMsgs ? (
                <div className="gc-loading">
                  <div className="gc-loading-dots"><span /><span /><span /></div>
                </div>
              ) : messages.length === 0 ? (
                <div className="gc-messages-empty">
                  <div style={{ fontSize: 40, marginBottom: 8 }}>
                    👋
                  </div>
                  <div>Say hi to {activeConv.other_full_name || activeConv.other_username}!</div>
                  <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 6 }}>
                    This is a private conversation — only the two of you can see it.
                  </div>
                </div>
              ) : (
                messages.map((m) => {
                  const isMe = m.sender_id === myId
                  return (
                    <div key={m.id} className={`gc-msg-row ${isMe ? 'me' : 'other'}`}>
                      {!isMe && <Avatar name={m.sender_full_name || m.sender_username} size={32} />}
                      <div className="gc-msg-content">
                        {!isMe && (
                          <div className="gc-msg-author">
                            {m.sender_full_name || m.sender_username}
                          </div>
                        )}
                        <div className={`gc-msg-bubble ${isMe ? 'bubble-me' : 'bubble-other'}`}>
                          {m.content}
                        </div>
                        <TimeAgo iso={m.created_at} />
                      </div>
                      {isMe && <Avatar name={m.sender_full_name || m.sender_username} size={32} />}
                    </div>
                  )
                })
              )}
              <div ref={bottomRef} />
            </div>

            {/* Input */}
            <form className="gc-input-area" onSubmit={handleSend}>
              <textarea
                ref={textareaRef}
                className="gc-input"
                placeholder={`Message ${activeConv.other_full_name || activeConv.other_username}…`}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                rows={1}
                disabled={sending}
              />
              <button
                type="submit"
                className="gc-send-btn"
                disabled={!input.trim() || sending}
                title="Send message"
              >
                {sending ? (
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="spin">
                    <path d="M21 12a9 9 0 1 1-6.219-8.56"/>
                  </svg>
                ) : (
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M3.478 2.404a.75.75 0 0 0-.926.941l2.432 7.905H13.5a.75.75 0 0 1 0 1.5H4.984l-2.432 7.905a.75.75 0 0 0 .926.94l18.04-8.01a.75.75 0 0 0 0-1.37L3.478 2.404Z"/>
                  </svg>
                )}
              </button>
            </form>
          </>
        )}
      </div>
    </div>
  )
}
