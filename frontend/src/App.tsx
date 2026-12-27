import { useState } from 'react'
import { Navigate, Route, Routes } from 'react-router'
import { Layout } from './components/Layout'
import { AdminPage } from './pages/AdminPage'
import { AuthPage } from './pages/AuthPage'
import { HistoryPage } from './pages/HistoryPage'
import { HomePage } from './pages/HomePage'
import { LivePage } from './pages/LivePage'
import { SessionPage } from './pages/SessionPage'
import { SettingsPage } from './pages/SettingsPage'
import { WelcomePage } from './pages/WelcomePage'
import { useApp } from './state'

const WELCOMED = 'smartvision.presentation-lue'

export function App() {
  const { user, loading } = useApp()
  const [welcomed, setWelcomed] = useState(() => localStorage.getItem(WELCOMED) === '1')

  if (loading) return <p className="boot">Chargement…</p>
  if (!welcomed) {
    return (
      <Layout>
        <WelcomePage
          onDone={() => {
            localStorage.setItem(WELCOMED, '1')
            setWelcomed(true)
          }}
        />
      </Layout>
    )
  }
  if (!user) {
    return (
      <Layout>
        <Routes>
          <Route path="/inscription" element={<AuthPage key="register" mode="register" />} />
          <Route path="*" element={<AuthPage key="login" mode="login" />} />
        </Routes>
      </Layout>
    )
  }
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/direct" element={<LivePage />} />
        <Route path="/historique" element={<HistoryPage />} />
        <Route path="/analyses/:id" element={<SessionPage />} />
        <Route path="/reglages" element={<SettingsPage />} />
        {user.role === 'ADMIN' && <Route path="/administration" element={<AdminPage />} />}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  )
}
