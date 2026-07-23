import { useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { loginUser, signupUser } from '../lib/api'
import ThemeToggle from '../components/ThemeToggle'

const TEAMS = [
  'Engineering', 'Sales', 'HR', 'Finance', 'Marketing', 'Operations', 'Legal', 'Other'
]

export default function LoginPage() {
  const { login } = useAuth()
  const [mode, setMode] = useState('login') // 'login' | 'signup'

  // Login fields
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')

  // Sign-up fields
  const [fullName, setFullName] = useState('')
  const [teamName, setTeamName] = useState('')
  const [suPassword, setSuPassword] = useState('')
  const [suConfirm, setSuConfirm] = useState('')
  const [suUsername, setSuUsername] = useState('')

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [successMsg, setSuccessMsg] = useState('')

  async function handleLogin(e) {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const data = await loginUser(username, password)
      login(data.access_token, {
        id: data.user_id,
        username: data.username,
        full_name: data.full_name,
        team_name: data.team_name,
        role: data.role,
      })
    } catch (err) {
      setError(err.message || 'Login failed. Check your credentials.')
    } finally {
      setLoading(false)
    }
  }

  async function handleSignup(e) {
    e.preventDefault()
    setError('')
    setSuccessMsg('')
    if (suPassword !== suConfirm) {
      setError('Passwords do not match')
      return
    }
    setLoading(true)
    try {
      const data = await signupUser({
        username: suUsername,
        password: suPassword,
        full_name: fullName,
        team_name: teamName,
        role: 'employee',
      })
      setSuccessMsg(data.message || 'Account created! Awaiting Super Admin approval.')
      setMode('login')
      setSuUsername(''); setSuPassword(''); setSuConfirm('')
      setFullName(''); setTeamName('')
    } catch (err) {
      setError(err.message || 'Sign up failed. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-page-root">
      {/* background blobs */}
      <div className="login-blob login-blob-1" />
      <div className="login-blob login-blob-2" />

      <div className="login-theme-corner">
        <ThemeToggle compact />
      </div>

      <div className="login-card-wrap">
        {/* Logo */}
        <div className="login-logo-row">
          <div className="login-logo-icon">
            <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/>
              <circle cx="9" cy="7" r="4"/>
              <path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>
            </svg>
          </div>
          <div>
            <div className="login-logo-title">HR Policy Assistant</div>
            <div className="login-logo-sub">Enterprise Knowledge Base</div>
          </div>
        </div>

        {/* Tab switch */}
        <div className="login-tabs">
          <button
            className={`login-tab ${mode === 'login' ? 'active' : ''}`}
            onClick={() => { setMode('login'); setError(''); setSuccessMsg('') }}
          >Sign In</button>
          <button
            className={`login-tab ${mode === 'signup' ? 'active' : ''}`}
            onClick={() => { setMode('signup'); setError(''); setSuccessMsg('') }}
          >Sign Up</button>
        </div>

        {successMsg && (
          <div className="login-success-banner">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="20 6 9 17 4 12"/></svg>
            <span>{successMsg}</span>
          </div>
        )}
        {error && (
          <div className="error-banner error-banner-inline">
            <span>{error}</span>
          </div>
        )}

        {/* ── LOGIN FORM ── */}
        {mode === 'login' && (
          <form className="login-form" onSubmit={handleLogin}>
            <div className="form-group">
              <label className="form-label">Username</label>
              <input
                id="login-username"
                type="text"
                className="form-input"
                placeholder="Enter your username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
                autoFocus
              />
            </div>
            <div className="form-group">
              <label className="form-label">Password</label>
              <input
                id="login-password"
                type="password"
                className="form-input"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <button
              id="login-submit"
              type="submit"
              className="btn btn-primary btn-full"
              disabled={loading}
            >
              {loading ? (
                <span className="btn-spinner">
                  <span className="spinner-dot" />
                  Signing in…
                </span>
              ) : 'Sign In'}
            </button>
            <p className="login-switch-hint">
              Don't have an account?{' '}
              <button type="button" className="login-link" onClick={() => setMode('signup')}>
                Sign up
              </button>
            </p>
          </form>
        )}

        {/* ── SIGN UP FORM ── */}
        {mode === 'signup' && (
          <form className="login-form" onSubmit={handleSignup}>
            <div className="form-row-2">
              <div className="form-group">
                <label className="form-label">Full Name <span className="form-req">*</span></label>
                <input
                  id="signup-fullname"
                  type="text"
                  className="form-input"
                  placeholder="John Smith"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                  autoFocus
                />
              </div>
              <div className="form-group">
                <label className="form-label">Username <span className="form-req">*</span></label>
                <input
                  id="signup-username"
                  type="text"
                  className="form-input"
                  placeholder="johnsmith"
                  value={suUsername}
                  onChange={(e) => setSuUsername(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Team / Department <span className="form-req">*</span></label>
              <select
                id="signup-team"
                className="form-input"
                value={teamName}
                onChange={(e) => setTeamName(e.target.value)}
                required
              >
                <option value="">Select team…</option>
                {TEAMS.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>

            <div className="form-row-2">
              <div className="form-group">
                <label className="form-label">Password <span className="form-req">*</span></label>
                <input
                  id="signup-password"
                  type="password"
                  className="form-input"
                  placeholder="Min 6 characters"
                  value={suPassword}
                  onChange={(e) => setSuPassword(e.target.value)}
                  required
                  minLength={6}
                />
              </div>
              <div className="form-group">
                <label className="form-label">Confirm Password <span className="form-req">*</span></label>
                <input
                  id="signup-confirm"
                  type="password"
                  className="form-input"
                  placeholder="Repeat password"
                  value={suConfirm}
                  onChange={(e) => setSuConfirm(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="signup-notice">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
              <span>Your account will be <strong>pending</strong> until a Super Admin activates it.</span>
            </div>

            <button
              id="signup-submit"
              type="submit"
              className="btn btn-primary btn-full"
              disabled={loading}
            >
              {loading ? (
                <span className="btn-spinner">
                  <span className="spinner-dot" />
                  Creating account…
                </span>
              ) : 'Create Account'}
            </button>
            <p className="login-switch-hint">
              Already have an account?{' '}
              <button type="button" className="login-link" onClick={() => setMode('login')}>
                Sign in
              </button>
            </p>
          </form>
        )}
      </div>
    </div>
  )
}
