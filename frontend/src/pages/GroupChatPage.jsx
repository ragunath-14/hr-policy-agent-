import { useState, useEffect, useRef, useCallback } from 'react'
import { useAuth } from '../context/AuthContext'
import {
  listMyGroups, getGroupMessages, sendGroupBotQuery,
  inviteUsersToGroup, listMyInvitations,
  acceptInvitation, declineInvitation, getGroupMembers, listAllUsers,
  removeGroupMember, listGroupDocuments, getTicketStatus, deleteGroupDocument,
  submitTicket, deleteGroup
} from '../lib/api'
import PolicyUpload from '../components/PolicyUpload'
import MessageBubble from '../components/MessageBubble'
import TypingIndicator from '../components/TypingIndicator'
import { v4 as uuidv4 } from 'uuid'
import { SettingsIcon } from '../components/Icons'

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
    <div className="gc-avatar" style={{ background: color, width: size, height: size, fontSize: size * 0.4 }}>
      {letter}
    </div>
  )
}

// ── Invite Members Modal (Admin only) ───────────────────────────

function InviteModal({ groupId, token, onClose }) {
  const [allUsers, setAllUsers] = useState([])
  const [members, setMembers] = useState(new Set())
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState(new Set())
  const [sending, setSending] = useState(false)
  const [done, setDone] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([
      listAllUsers(token),
      getGroupMembers(groupId, token),
    ]).then(([usersData, membersData]) => {
      const memberIds = new Set((membersData.members || []).map(m => m.user_id))
      setMembers(memberIds)
      setAllUsers(usersData.users || [])
    }).catch(() => {})
  }, [groupId, token])

  const filtered = allUsers.filter(u =>
    !members.has(u.id) &&
    (u.full_name.toLowerCase().includes(search.toLowerCase()) ||
     u.username.toLowerCase().includes(search.toLowerCase()))
  )

  function toggle(id) {
    setSelected(prev => {
      const next = new Set(prev)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })
  }

  async function handleInvite() {
    if (!selected.size) return
    setSending(true)
    setError('')
    try {
      await inviteUsersToGroup(groupId, [...selected], token)
      setDone(true)
      setTimeout(onClose, 1500)
    } catch (err) {
      setError(err.message)
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box modal-box--wide" onClick={e => e.stopPropagation()}>
        <div className="modal-header">
          <span className="modal-title">👥 Invite Members</span>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        {done ? (
          <div className="modal-success">
            <div style={{ fontSize: 40 }}>🎉</div>
            <div>Invitations sent!</div>
          </div>
        ) : (
          <>
            <input
              className="modal-input"
              placeholder="Search users…"
              value={search}
              onChange={e => setSearch(e.target.value)}
              autoFocus
            />
            <div className="invite-user-list">
              {filtered.length === 0 ? (
                <div className="invite-empty">No users found</div>
              ) : filtered.map(u => (
                <label key={u.id} className={`invite-user-item ${selected.has(u.id) ? 'selected' : ''}`}>
                  <input
                    type="checkbox"
                    checked={selected.has(u.id)}
                    onChange={() => toggle(u.id)}
                    style={{ display: 'none' }}
                  />
                  <Avatar name={u.full_name || u.username} size={32} />
                  <div className="invite-user-info">
                    <div className="invite-user-name">{u.full_name || u.username}</div>
                    <div className="invite-user-meta">@{u.username} · {u.role}</div>
                  </div>
                  {selected.has(u.id) && <span className="invite-check">✓</span>}
                </label>
              ))}
            </div>

            {error && <div className="modal-error">{error}</div>}
            <div className="modal-actions">
              <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
              <button
                className="btn btn-primary"
                disabled={!selected.size || sending}
                onClick={handleInvite}
              >
                {sending ? 'Sending…' : `Invite ${selected.size || ''} ${selected.size === 1 ? 'person' : 'people'}`}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}

// ── Upload Docs Modal (Creator only) ─────────────────────────────
function UploadDocsModal({ group, token, onClose, onUploadSuccess }) {
  const [docs, setDocs] = useState([])
  const [loading, setLoading] = useState(false)
  const [deletingId, setDeletingId] = useState(null)
  const [error, setError] = useState('')

  const loadDocs = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await listGroupDocuments(group.id, token)
      setDocs(data.documents || [])
    } catch (err) {
      setError(err.message || 'Failed to load documents')
      console.error(err)
    } finally {
      setLoading(false)
    }
  }, [group.id, token])

  useEffect(() => {
    loadDocs()
  }, [loadDocs])

  const handleDelete = async (docId, filename) => {
    if (!window.confirm(`Are you sure you want to delete "${filename}"?\n\nThis will permanently remove it from the group's knowledge base.`)) return
    setDeletingId(docId)
    try {
      await deleteGroupDocument(group.id, docId, token)
      await loadDocs()
      if (onUploadSuccess) onUploadSuccess()
    } catch (err) {
      alert(err.message || 'Failed to delete document')
    } finally {
      setDeletingId(null)
    }
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box modal-box--wide" onClick={e => e.stopPropagation()} style={{ maxHeight: '90vh', display: 'flex', flexDirection: 'column' }}>
        <div className="modal-header">
          <span className="modal-title">📂 Manage Project Documents for "{group.name}"</span>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>
        <div style={{ padding: '20px', overflowY: 'auto', flex: 1 }}>
          <p style={{ fontSize: '13px', color: 'var(--text-muted)', marginBottom: '20px' }}>
            These documents are indexed and accessed <strong>only</strong> by the chatbot in this group chat.
          </p>
          
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '24px' }}>
            {/* Left: Upload new */}
            <div>
              <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px', color: 'var(--text-primary)' }}>Upload New Document</h3>
              <PolicyUpload
                adminToken={token}
                groupId={group.id}
                onUploadSuccess={async () => {
                  await loadDocs()
                  if (onUploadSuccess) onUploadSuccess()
                }}
                onToast={(msg, type) => alert(`${type === 'error' ? '❌' : 'ℹ️'} ${msg}`)}
              />
            </div>
            
            {/* Right: Existing documents */}
            <div style={{ borderLeft: '1px solid var(--border-color)', paddingLeft: '24px' }}>
              <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px', color: 'var(--text-primary)' }}>Existing Documents ({docs.length})</h3>
              {error ? (
                <div style={{ color: 'var(--error)', fontSize: '13px', padding: '20px 0', display: 'flex', flexDirection: 'column', gap: '8px', alignItems: 'flex-start' }}>
                  <span>⚠️ Failed to load documents: {error}</span>
                  <button className="btn btn-xs btn-primary" onClick={loadDocs} style={{ padding: '2px 8px', fontSize: '11px' }}>Retry</button>
                </div>
              ) : loading && docs.length === 0 ? (
                <div style={{ fontSize: '13px', color: 'var(--text-muted)', padding: '20px 0' }}>Loading documents...</div>
              ) : docs.length === 0 ? (
                <div style={{ fontSize: '13px', color: 'var(--text-muted)', padding: '20px 0' }}>No documents uploaded for this group.</div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', maxHeight: '350px', overflowY: 'auto', paddingRight: '4px' }}>
                  {docs.map(doc => (
                    <div key={doc.id} style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '10px', background: 'var(--card-bg)', border: '1px solid var(--border-color)', borderRadius: '6px' }}>
                      <span style={{ fontSize: '18px' }}>📄</span>
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <div style={{ fontSize: '12px', fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={doc.filename}>
                          {doc.filename}
                        </div>
                        <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                          {doc.file_size_kb?.toFixed(1)} KB · {doc.chunks_count} chunks
                        </div>
                      </div>
                      <button
                        title={`Delete ${doc.filename}`}
                        onClick={() => handleDelete(doc.id, doc.filename)}
                        disabled={deletingId === doc.id}
                        style={{
                          background: 'none',
                          border: 'none',
                          cursor: 'pointer',
                          padding: '4px 6px',
                          borderRadius: '4px',
                          color: 'var(--text-muted)',
                          fontSize: '14px',
                          lineHeight: 1,
                          transition: 'color 0.15s, background 0.15s',
                          flexShrink: 0,
                        }}
                        onMouseEnter={e => { if (deletingId !== doc.id) { e.currentTarget.style.color = '#ef4444'; e.currentTarget.style.background = 'rgba(239,68,68,0.1)'; } }}
                        onMouseLeave={e => { if (deletingId !== doc.id) { e.currentTarget.style.color = 'var(--text-muted)'; e.currentTarget.style.background = 'none'; } }}
                      >
                        🗑️
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

// ── Invitations Panel (for employees) ───────────────────────────

function InvitationsPanel({ token, onAccepted }) {
  const [invitations, setInvitations] = useState([])
  const [processing, setProcessing] = useState(null)

  const loadInvitations = useCallback(() => {
    listMyInvitations(token)
      .then(data => setInvitations(data.invitations || []))
      .catch(() => {})
  }, [token])

  useEffect(() => { loadInvitations() }, [loadInvitations])

  if (!invitations.length) return null

  async function handleAccept(inv) {
    setProcessing(inv.id)
    try {
      await acceptInvitation(inv.id, token)
      setInvitations(prev => prev.filter(i => i.id !== inv.id))
      onAccepted()
    } finally { setProcessing(null) }
  }

  async function handleDecline(inv) {
    setProcessing(inv.id)
    try {
      await declineInvitation(inv.id, token)
      setInvitations(prev => prev.filter(i => i.id !== inv.id))
    } finally { setProcessing(null) }
  }

  return (
    <div className="invitations-panel">
      <div className="invitations-title">
        <span>🔔</span>
        <span>Pending Invitations</span>
        <span className="inv-count">{invitations.length}</span>
      </div>
      {invitations.map(inv => (
        <div key={inv.id} className="invitation-card">
          <div className="invitation-info">
            <div className="invitation-group-name">{inv.group_name}</div>
            <div className="invitation-meta">
              <span>📁 {inv.team_name}</span>
              <span>· Invited by <strong>{inv.invited_by}</strong></span>
            </div>
          </div>
          <div className="invitation-actions">
            <button
              className="inv-btn inv-decline"
              onClick={() => handleDecline(inv)}
              disabled={processing === inv.id}
              title="Decline"
            >✕</button>
            <button
              className="inv-btn inv-accept"
              onClick={() => handleAccept(inv)}
              disabled={processing === inv.id}
              title="Accept"
            >✓ Join</button>
          </div>
        </div>
      ))}
    </div>
  )
}

// ── Main GroupChatPage ──────────────────────────────────────────

export default function GroupChatPage() {
  const { token, user, role } = useAuth()
  const [groups, setGroups] = useState([])
  const [loadingGroups, setLoadingGroups] = useState(false)
  const [errorGroups, setErrorGroups] = useState('')
  const [selectedGroup, setSelectedGroup] = useState(null)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [loadingMsgs, setLoadingMsgs] = useState(false)
  const [showInviteModal, setShowInviteModal] = useState(false)
  const [showUploadModal, setShowUploadModal] = useState(false)
  const [showMembers, setShowMembers] = useState(false)
  const [showDocs, setShowDocs] = useState(false)
  const [members, setMembers] = useState([])
  const [groupDocs, setGroupDocs] = useState([])
  const bottomRef = useRef(null)
  const pollRef = useRef(null)
  const textareaRef = useRef(null)
  // Group messages aren't persisted — each viewing session only shows
  // messages sent from the moment a group is opened onward.
  const sessionStartRef = useRef(null)

  const [activeTickets, setActiveTickets] = useState([])
  const [resolvedPopup, setResolvedPopup] = useState(null)

  const isAdmin = role === 'admin' || role === 'super_admin'
  const isGroupCreator = selectedGroup && (
    (selectedGroup.creator_id && (user?.id === selectedGroup.creator_id || user?.user_id === selectedGroup.creator_id)) ||
    (selectedGroup.created_by && user?.username === selectedGroup.created_by)
  )

  // Load group list
  const loadGroups = useCallback(() => {
    if (!token) return
    setLoadingGroups(true)
    setErrorGroups('')
    listMyGroups(token)
      .then(data => setGroups(data.groups || []))
      .catch((err) => {
        setErrorGroups(err.message || 'Failed to load group chats')
      })
      .finally(() => setLoadingGroups(false))
  }, [token])

  // Fetch messages — preserves local-only messages (ticket-ask, ticket-declined, etc.)
  const fetchMessages = useCallback(async (groupId) => {
    if (!token || !groupId) return
    try {
      const data = await getGroupMessages(groupId, token)
      const cutoff = sessionStartRef.current
      const inScope = cutoff
        ? (data.messages || []).filter((m) => new Date(m.created_at) >= cutoff)
        : (data.messages || [])
      const mapped = inScope.map((m) => {
        const isBot = m.username === 'HR Assistant'
        const isTicketSuccess = isBot && m.content.includes('A support ticket has been raised')
        const isHRReply = isBot && m.content.startsWith('🔔 **Answer for Ticket #')
        
        let role = isBot ? 'assistant' : 'user'
        let ticketToken = null
        if (isTicketSuccess) {
          role = 'ticket-success'
          const match = m.content.match(/Token:\s*\*\*#([a-fA-F0-9]{12})\*\*/)
          if (match) {
            ticketToken = match[1]
          }
        } else if (isHRReply) {
          role = 'assistant'
        }

        return {
          id: String(m.id),
          role: role,
          content: m.content,
          timestamp: m.created_at,
          ticketToken: ticketToken,
          username: m.username,
          full_name: m.full_name,
        }
      })

      // Preserve local-only messages (ticket-ask, ticket-declined) that have no server counterpart
      const LOCAL_ONLY_ROLES = new Set(['ticket-ask', 'ticket-declined'])
      setMessages((prev) => {
        const localOnly = prev.filter(
          (m) => LOCAL_ONLY_ROLES.has(m.role) && !mapped.some((s) => s.id === m.id)
        )
        // Also keep ticket-success messages that came from local approval
        const localSuccess = prev.filter(
          (m) => m.role === 'ticket-success' && !mapped.some((s) => s.id === m.id)
        )
        return [...mapped, ...localSuccess, ...localOnly].sort(
          (a, b) => new Date(a.timestamp) - new Date(b.timestamp)
        )
      })
    } catch {}
  }, [token])

  // Poll group tickets
  useEffect(() => {
    if (activeTickets.length === 0 || !selectedGroup) return
    const interval = setInterval(async () => {
      const groupSessionId = `group_${selectedGroup.id}`
      for (const ticketId of activeTickets) {
        try {
          const status = await getTicketStatus(ticketId, groupSessionId)
          if (status.status === 'closed') {
            setActiveTickets((prev) => prev.filter((t) => t !== ticketId))
            setResolvedPopup({
              ticketId,
              question: status.question || 'Support Ticket',
              hrResponse: status.hr_response,
            })
            fetchMessages(selectedGroup.id)
          }
        } catch (err) {
          console.error('Failed to poll ticket', ticketId, err)
        }
      }
    }, 5000)
    return () => clearInterval(interval)
  }, [activeTickets, selectedGroup, fetchMessages])

  useEffect(() => { loadGroups() }, [loadGroups])

  // Select a group
  const handleSelectGroup = useCallback((group) => {
    setSelectedGroup(group)
    setMessages([])
    setShowMembers(false)
    setShowDocs(false)
    setLoadingMsgs(true)
    sessionStartRef.current = new Date()

    if (pollRef.current) clearInterval(pollRef.current)
    fetchMessages(group.id).finally(() => setLoadingMsgs(false))
    pollRef.current = setInterval(() => fetchMessages(group.id), 4000)
  }, [fetchMessages])

  useEffect(() => {
    return () => { if (pollRef.current) clearInterval(pollRef.current) }
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  // Load members when sidebar opens
  useEffect(() => {
    if (showMembers && selectedGroup) {
      getGroupMembers(selectedGroup.id, token)
        .then(data => setMembers(data.members || []))
        .catch(() => {})
    }
  }, [showMembers, selectedGroup, token])

  // Load documents when sidebar opens
  useEffect(() => {
    if (showDocs && selectedGroup) {
      listGroupDocuments(selectedGroup.id, token)
        .then(data => setGroupDocs(data.documents || []))
        .catch(() => {})
    }
  }, [showDocs, selectedGroup, token])

  async function handleSend(e, question) {
    if (e) e.preventDefault()
    const q = (question || input).trim()
    if (!q || !selectedGroup || sending) return
    setInput('')
    
    // Add local user message immediately
    const userMsg = {
      id: uuidv4(),
      role: 'user',
      content: q,
      timestamp: new Date().toISOString(),
      username: user?.username || 'Employee',
      full_name: user?.full_name || user?.username || 'Employee',
    }
    setMessages((prev) => [...prev, userMsg])
    setSending(true)

    try {
      const data = await sendGroupBotQuery(selectedGroup.id, q, token)
      await fetchMessages(selectedGroup.id)
      if (data?.ticket_token) {
        // Ask for user approval — do NOT auto-submit
        const askMsg = {
          id: uuidv4(),
          role: 'ticket-ask',
          ticketToken: data.ticket_token,
          question: q,
          groupId: selectedGroup.id,
          timestamp: new Date().toISOString(),
        }
        setMessages((prev) => [...prev, askMsg])
      }
    } catch {
      await fetchMessages(selectedGroup.id)
    } finally {
      setSending(false)
      textareaRef.current?.focus()
    }
  }

  async function handleGroupTicketApprove(ticketToken, question, groupId) {
    try {
      await submitTicket({
        ticketToken,
        sessionId: `group_${groupId}`,
        question,
        employeeName: user?.full_name || user?.username || 'Employee',
        teamName: user?.team_name || 'General',
      }, token)
      setActiveTickets((prev) => [...prev, ticketToken])
      setMessages((prev) => prev.map((m) =>
        m.ticketToken === ticketToken ? { ...m, role: 'ticket-success' } : m
      ))
    } catch (err) {
      alert(err.message || 'Failed to submit ticket')
    }
  }

  function handleGroupTicketDecline(ticketToken) {
    setMessages((prev) => prev.map((m) =>
      m.ticketToken === ticketToken ? { ...m, role: 'ticket-declined' } : m
    ))
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend(e)
    }
  }

  async function handleRemoveMember(memberId, memberName) {
    if (!window.confirm(`Are you sure you want to remove ${memberName} from this group?`)) return
    try {
      await removeGroupMember(selectedGroup.id, memberId, token)
      // refresh members
      const data = await getGroupMembers(selectedGroup.id, token)
      setMembers(data.members || [])
    } catch (err) {
      alert(err.message || 'Failed to remove member')
    }
  }

  async function handleDeleteGroup() {
    if (!window.confirm(`Are you sure you want to permanently delete the group "${selectedGroup.name}"?\nThis will delete all messages and documents inside the group and cannot be undone.`)) return
    try {
      await deleteGroup(selectedGroup.id, token)
      loadGroups()
      setSelectedGroup(null)
    } catch (err) {
      alert(err.message || 'Failed to delete group')
    }
  }

  async function handleDeleteGroupDoc(docId, filename) {
    if (!window.confirm(`Are you sure you want to delete "${filename}"?\n\nThis will permanently remove it from the group's knowledge base.`)) return
    try {
      await deleteGroupDocument(selectedGroup.id, docId, token)
      // Refresh the documents list in place
      const data = await listGroupDocuments(selectedGroup.id, token)
      setGroupDocs(data.documents || [])
    } catch (err) {
      alert(err.message || 'Failed to delete document')
    }
  }

  const handleUploadSuccess = useCallback(async () => {
    // Always refresh group docs when a document is uploaded or deleted
    if (selectedGroup) {
      try {
        const data = await listGroupDocuments(selectedGroup.id, token)
        setGroupDocs(data.documents || [])
      } catch (err) {
        console.error(err)
      }
    }
  }, [selectedGroup, token])

  const myUsername = user?.username

  return (
    <>
      <div className="gc-layout">
      {showInviteModal && selectedGroup && (
        <InviteModal
          groupId={selectedGroup.id}
          token={token}
          onClose={() => setShowInviteModal(false)}
        />
      )}

      {showUploadModal && selectedGroup && (
        <UploadDocsModal
          group={selectedGroup}
          token={token}
          onClose={() => setShowUploadModal(false)}
          onUploadSuccess={handleUploadSuccess}
        />
      )}

      {/* Left panel */}
      <div className="gc-sidebar">
        <div className="gc-sidebar-header">
          <span className="gc-sidebar-title">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" style={{ marginRight: 6 }}>
              <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/>
              <circle cx="9" cy="7" r="4"/>
              <path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>
            </svg>
            {isAdmin ? 'All Groups' : 'My Groups'}
          </span>
        </div>

        {/* Pending invitations — shown to employees */}
        {!isAdmin && <InvitationsPanel token={token} onAccepted={loadGroups} />}

        {loadingGroups && groups.length === 0 ? (
          <div className="gc-empty-groups" style={{ padding: '20px' }}>
            <div className="auth-loading-spinner" style={{ width: 24, height: 24, margin: '20px auto' }} />
          </div>
        ) : errorGroups && groups.length === 0 ? (
          <div className="gc-empty-groups" style={{ padding: '20px 10px', textAlign: 'center' }}>
            <div style={{ color: 'var(--error)', fontSize: '20px', marginBottom: '8px' }}>⚠️</div>
            <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-primary)' }}>Failed to load groups</div>
            <div style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '4px 0 12px' }}>{errorGroups}</div>
            <button className="btn btn-xs btn-primary" onClick={loadGroups} style={{ padding: '4px 10px', fontSize: '11px' }}>
              Retry
            </button>
          </div>
        ) : groups.length === 0 ? (
          <div className="gc-empty-groups">
            <div style={{ fontSize: 36, marginBottom: 8 }}>💬</div>
            <div style={{ fontWeight: 600 }}>
              {isAdmin ? 'No groups created yet' : 'No groups yet'}
            </div>
            <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 6 }}>
              {isAdmin
                ? 'Create a group from the Admin panel and invite users.'
                : 'Ask your admin to invite you to a group.'}
            </div>
          </div>
        ) : (
          <div className="gc-group-list">
            {groups.map((g) => (
              <button
                key={g.id}
                className={`gc-group-item ${selectedGroup?.id === g.id ? 'active' : ''}`}
                onClick={() => handleSelectGroup(g)}
              >
                <div className="gc-group-icon">{g.name.charAt(0).toUpperCase()}</div>
                <div className="gc-group-info">
                  <div className="gc-group-name">{g.name}</div>
                  <div className="gc-group-team">📁 {g.team_name}</div>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Right panel */}
      <div className="gc-chat-area">
        {!selectedGroup ? (
          <div className="gc-no-selection">
            <div className="gc-no-sel-icon">
              <svg width="52" height="52" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.2">
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
              </svg>
            </div>
            <h2 className="gc-no-sel-title">Select a group to start chatting</h2>
            <p className="gc-no-sel-sub">
              {isAdmin
                ? 'Create groups in the Admin panel and invite team members.'
                : 'Team conversations keep everyone in sync.'}
            </p>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
            {/* Chat header */}
            <div className="gc-chat-header">
              <div className="gc-header-left">
                <div className="gc-header-icon">{selectedGroup.name.charAt(0).toUpperCase()}</div>
                <div>
                  <div className="gc-header-name">{selectedGroup.name}</div>
                  <div className="gc-header-team">Team: {selectedGroup.team_name}</div>
                </div>
              </div>
              <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                {/* Upload Docs button — group creator only */}
                {selectedGroup && (
                  ((selectedGroup.creator_id && (user?.id === selectedGroup.creator_id || user?.user_id === selectedGroup.creator_id)) ||
                   (selectedGroup.created_by && user?.username === selectedGroup.created_by))
                ) && (
                  <button
                    className="gc-header-action-btn"
                    onClick={() => setShowUploadModal(true)}
                    title="Upload project documents"
                    id="upload-group-docs-btn"
                    style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'center', padding: '6px 10px' }}
                  >
                    <SettingsIcon size={18} />
                  </button>
                )}

                {/* Invite button — admin only */}
                {isAdmin && (
                  <button
                    className="gc-header-action-btn"
                    onClick={() => setShowInviteModal(true)}
                    title="Invite members"
                    id="invite-members-btn"
                  >
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/>
                      <circle cx="9" cy="7" r="4"/>
                      <line x1="19" y1="8" x2="19" y2="14"/>
                      <line x1="22" y1="11" x2="16" y2="11"/>
                    </svg>
                    Invite
                  </button>
                )}

                {/* Delete Group button — creator or super admin only */}
                {(isGroupCreator || role === 'super_admin') && (
                  <button
                    className="gc-header-action-btn"
                    onClick={handleDeleteGroup}
                    title="Delete group"
                    id="delete-group-btn"
                    style={{ color: '#ef4444' }}
                  >
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <polyline points="3 6 5 6 21 6"></polyline>
                      <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
                      <line x1="10" y1="11" x2="10" y2="17"></line>
                      <line x1="14" y1="11" x2="14" y2="17"></line>
                    </svg>
                    Delete Group
                  </button>
                )}
                {(isAdmin || isGroupCreator) && (
                  <button
                    className={`gc-header-action-btn ${showMembers ? 'active' : ''}`}
                    onClick={() => { setShowMembers(v => !v); setShowDocs(false); }}
                    title="View members"
                    id="view-members-btn"
                  >
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/>
                      <circle cx="9" cy="7" r="4"/>
                      <path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>
                    </svg>
                    Members
                  </button>
                )}
                <button
                  className={`gc-header-action-btn ${showDocs ? 'active' : ''}`}
                  onClick={() => { setShowDocs(v => !v); setShowMembers(false); }}
                  title="View group documents"
                  id="view-group-docs-btn"
                >
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                    <polyline points="14 2 14 8 20 8" />
                  </svg>
                  Files
                </button>
                <div className="gc-header-badge">
                  <div className="gc-live-dot" />
                  Live
                </div>
              </div>
            </div>

            <div style={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
              {/* Messages */}
              <div className="messages-area" style={{ flex: 1 }}>
                {loadingMsgs ? (
                  <div className="gc-loading">
                    <div className="gc-loading-dots"><span /><span /><span /></div>
                  </div>
                ) : messages.length === 0 ? (
                  <div className="welcome-screen">
                    <div className="welcome-icon">{selectedGroup.name.charAt(0).toUpperCase()}</div>
                    <h2 className="welcome-title">Welcome to {selectedGroup.name} Policy Assistant</h2>
                    <p className="welcome-sub">
                      Ask any question about this group's custom policies.
                      Answers are generated strictly from the documents uploaded to this group.
                    </p>
                    <div className="suggestion-section">
                      <p className="suggestion-label">Suggested questions</p>
                      <div className="suggestion-chips">
                        <button className="chip" onClick={() => handleSend(null, "What documents are uploaded in this group?")}>
                          <span className="chip-label">Documents</span>
                          <span className="chip-text">What documents are uploaded here?</span>
                        </button>
                        <button className="chip" onClick={() => handleSend(null, "Summarize the policy guidelines")}>
                          <span className="chip-label">Summary</span>
                          <span className="chip-text">Summarize the policy guidelines</span>
                        </button>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="messages-list">
                    {messages.map((m) => {
                      if (m.role === 'ticket-ask') {
                        return (
                          <div key={m.id} className="message-row message-row-assistant">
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
                                  onClick={() => handleGroupTicketApprove(m.ticketToken, m.question, m.groupId)}
                                >
                                  Yes, raise ticket
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-ghost btn-sm"
                                  style={{ flex: 1 }}
                                  onClick={() => handleGroupTicketDecline(m.ticketToken)}
                                >
                                  No, thank you
                                </button>
                              </div>
                            </div>
                          </div>
                        )
                      }
                      if (m.role === 'ticket-success') {
                        return (
                          <div key={m.id} className="message-row message-row-assistant">
                            <div className="ticket-form-wrap ticket-form-success">
                              <div className="ticket-form-success-icon">✓</div>
                              <div>
                                <div className="ticket-form-success-title">Ticket #{m.ticketToken || 'Created'} created!</div>
                                <div className="ticket-form-success-sub">
                                  Our HR team will review your query and reply shortly.
                                </div>
                              </div>
                            </div>
                          </div>
                        )
                      }
                      if (m.role === 'ticket-declined') {
                        return (
                          <div key={m.id} className="message-row message-row-assistant">
                            <div className="ticket-form-wrap" style={{ opacity: 0.7, padding: '1rem' }}>
                              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--text-secondary)', fontSize: '13px' }}>
                                <span>✗ Support ticket was not raised.</span>
                              </div>
                            </div>
                          </div>
                        )
                      }
                      return <MessageBubble key={m.id} message={m} />
                    })}
                    {sending && <TypingIndicator />}
                  </div>
                )}
                <div ref={bottomRef} />
              </div>

              {/* Members panel */}
              {showMembers && (
                <div className="gc-members-panel">
                  <div className="gc-members-title">
                    Members ({members.length})
                    <button className="modal-close" style={{ fontSize: 12 }} onClick={() => setShowMembers(false)}>✕</button>
                  </div>
                  {members.map(m => {
                    const isSelf = m.user_id === user?.id || m.username === user?.username;

                    return (
                      <div key={m.user_id} className="gc-member-item" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', width: '100%', gap: '8px' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <Avatar name={m.full_name || m.username} size={28} />
                          <div>
                            <div style={{ fontSize: 13, fontWeight: 600 }}>{m.full_name || m.username}</div>
                            <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>@{m.username} · {m.role}</div>
                          </div>
                        </div>
                        {(isGroupCreator || isAdmin) && !isSelf && (
                          <button
                            className="btn btn-sm btn-danger"
                            style={{ padding: '2px 6px', fontSize: '10px', height: 'auto', alignSelf: 'center', minWidth: 'unset', width: 'auto' }}
                            onClick={() => handleRemoveMember(m.user_id, m.full_name || m.username)}
                          >
                            Remove
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Documents panel */}
              {showDocs && (
                <div className="gc-members-panel">
                  <div className="gc-members-title">
                    Group Documents ({groupDocs.length})
                    <button className="modal-close" style={{ fontSize: 12 }} onClick={() => setShowDocs(false)}>✕</button>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', padding: '12px', overflowY: 'auto', maxHeight: 'calc(100% - 40px)' }}>
                    {groupDocs.length === 0 ? (
                      <div style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '24px 0', fontSize: '13px' }}>
                        No documents uploaded for this group.
                      </div>
                    ) : (
                      groupDocs.map(doc => (
                        <div key={doc.id} style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '8px', background: 'var(--card-bg)', border: '1px solid var(--border-color)', borderRadius: '6px' }}>
                          <span style={{ fontSize: '18px' }}>📄</span>
                          <div style={{ flex: 1, minWidth: 0 }}>
                            <div style={{ fontSize: '13px', fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={doc.filename}>
                              {doc.filename}
                            </div>
                            <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                              {doc.file_size_kb?.toFixed(1)} KB · {doc.chunks_count} chunks
                            </div>
                          </div>
                          {isGroupCreator && (
                            <button
                              title={`Delete ${doc.filename}`}
                              onClick={() => handleDeleteGroupDoc(doc.id, doc.filename)}
                              style={{
                                background: 'none',
                                border: 'none',
                                cursor: 'pointer',
                                padding: '4px 6px',
                                borderRadius: '4px',
                                color: 'var(--text-muted)',
                                fontSize: '14px',
                                lineHeight: 1,
                                transition: 'color 0.15s, background 0.15s',
                                flexShrink: 0,
                              }}
                              onMouseEnter={e => { e.currentTarget.style.color = '#ef4444'; e.currentTarget.style.background = 'rgba(239,68,68,0.1)'; }}
                              onMouseLeave={e => { e.currentTarget.style.color = 'var(--text-muted)'; e.currentTarget.style.background = 'none'; }}
                            >
                              🗑️
                            </button>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Input area */}
            <div className="input-area">
              <form className="input-form" onSubmit={(e) => handleSend(e)}>
                <textarea
                  ref={textareaRef}
                  className="chat-input"
                  placeholder="Ask a question about this group's custom policies..."
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={handleKeyDown}
                  rows={1}
                  disabled={sending}
                />
                <button
                  type="submit"
                  className="send-btn"
                  disabled={!input.trim() || sending}
                  aria-label="Send message"
                >
                  {sending ? (
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="spin">
                      <path d="M21 12a9 9 0 1 1-6.219-8.56"/>
                    </svg>
                  ) : (
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                      <path d="M3.478 2.404a.75.75 0 0 0-.926.941l2.432 7.905H13.5a.75.75 0 0 1 0 1.5H4.984l-2.432 7.905a.75.75 0 0 0 .926.94l18.04-8.01a.75.75 0 0 0 0-1.37L3.478 2.404Z"/>
                    </svg>
                  )}
                </button>
              </form>
              <p className="input-hint">
                Responses are generated from this group's policies. Verify critical details with your HR team.
              </p>
            </div>
          </div>
        )}
      </div>
    </div>


    {/* Ticket resolved popup */}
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
