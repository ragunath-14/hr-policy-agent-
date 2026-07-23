import { createContext, useContext, useState, useEffect, useCallback } from 'react'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem('hr_token') || '')
  const [user, setUser] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem('hr_user') || 'null')
    } catch { return null }
  })
  const [loading, setLoading] = useState(false)

  const login = useCallback((tokenValue, userData) => {
    setToken(tokenValue)
    setUser(userData)
    localStorage.setItem('hr_token', tokenValue)
    localStorage.setItem('hr_user', JSON.stringify(userData))
  }, [])

  const logout = useCallback(() => {
    setToken('')
    setUser(null)
    localStorage.removeItem('hr_token')
    localStorage.removeItem('hr_user')
  }, [])

  // On mount, verify token is still valid
  useEffect(() => {
    if (!token) return
    setLoading(true)
    fetch('/api/auth/verify', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((r) => {
        if (!r.ok) throw new Error('invalid')
        return r.json()
      })
      .then((data) => {
        setUser({
          id: data.user_id,
          username: data.username,
          role: data.role,
          full_name: data.full_name,
          team_name: data.team_name,
        })
      })
      .catch(() => logout())
      .finally(() => setLoading(false))
  }, []) // eslint-disable-line

  const isAuthenticated = !!token && !!user
  const role = user?.role || null

  return (
    <AuthContext.Provider value={{ token, user, role, isAuthenticated, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
