/**
 * App.jsx — Root application for Triple-A (Automation AI Agent).
 */
import { createContext, lazy, Suspense, useState, useCallback, useRef, useEffect } from 'react'
import { CheckCircle, AlertCircle, Info, X } from 'lucide-react'
import Sidebar from './components/layout/Sidebar.jsx'
import TopBar from './components/layout/TopBar.jsx'
import Login from './components/auth/Login.jsx'
import { codebeamerStatus, getMe, jenkinsStatus } from './utils/api.js'

const TAB_COMPONENTS = {
  dashboard: lazy(() => import('./components/dashboard/DashboardTab.jsx')),
  generator: lazy(() => import('./components/generator/GeneratorTab.jsx')),
  knowledge: lazy(() => import('./components/knowledge/KnowledgeTab.jsx')),
  runner: lazy(() => import('./components/runner/RunnerTab.jsx')),
  chat: lazy(() => import('./components/chat/ChatTab.jsx')),
  config: lazy(() => import('./components/connect/ConnectTab.jsx')),
}

/* ─── Contexts ─────────────────────────────────────────── */
export const AppContext = createContext(null)
export const ToastContext = createContext(null)

/* ─── Toast Component ────────────────────────────────────── */
const TOAST_ICONS = { success: CheckCircle, error: AlertCircle, info: Info }
const TOAST_STYLES = {
  success: { bg: '#ECFDF5', border: 'rgba(5,150,105,0.3)',   icon: '#059669', msgColor: '#065F46' },
  error:   { bg: '#FEF2F2', border: 'rgba(220,38,38,0.3)',   icon: '#DC2626', msgColor: '#7F1D1D' },
  info:    { bg: '#EFF6FF', border: 'rgba(59,130,246,0.3)',  icon: '#2563EB', msgColor: '#1E3A5F' },
}

function Toast({ id, type = 'info', message, onDismiss }) {
  const Icon = TOAST_ICONS[type]
  const s = TOAST_STYLES[type]

  useEffect(() => {
    const t = setTimeout(() => onDismiss(id), 4500)
    return () => clearTimeout(t)
  }, [id, onDismiss])

  return (
    <div className="flex items-start gap-3 px-4 py-3 rounded-xl animate-slide-in-right"
      style={{
        background: s.bg,
        border: `1px solid ${s.border}`,
        minWidth: '280px', maxWidth: '380px',
        boxShadow: '0 4px 16px rgba(0,0,0,0.08)',
      }}>
      <Icon size={15} style={{ color: s.icon, marginTop: '2px', flexShrink: 0 }} />
      <p style={{ fontSize: 13, flex: 1, color: s.msgColor }}>{message}</p>
      <button
        onClick={() => onDismiss(id)}
        style={{ color: '#9CA3AF', background: 'none', border: 'none', cursor: 'pointer', flexShrink: 0, lineHeight: 1 }}
        onMouseEnter={e => e.currentTarget.style.color = '#374151'}
        onMouseLeave={e => e.currentTarget.style.color = '#9CA3AF'}
      >
        <X size={13} />
      </button>
    </div>
  )
}

