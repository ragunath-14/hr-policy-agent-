import { useState, useEffect } from 'react'
import PolicyUpload from '../components/PolicyUpload'
import DocumentList from '../components/DocumentList'
import TicketList from '../components/TicketList'
import { useAuth } from '../context/AuthContext'
import {
  listDocuments, listTickets,
  listUsers, createUser, activateUser, rejectUser, deleteUser, updateUser,
  listAdminGroups, createGroup, deleteGroup, getAdminGroupMessages,
  inviteUsersToGroup, listAllUsers, getGroupMembers,
} from '../lib/api'

function Toast({ toasts }) {
  return (
    <div className="toast-container">
      {toasts.map((t) => (
        <div key={t.id} className={`toast ${t.type}`}>{t.message}</div>
      ))}
    </div>
  )
}

// ── Role badge ───────────────────────────────────────────────────
function RoleBadge({ role }) {
  const map = {
    super_admin: 'badge-super',
    admin: 'badge-admin',
    employee: 'badge-employee',
  }
  const labels = { super_admin: 'Super Admin', admin: 'Admin', employee: 'Employee' }
  return <span className={`role-badge ${map[role] || 'badge-employee'}`}>{labels[role] || role}</span>
}

// ── User management panel (super_admin only) ─────────────────────
function UsersPanel({ token, onToast }) {
  const [users, setUsers] = useState([])
  const [newUser, setNewUser] = useState({ username: '', password: '', full_name: '', team_name: '', role: 'employee' })
  const [creating, setCreating] = useState(false)
  const [showCreate, setShowCreate] = useState(false)
  const [editingUser, setEditingUser] = useState(null)   // { id, full_name, team_name, role }
  const [saving, setSaving] = useState(false)

  async function load() {
    try {
      const data = await listUsers(token)
      setUsers(data.users || [])
    } catch (err) {
      onToast(`Failed to load users: ${err.message}`, 'error')
    }
  }

  useEffect(() => { load() }, [token])

  async function handleCreate(e) {
    e.preventDefault()
    setCreating(true)
    try {
      const fd = new FormData()
      Object.entries(newUser).forEach(([k, v]) => fd.append(k, v))
      await createUser(fd, token)
      onToast('User created successfully', 'success')
      setNewUser({ username: '', password: '', full_name: '', team_name: '', role: 'employee' })
      setShowCreate(false)
      load()
    } catch (err) {
      onToast(err.message, 'error')
    } finally {
      setCreating(false)
    }
  }

  async function handleActivate(id) {
    try {
      await activateUser(id, token)
      onToast('User activated', 'success')
      load()
    } catch (err) { onToast(err.message, 'error') }
  }

  async function handleReject(id) {
    if (!confirm('Reject and remove this pending user?')) return
    try {
      await rejectUser(id, token)
      onToast('User rejected', 'success')
      load()
    } catch (err) { onToast(err.message, 'error') }
  }

  async function handleDelete(id, username) {
    if (!confirm(`Permanently delete user "${username}"?`)) return
    try {
      await deleteUser(id, token)
      onToast('User deleted', 'success')
      load()
    } catch (err) { onToast(err.message, 'error') }
  }

  async function handleSaveEdit(e) {
    e.preventDefault()
    setSaving(true)
    try {
      await updateUser(editingUser.id, {
        role: editingUser.role,
        full_name: editingUser.full_name,
        team_name: editingUser.team_name,
        password: editingUser.password,
      }, token)
      onToast('User updated successfully', 'success')
      setEditingUser(null)
      load()
    } catch (err) {
      onToast(err.message, 'error')
    } finally {
      setSaving(false)
    }
  }

  const pending = users.filter((u) => u.is_active === 0)
  const active = users.filter((u) => u.is_active === 1)

  return (
    <div className="users-panel">
      {/* Edit User Modal */}
      {editingUser && (
        <div className="edit-user-overlay" onClick={() => setEditingUser(null)}>
          <div className="edit-user-modal" onClick={(e) => e.stopPropagation()}>
            <div className="edit-user-modal-header">
              <span>Edit User — <strong>{editingUser.username}</strong></span>
              <button className="btn btn-ghost" onClick={() => setEditingUser(null)} style={{ padding: '4px 8px' }}>✕</button>
            </div>
            <form onSubmit={handleSaveEdit} className="edit-user-form">
              <div className="form-group">
                <label className="form-label">Full Name</label>
                <input
                  className="form-input"
                  value={editingUser.full_name}
                  onChange={(e) => setEditingUser((u) => ({ ...u, full_name: e.target.value }))}
                  placeholder="Full name"
                />
              </div>
              <div className="form-group">
                <label className="form-label">Team</label>
                <input
                  className="form-input"
                  value={editingUser.team_name}
                  onChange={(e) => setEditingUser((u) => ({ ...u, team_name: e.target.value }))}
                  placeholder="Team / Department"
                />
              </div>
              <div className="form-group">
                <label className="form-label">Role</label>
                <select
                  className="form-input"
                  value={editingUser.role}
                  onChange={(e) => setEditingUser((u) => ({ ...u, role: e.target.value }))}
                >
                  <option value="employee">Employee</option>
                  <option value="admin">Admin</option>
                  <option value="super_admin">Super Admin</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">New Password (leave blank to keep current)</label>
                <input
                  type="password"
                  className="form-input"
                  value={editingUser.password || ''}
                  onChange={(e) => setEditingUser((u) => ({ ...u, password: e.target.value }))}
                  placeholder="New password (min 6 chars)"
                  minLength={6}
                />
              </div>
              <div style={{ display: 'flex', gap: '8px', marginTop: '4px' }}>
                <button type="submit" className="btn btn-primary" style={{ flex: 1 }} disabled={saving}>
                  {saving ? 'Saving…' : 'Save Changes'}
                </button>
                <button type="button" className="btn btn-ghost" onClick={() => setEditingUser(null)}>Cancel</button>
              </div>
            </form>
          </div>
        </div>
      )}
      {/* Pending Approvals */}
      {pending.length > 0 && (
        <div className="users-section">
          <div className="users-section-header">
            <span className="users-section-title">
              <span className="pending-dot" /> Pending Approval ({pending.length})
            </span>
          </div>
          <div className="users-table-wrap">
            <table className="users-table">
              <thead>
                <tr>
                  <th>Name</th><th>Username</th><th>Team</th><th>Requested Role</th><th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {pending.map((u) => (
                  <tr key={u.id}>
                    <td>{u.full_name || '—'}</td>
                    <td><code>{u.username}</code></td>
                    <td>{u.team_name || '—'}</td>
                    <td><RoleBadge role={u.role} /></td>
                    <td>
                      <div className="user-actions">
                        <button className="btn btn-sm btn-success" onClick={() => handleActivate(u.id)}>✓ Activate</button>
                        <button className="btn btn-sm btn-danger" onClick={() => handleReject(u.id)}>✗ Reject</button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Active Users */}
      <div className="users-section">
        <div className="users-section-header">
          <span className="users-section-title">Active Users ({active.length})</span>
          <button className="btn btn-sm btn-primary" onClick={() => setShowCreate(!showCreate)}>
            {showCreate ? 'Cancel' : '+ Add User'}
          </button>
        </div>

        {showCreate && (
          <form className="create-user-form" onSubmit={handleCreate}>
            <div className="form-row-3">
              <div className="form-group">
                <label className="form-label">Full Name</label>
                <input className="form-input" placeholder="John Smith" value={newUser.full_name} onChange={(e) => setNewUser((p) => ({ ...p, full_name: e.target.value }))} required />
              </div>
              <div className="form-group">
                <label className="form-label">Username</label>
                <input className="form-input" placeholder="johnsmith" value={newUser.username} onChange={(e) => setNewUser((p) => ({ ...p, username: e.target.value }))} required />
              </div>
              <div className="form-group">
                <label className="form-label">Password</label>
                <input type="password" className="form-input" placeholder="Min 6 chars" value={newUser.password} onChange={(e) => setNewUser((p) => ({ ...p, password: e.target.value }))} required minLength={6} />
              </div>
              <div className="form-group">
                <label className="form-label">Team</label>
                <input className="form-input" placeholder="Engineering" value={newUser.team_name} onChange={(e) => setNewUser((p) => ({ ...p, team_name: e.target.value }))} />
              </div>
              <div className="form-group">
                <label className="form-label">Role</label>
                <select className="form-input" value={newUser.role} onChange={(e) => setNewUser((p) => ({ ...p, role: e.target.value }))}>
                  <option value="employee">Employee</option>
                  <option value="admin">Admin</option>
                  <option value="super_admin">Super Admin</option>
                </select>
              </div>
              <div className="form-group" style={{ display: 'flex', alignItems: 'flex-end' }}>
                <button type="submit" className="btn btn-primary btn-full" disabled={creating}>
                  {creating ? 'Creating…' : 'Create'}
                </button>
              </div>
            </div>
          </form>
        )}

        <div className="users-table-wrap">
          <table className="users-table">
            <thead>
              <tr><th>Name</th><th>Username</th><th>Team</th><th>Role</th><th>Joined</th><th>Actions</th></tr>
            </thead>
            <tbody>
              {active.map((u) => (
                <tr key={u.id}>
                  <td>{u.full_name || '—'}</td>
                  <td><code>{u.username}</code></td>
                  <td>{u.team_name || '—'}</td>
                  <td><RoleBadge role={u.role} /></td>
                  <td style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                    {u.created_at ? new Date(u.created_at).toLocaleDateString() : '—'}
                  </td>
                  <td>
                    <div className="user-actions">
                      <button
                        className="btn btn-sm btn-ghost"
                        onClick={() => setEditingUser({ id: u.id, username: u.username, full_name: u.full_name || '', team_name: u.team_name || '', role: u.role, password: '' })}
                        title="Edit user"
                      >
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                          <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
                        </svg>
                      </button>
                      <button
                        className="btn btn-sm btn-ghost"
                        onClick={() => handleDelete(u.id, u.username)}
                        title="Delete user"
                      >
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/>
                          <path d="M10 11v6M14 11v6"/><path d="M9 6V4h6v2"/>
                        </svg>
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}


// ── Groups Panel (admin) ─────────────────────────────────────────
function GroupsPanel({ token, onToast }) {
  const [groups, setGroups] = useState([])
  const [newGroup, setNewGroup] = useState({ name: '', team_name: '' })
  const [creating, setCreating] = useState(false)
  const [showCreate, setShowCreate] = useState(false)
  const [selectedGroup, setSelectedGroup] = useState(null)
  const [messages, setMessages] = useState([])
  const [loadingMsgs, setLoadingMsgs] = useState(false)
  const [inviteGroup, setInviteGroup] = useState(null)   // group to invite into

  async function loadGroups() {
    try {
      const data = await listAdminGroups(token)
      setGroups(data.groups || [])
    } catch (err) {
      onToast(`Failed to load groups: ${err.message}`, 'error')
    }
  }

  useEffect(() => { loadGroups() }, [token])

  async function handleCreate(e) {
    e.preventDefault()
    setCreating(true)
    try {
      await createGroup(newGroup.name, newGroup.team_name, token)
      onToast('Group created', 'success')
      setNewGroup({ name: '', team_name: '' })
      setShowCreate(false)
      loadGroups()
    } catch (err) {
      onToast(err.message, 'error')
    } finally {
      setCreating(false)
    }
  }

  async function handleDelete(id, name) {
    if (!confirm(`Delete group "${name}" and all its messages?`)) return
    try {
      await deleteGroup(id, token)
      onToast('Group deleted', 'success')
      if (selectedGroup?.id === id) { setSelectedGroup(null); setMessages([]) }
      loadGroups()
    } catch (err) { onToast(err.message, 'error') }
  }

  async function handleViewMessages(group) {
    setSelectedGroup(group)
    setLoadingMsgs(true)
    try {
      const data = await getAdminGroupMessages(group.id, token)
      setMessages(data.messages || [])
    } catch (err) {
      onToast(`Failed to load messages: ${err.message}`, 'error')
    } finally {
      setLoadingMsgs(false)
    }
  }

  const avatarColors = ['#6366f1','#8b5cf6','#ec4899','#14b8a6','#f59e0b','#3b82f6']
  const avatarColor = (name) => {
    const c = (name || 'U').charCodeAt(0)
    return avatarColors[c % avatarColors.length]
  }

  // ── Inline invite modal ──────────────────────────────────────
  function InviteGroupModal({ group }) {
    const [allUsers, setAllUsers] = useState([])
    const [currentMembers, setCurrentMembers] = useState(new Set())
    const [search, setSearch] = useState('')
    const [selected, setSelected] = useState(new Set())
    const [sending, setSending] = useState(false)
    const [done, setDone] = useState(false)

    useEffect(() => {
      Promise.all([listAllUsers(token), getGroupMembers(group.id, token)])
        .then(([ud, md]) => {
          setCurrentMembers(new Set((md.members || []).map(m => m.user_id)))
          setAllUsers(ud.users || [])
        }).catch(() => {})
    }, [])

    const filtered = allUsers.filter(u =>
      !currentMembers.has(u.id) &&
      (u.full_name.toLowerCase().includes(search.toLowerCase()) ||
       u.username.toLowerCase().includes(search.toLowerCase()))
    )

    function toggle(id) {
      setSelected(prev => { const n = new Set(prev); n.has(id) ? n.delete(id) : n.add(id); return n })
    }

    async function doInvite() {
      if (!selected.size) return
      setSending(true)
      try {
        await inviteUsersToGroup(group.id, [...selected], token)
        onToast(`Invited ${selected.size} user(s) to "${group.name}"`, 'success')
        setDone(true)
        setTimeout(() => setInviteGroup(null), 1200)
      } catch (err) {
        onToast(err.message, 'error')
      } finally { setSending(false) }
    }

    return (
      <div className="edit-user-overlay" onClick={() => setInviteGroup(null)}>
        <div className="modal-box modal-box--wide" onClick={e => e.stopPropagation()}>
          <div className="modal-header">
            <span className="modal-title">👥 Invite to "{group.name}"</span>
            <button className="modal-close" onClick={() => setInviteGroup(null)}>✕</button>
          </div>
          {done ? (
            <div className="modal-success"><div style={{ fontSize: 40 }}>🎉</div><div>Invitations sent!</div></div>
          ) : (
            <>
              <input
                className="modal-input"
                placeholder="Search users…"
                value={search}
                onChange={e => setSearch(e.target.value)}
                autoFocus
                style={{ margin: '12px 16px 4px' }}
              />
              <div className="invite-user-list">
                {filtered.length === 0 ? (
                  <div className="invite-empty">No eligible users found</div>
                ) : filtered.map(u => (
                  <label key={u.id} className={`invite-user-item ${selected.has(u.id) ? 'selected' : ''}`}>
                    <input type="checkbox" checked={selected.has(u.id)} onChange={() => toggle(u.id)} style={{ display: 'none' }} />
                    <div className="gc-avatar" style={{ background: avatarColor(u.full_name || u.username), width: 30, height: 30, fontSize: 12 }}>
                      {(u.full_name || u.username || 'U').charAt(0).toUpperCase()}
                    </div>
                    <div className="invite-user-info">
                      <div className="invite-user-name">{u.full_name || u.username}</div>
                      <div className="invite-user-meta">@{u.username} · {u.role}</div>
                    </div>
                    {selected.has(u.id) && <span className="invite-check">✓</span>}
                  </label>
                ))}
              </div>
              <div className="modal-actions" style={{ padding: '0 16px 16px' }}>
                <button className="btn btn-ghost" onClick={() => setInviteGroup(null)}>Cancel</button>
                <button className="btn btn-primary" disabled={!selected.size || sending} onClick={doInvite}>
                  {sending ? 'Sending…' : `Invite ${selected.size || ''} ${selected.size === 1 ? 'person' : 'people'}`}
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="groups-panel">
      {inviteGroup && <InviteGroupModal group={inviteGroup} />}
      {/* Message history modal */}
      {selectedGroup && (
        <div className="edit-user-overlay" onClick={() => { setSelectedGroup(null); setMessages([]) }}>
          <div className="groups-msg-modal" onClick={(e) => e.stopPropagation()}>
            <div className="edit-user-modal-header">
              <span>💬 {selectedGroup.name} — Chat History <span style={{ color: 'var(--text-muted)', fontSize: 12 }}>({selectedGroup.team_name})</span></span>
              <button className="btn btn-ghost" onClick={() => { setSelectedGroup(null); setMessages([]) }} style={{ padding: '4px 8px' }}>✕</button>
            </div>
            <div className="groups-msg-list">
              {loadingMsgs ? (
                <div style={{ textAlign: 'center', padding: '24px', color: 'var(--text-muted)' }}>Loading messages…</div>
              ) : messages.length === 0 ? (
                <div style={{ textAlign: 'center', padding: '24px', color: 'var(--text-muted)' }}>No messages yet in this group.</div>
              ) : (
                messages.map((m) => (
                  <div key={m.id} className="groups-msg-row">
                    <div className="gc-avatar" style={{ background: avatarColor(m.full_name || m.username), flexShrink: 0, width: 32, height: 32, fontSize: 13 }}>
                      {(m.full_name || m.username || 'U').charAt(0).toUpperCase()}
                    </div>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ display: 'flex', gap: 8, alignItems: 'baseline', marginBottom: 3 }}>
                        <span style={{ fontWeight: 600, fontSize: 13, color: 'var(--text)' }}>{m.full_name || m.username}</span>
                        <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{m.created_at ? new Date(m.created_at).toLocaleString() : ''}</span>
                      </div>
                      <div style={{ fontSize: 14, color: 'var(--text)', lineHeight: 1.5, wordBreak: 'break-word' }}>{m.content}</div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      <div className="users-section">
        <div className="users-section-header">
          <span className="users-section-title">Group Chats ({groups.length})</span>
          <button className="btn btn-sm btn-primary" onClick={() => setShowCreate(!showCreate)}>
            {showCreate ? 'Cancel' : '+ Create Group'}
          </button>
        </div>

        {showCreate && (
          <form className="create-user-form" onSubmit={handleCreate}>
            <div className="form-row-3">
              <div className="form-group">
                <label className="form-label">Group Name</label>
                <input
                  className="form-input"
                  placeholder="e.g. HR Announcements"
                  value={newGroup.name}
                  onChange={(e) => setNewGroup((p) => ({ ...p, name: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label">Team Name</label>
                <input
                  className="form-input"
                  placeholder="e.g. HR, Engineering, Sales"
                  value={newGroup.team_name}
                  onChange={(e) => setNewGroup((p) => ({ ...p, team_name: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group" style={{ display: 'flex', alignItems: 'flex-end' }}>
                <button type="submit" className="btn btn-primary btn-full" disabled={creating}>
                  {creating ? 'Creating…' : 'Create'}
                </button>
              </div>
            </div>
          </form>
        )}

        <div className="users-table-wrap">
          {groups.length === 0 ? (
            <div style={{ padding: '32px', textAlign: 'center', color: 'var(--text-muted)' }}>
              No groups yet. Create one to get started.
            </div>
          ) : (
            <table className="users-table">
              <thead>
                <tr>
                  <th>Group Name</th>
                  <th>Team</th>
                  <th>Created By</th>
                  <th>Created</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {groups.map((g) => (
                  <tr key={g.id}>
                    <td>
                      <span style={{ fontWeight: 600 }}>💬 {g.name}</span>
                    </td>
                    <td><span className="role-badge badge-employee">{g.team_name}</span></td>
                    <td style={{ fontSize: 12 }}>{g.created_by}</td>
                    <td style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                      {g.created_at ? new Date(g.created_at).toLocaleDateString() : '—'}
                    </td>
                    <td>
                      <div className="user-actions">
                        <button
                          className="btn btn-sm btn-ghost"
                          onClick={() => setInviteGroup(g)}
                          title="Invite members"
                        >
                          👥 Invite
                        </button>
                        <button
                          className="btn btn-sm btn-ghost"
                          onClick={() => handleViewMessages(g)}
                          title="View chat history"
                        >
                          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
                          </svg>
                          View
                        </button>
                        <button
                          className="btn btn-sm btn-ghost"
                          onClick={() => handleDelete(g.id, g.name)}
                          title="Delete group"
                        >
                          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/>
                            <path d="M10 11v6M14 11v6"/><path d="M9 6V4h6v2"/>
                          </svg>
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  )
}


// ── Main AdminPage ───────────────────────────────────────────────
export default function AdminPage() {
  const { user, role, token } = useAuth()
  const [documents, setDocuments] = useState([])
  const [tickets, setTickets] = useState([])
  const [toasts, setToasts] = useState([])
  const [tab, setTab] = useState(role === 'super_admin' ? 'users' : 'documents')
  const [loadingDocs, setLoadingDocs] = useState(false)
  const [errorDocs, setErrorDocs] = useState('')
  const [loadingTickets, setLoadingTickets] = useState(false)
  const [errorTickets, setErrorTickets] = useState('')

  function showToast(message, type = 'info') {
    const id = Date.now()
    setToasts((prev) => [...prev, { id, message, type }])
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 4000)
  }

  async function loadDocuments() {
    setLoadingDocs(true)
    setErrorDocs('')
    try {
      const data = await listDocuments(token)
      setDocuments(data.documents || [])
    } catch (err) {
      setErrorDocs(err.message || 'Failed to load documents')
      showToast(`Failed to load documents: ${err.message}`, 'error')
    } finally {
      setLoadingDocs(false)
    }
  }

  async function loadTickets() {
    setLoadingTickets(true)
    setErrorTickets('')
    try {
      const data = await listTickets(token)
      setTickets(data.tickets || [])
    } catch (err) {
      setErrorTickets(err.message || 'Failed to load tickets')
      showToast(`Failed to load tickets: ${err.message}`, 'error')
    } finally {
      setLoadingTickets(false)
    }
  }

  useEffect(() => {
    loadDocuments()
    loadTickets()
  }, [])

  const totalChunks = documents.reduce((sum, d) => sum + d.chunks_count, 0)
  const individualTickets = tickets.filter((t) => !t.group_id)
  const openTickets = individualTickets.filter((t) => t.status === 'open').length

  const tabs = [
    ...(role === 'super_admin' ? [{ key: 'users', label: '👥 Users' }] : []),
    { key: 'groups', label: '💬 Groups' },
    { key: 'documents', label: 'Documents' },
    { key: 'upload', label: 'Upload' },
    { key: 'tickets', label: `Tickets${openTickets > 0 ? ` (${openTickets})` : ''}` },
  ]

  return (
    <div className="main-content" style={{ display: 'flex', flexDirection: 'column' }}>
      <div className="admin-page">
        <div className="admin-header">
          <div className="admin-title-section">
            <h1>{role === 'super_admin' ? 'Super Admin Dashboard' : 'Admin Dashboard'}</h1>
            <p>Manage policy documents, tickets{role === 'super_admin' ? ', and users' : ''}</p>
          </div>
          <div className="admin-user-bar">
            <div className="admin-user-avatar">
              {(user?.full_name || user?.username || 'A').charAt(0).toUpperCase()}
            </div>
            <div>
              <div className="admin-user-name">{user?.full_name || user?.username}</div>
              {user?.team_name && <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{user.team_name}</div>}
            </div>
            <span className={`role-badge ${role === 'super_admin' ? 'badge-super' : 'badge-admin'}`}>
              {role === 'super_admin' ? 'Super Admin' : 'Admin'}
            </span>
          </div>
        </div>

        <div className="stats-grid">
          <div className="stat-card">
            <div className="stat-label">Documents</div>
            <div className="stat-value">{documents.length}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Chunks</div>
            <div className="stat-value">{totalChunks.toLocaleString()}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Open Tickets</div>
            <div className="stat-value" style={{ color: openTickets > 0 ? 'var(--warning)' : 'var(--accent)' }}>
              {openTickets}
            </div>
          </div>
        </div>

        <div className="admin-tabs">
          {tabs.map(({ key, label }) => (
            <button
              key={key}
              onClick={() => setTab(key)}
              className={`admin-tab ${tab === key ? 'active' : ''}`}
            >
              {label}
            </button>
          ))}
        </div>

        {tab === 'users' && role === 'super_admin' && (
          <div className="card">
            <div className="card-header">
              <span className="card-icon" style={{ background: 'var(--accent-gradient)' }}>👥</span>
              <div>
                <div className="card-title">User Management</div>
                <div className="card-sub">Activate pending accounts and manage all users</div>
              </div>
              <button className="btn btn-ghost" style={{ marginLeft: 'auto' }} onClick={() => window.location.reload()}>Refresh</button>
            </div>
            <UsersPanel token={token} onToast={showToast} />
          </div>
        )}

        {tab === 'documents' && (
          <div className="card">
            <div className="card-header">
              <span className="card-icon card-icon-doc">DOC</span>
              <div>
                <div className="card-title">Indexed Documents</div>
                <div className="card-sub">Policy documents the AI uses to answer questions</div>
              </div>
              <button className="btn btn-ghost" style={{ marginLeft: 'auto' }} onClick={loadDocuments} disabled={loadingDocs}>
                {loadingDocs ? 'Refreshing...' : 'Refresh'}
              </button>
            </div>
            {loadingDocs && documents.length === 0 ? (
              <div className="auth-loading" style={{ height: '200px', background: 'transparent' }}>
                <div className="auth-loading-spinner" />
              </div>
            ) : errorDocs && documents.length === 0 ? (
              <div className="empty-state error-state" style={{ padding: '3.5rem 1.5rem' }}>
                <div className="empty-icon-wrap" style={{ background: 'rgba(239, 68, 68, 0.08)', color: 'var(--error)', borderColor: 'rgba(239, 68, 68, 0.2)' }}>
                  <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <circle cx="12" cy="12" r="10" />
                    <line x1="12" y1="8" x2="12" y2="12" />
                    <line x1="12" y1="16" x2="12.01" y2="16" />
                  </svg>
                </div>
                <div className="empty-title" style={{ color: 'var(--text-primary)' }}>Failed to load documents</div>
                <div className="empty-sub" style={{ color: 'var(--text-muted)', marginBottom: '1.25rem' }}>
                  {errorDocs}
                </div>
                <button className="btn btn-primary" onClick={loadDocuments}>
                  Retry Connection
                </button>
              </div>
            ) : (
              <DocumentList
                documents={documents}
                adminToken={token}
                onDeleted={(id) => setDocuments((prev) => prev.filter((d) => d.id !== id))}
                onToast={showToast}
              />
            )}
          </div>
        )}

        {tab === 'upload' && (
          <div className="card">
            <div className="card-header">
              <span className="card-icon card-icon-upload">UP</span>
              <div>
                <div className="card-title">Upload Policy Document</div>
                <div className="card-sub">Documents are automatically chunked, embedded, and indexed</div>
              </div>
            </div>
            <PolicyUpload
              adminToken={token}
              onUploadSuccess={() => { loadDocuments(); setTab('documents') }}
              onToast={showToast}
            />
          </div>
        )}

        {tab === 'tickets' && (
          <div className="card">
            <div className="card-header">
              <span className="card-icon card-icon-ticket">TK</span>
              <div>
                <div className="card-title">HR Fallback Tickets</div>
                <div className="card-sub">Questions the AI could not answer — respond here</div>
              </div>
              <button className="btn btn-ghost" style={{ marginLeft: 'auto' }} onClick={loadTickets} disabled={loadingTickets}>
                {loadingTickets ? 'Refreshing...' : 'Refresh'}
              </button>
            </div>
            {loadingTickets && individualTickets.length === 0 ? (
              <div className="auth-loading" style={{ height: '200px', background: 'transparent' }}>
                <div className="auth-loading-spinner" />
              </div>
            ) : errorTickets && individualTickets.length === 0 ? (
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
                  {errorTickets}
                </div>
                <button className="btn btn-primary" onClick={loadTickets}>
                  Retry Connection
                </button>
              </div>
            ) : (
              <TicketList
                tickets={individualTickets}
                adminToken={token}
                currentUser={user}
                onTicketAnswered={loadTickets}
                onToast={showToast}
              />
            )}
          </div>
        )}

        {tab === 'groups' && (
          <div className="card">
            <div className="card-header">
              <span className="card-icon" style={{ background: 'linear-gradient(135deg,#6366f1,#8b5cf6)' }}>💬</span>
              <div>
                <div className="card-title">Group Chats</div>
                <div className="card-sub">Create team group chats and monitor member conversations</div>
              </div>
              <button className="btn btn-ghost" style={{ marginLeft: 'auto' }} onClick={() => window.location.reload()}>Refresh</button>
            </div>
            <GroupsPanel token={token} onToast={showToast} />
          </div>
        )}
      </div>

      <Toast toasts={toasts} />
    </div>
  )
}
