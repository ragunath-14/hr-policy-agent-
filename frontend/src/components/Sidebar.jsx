import ThemeToggle from './ThemeToggle'
import { LogoIcon, ChatIcon, SettingsIcon } from './Icons'
import { useAuth } from '../context/AuthContext'

const ROLE_BADGE = {
  super_admin: { label: 'Super Admin', cls: 'badge-super' },
  admin:       { label: 'Admin',       cls: 'badge-admin' },
  employee:    { label: 'Employee',    cls: 'badge-employee' },
}

export default function Sidebar({ currentPage, onNavigate, onNewChat, serverOnline }) {
  const { user, role, logout } = useAuth()

  const isEmployee = role === 'employee'
  const canAccessAdmin = role === 'admin' || role === 'super_admin'

  const badge = ROLE_BADGE[role] || ROLE_BADGE.employee

  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <div className="sidebar-logo">
          <div className="logo-icon">
            <LogoIcon size={18} />
          </div>
          <div>
            <div className="logo-text">HR Policy Assistant</div>
            <div className="logo-sub">Enterprise knowledge base</div>
          </div>
        </div>

        <button className="new-chat-btn" onClick={() => onNewChat()} id="new-chat-btn">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
            <path d="M12 5v14M5 12h14"/>
          </svg>
          <span>New conversation</span>
        </button>
      </div>

      {/* ── Navigation Menu ── */}
      <nav className="sidebar-nav">
        <div className="nav-section-label">Menu</div>
        <button
          className={`nav-item ${currentPage === 'chat' ? 'active' : ''}`}
          onClick={() => onNavigate('chat')}
          id="nav-chat"
        >
          <span className="nav-item-icon"><ChatIcon size={17} /></span>
          <span className="nav-item-text">Chat</span>
        </button>
        {isEmployee && (
          <button
            className={`nav-item ${currentPage === 'tickets' ? 'active' : ''}`}
            onClick={() => onNavigate('tickets')}
            id="nav-tickets"
          >
            <span className="nav-item-icon" style={{ fontSize: '15px', display: 'inline-flex', alignItems: 'center' }}>🎫</span>
            <span className="nav-item-text">My Tickets</span>
          </button>
        )}
        <button
          className={`nav-item ${currentPage === 'groups' ? 'active' : ''}`}
          onClick={() => onNavigate('groups')}
          id="nav-groups"
        >
          <span className="nav-item-icon" style={{ fontSize: '15px', display: 'inline-flex', alignItems: 'center' }}>💬</span>
          <span className="nav-item-text">Group Chat</span>
        </button>
        {canAccessAdmin && (
          <button
            className={`nav-item ${currentPage === 'group-tickets' ? 'active' : ''}`}
            onClick={() => onNavigate('group-tickets')}
            id="nav-group-tickets"
          >
            <span className="nav-item-icon" style={{ fontSize: '15px', display: 'inline-flex', alignItems: 'center' }}>🎫</span>
            <span className="nav-item-text">Group Tickets</span>
          </button>
        )}
        {canAccessAdmin && (
          <button
            className={`nav-item ${currentPage === 'admin' ? 'active' : ''}`}
            onClick={() => onNavigate('admin')}
            id="nav-admin"
          >
            <span className="nav-item-icon"><SettingsIcon size={17} /></span>
            <span className="nav-item-text">{role === 'super_admin' ? 'Super Admin' : 'Admin'}</span>
          </button>
        )}
      </nav>


      <div className="sidebar-footer">
        {/* User info */}
        <div className="sidebar-user-card">
          <div className="sidebar-avatar">
            {(user?.full_name || user?.username || 'U').charAt(0).toUpperCase()}
          </div>
          <div className="sidebar-user-info">
            <div className="sidebar-user-name">{user?.full_name || user?.username}</div>
            <div className="sidebar-user-team">{user?.team_name}</div>
          </div>
          <span className={`role-badge ${badge.cls}`}>{badge.label}</span>
        </div>

        <div className="sidebar-footer-row">
          <ThemeToggle />
          <button className="btn btn-ghost btn-sm" onClick={logout} id="logout-btn" title="Sign out">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>
            </svg>
          </button>
        </div>

        <div className="status-badge">
          <div className={`status-dot ${serverOnline ? '' : 'offline'}`} />
          <span>{serverOnline ? 'System online' : 'System offline'}</span>
        </div>
      </div>
    </aside>
  )
}
