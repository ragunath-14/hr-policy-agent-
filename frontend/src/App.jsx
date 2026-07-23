import { useState, useEffect, useCallback } from 'react'
import { AuthProvider, useAuth } from './context/AuthContext'
import Sidebar from './components/Sidebar'
import ChatPage from './pages/ChatPage'
import AdminPage from './pages/AdminPage'
import LoginPage from './pages/LoginPage'
import MyTicketsPage from './pages/MyTicketsPage'
import GroupChatPage from './pages/GroupChatPage'
import GroupTicketsPage from './pages/GroupTicketsPage'
import { checkHealth } from './lib/api'

function AppInner() {
  const { isAuthenticated, loading, role } = useAuth()

  const defaultPage = role === 'employee' ? 'chat' : 'admin'
  const [currentPage, setCurrentPage] = useState(defaultPage)
  const [serverOnline, setServerOnline] = useState(false)
  const [chatKey, setChatKey] = useState(0)
  const [initialQuestion, setInitialQuestion] = useState(null)

  // Update default page when role loads
  useEffect(() => {
    if (role) {
      setCurrentPage(role === 'employee' ? 'chat' : 'admin')
    }
  }, [role])

  // Poll server health every 30s
  useEffect(() => {
    async function ping() {
      try {
        await checkHealth()
        setServerOnline(true)
      } catch {
        setServerOnline(false)
      }
    }
    ping()
    const t = setInterval(ping, 30000)
    return () => clearInterval(t)
  }, [])

  const handleNewChat = useCallback((prefillQuestion) => {
    setCurrentPage('chat')
    setChatKey((k) => k + 1)
    setInitialQuestion(typeof prefillQuestion === 'string' ? prefillQuestion : null)
  }, [])

  if (loading) {
    return (
      <div className="auth-loading">
        <div className="auth-loading-spinner" />
      </div>
    )
  }

  if (!isAuthenticated) {
    return <LoginPage />
  }

  return (
    <div className="app-layout">
      <Sidebar
        currentPage={currentPage}
        onNavigate={setCurrentPage}
        onNewChat={handleNewChat}
        serverOnline={serverOnline}
      />

      <div className="main-content">
        {currentPage === 'chat' && (
          <ChatPage
            key={chatKey}
            initialQuestion={initialQuestion}
          />
        )}
        {currentPage === 'tickets' && <MyTicketsPage />}
        {currentPage === 'groups' && <GroupChatPage />}
        {currentPage === 'group-tickets' && <GroupTicketsPage />}
        {currentPage === 'admin' && <AdminPage />}
      </div>
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <AppInner />
    </AuthProvider>
  )
}