/* ─── Main App ─────────────────────────────────────────── */
export default function App() {
  const [activeTab, setActiveTab] = useState('chat')
  const [visitedTabs, setVisitedTabs] = useState(() => new Set(['chat']))
  const [model, setModel] = useState('qwen3.5:4b')
  const [currentUser, setCurrentUser] = useState(null)
  const [loadingUser, setLoadingUser] = useState(true)
  const [toasts, setToasts] = useState([])
  const toastCounter = useRef(0)

  // Codebeamer / Jenkins connection state
  const [cbConnected, setCbConnected] = useState(false)
  const [jkConnected, setJkConnected] = useState(false)

  // Selected test items (from Codebeamer)
  const [selectedItems, setSelectedItems] = useState([])

  // Output folder for generated scripts
  const [outputDir, setOutputDir] = useState('')

  useEffect(() => {
    async function loadUser() {
      const token = localStorage.getItem('token')
      if (token) {
        try {
          const user = await getMe()
          setCurrentUser(user)
        } catch {
          localStorage.removeItem('token')
        }
      }
      setLoadingUser(false)
    }
    loadUser()
  }, [])

  useEffect(() => {
    if (!currentUser) return

    if (currentUser.role === 'admin' || currentUser.role === 'super_admin') {
      setOutputDir(localStorage.getItem('output_dir') || '')
    } else {
      setOutputDir('')
    }

    Promise.allSettled([codebeamerStatus(), jenkinsStatus()]).then(([cbResult, jkResult]) => {
      if (cbResult.status === 'fulfilled') setCbConnected(Boolean(cbResult.value.connected))
      if (jkResult.status === 'fulfilled') setJkConnected(Boolean(jkResult.value.connected))
    })
  }, [currentUser])

  useEffect(() => {
    if (currentUser?.role === 'member' && activeTab === 'config') {
      setActiveTab('generator')
    }
  }, [activeTab, currentUser])

  useEffect(() => {
    setVisitedTabs(previous => {
      if (previous.has(activeTab)) return previous
      const next = new Set(previous)
      next.add(activeTab)
      return next
    })
  }, [activeTab])

  const showToast = useCallback((message, type = 'info') => {
    const id = ++toastCounter.current
    setToasts(prev => [...prev, { id, message, type }])
  }, [])

  const dismissToast = useCallback((id) => {
    setToasts(prev => prev.filter(t => t.id !== id))
  }, [])

  const appValue = {
    activeTab, setActiveTab,
    model, setModel,
    currentUser, setCurrentUser,
    cbConnected, setCbConnected,
    jkConnected, setJkConnected,
    selectedItems, setSelectedItems,
    outputDir, setOutputDir,
  }
  const toastValue = { showToast }

  if (loadingUser) {
    return (
      <div className="flex flex-col items-center justify-center h-screen">
        <div className="w-10 h-10 border-2 border-accent border-t-transparent rounded-full animate-spin mb-4"
          style={{ borderColor: '#0969da', borderTopColor: 'transparent' }} />
        <p className="text-sm text-muted">Loading session...</p>
      </div>
    )
  }

  if (!currentUser) {
    return (
      <ToastContext.Provider value={toastValue}>
        <Login onLoginSuccess={(user) => setCurrentUser(user)} />
        <div className="fixed bottom-6 right-6 z-[100] flex flex-col gap-2 items-end pointer-events-none">
          {toasts.map(t => (
            <div key={t.id} className="pointer-events-auto">
              <Toast {...t} onDismiss={dismissToast} />
            </div>
          ))}
        </div>
      </ToastContext.Provider>
    )
  }

  return (
    <AppContext.Provider value={appValue}>
      <ToastContext.Provider value={toastValue}>
        <div className="flex h-full overflow-hidden" style={{ background: 'var(--color-bg)' }}>
          <Sidebar />
          <div className="flex flex-col flex-1 min-w-0 overflow-hidden" style={{ background: 'var(--color-surface-2)' }}>
            <TopBar />
            <main className="flex-1 overflow-hidden relative pb-[58px] md:pb-0">
              <div className="relative h-full">
                <Suspense fallback={(
                  <div className="h-full flex items-center justify-center text-sm text-slate-500">
                    Loading workspace...
                  </div>
                )}>
                  {Object.entries(TAB_COMPONENTS).map(([tabId, Component]) => (
                    visitedTabs.has(tabId) && (
                      <div key={tabId} style={{ display: activeTab === tabId ? 'contents' : 'none' }}>
                        <Component />
                      </div>
                    )
                  ))}
                </Suspense>
              </div>
            </main>
          </div>
        </div>

        {/* Toast container */}
        <div className="fixed bottom-6 right-6 z-[100] flex flex-col gap-2 items-end pointer-events-none">
          {toasts.map(t => (
            <div key={t.id} className="pointer-events-auto">
              <Toast {...t} onDismiss={dismissToast} />
            </div>
          ))}
        </div>
      </ToastContext.Provider>
    </AppContext.Provider>
  )
}
