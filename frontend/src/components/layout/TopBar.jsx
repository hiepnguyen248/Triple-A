import { BookOpen, Cpu, LogOut, MessageSquare, Play, Settings, Zap, LayoutDashboard } from 'lucide-react'
import { useContext } from 'react'
import { AppContext } from '../../App.jsx'

const PAGE_META = {
  dashboard: { title: 'AI Usage Status', desc: 'System metrics and trends overview', icon: LayoutDashboard, color: '#3B82F6' },
  generator: { title: 'Robot Script Generator', desc: 'Codebeamer test cases to validated Robot Framework suites', icon: Zap, color: '#0F6CBD' },
  knowledge: { title: 'Automation Knowledge', desc: 'Manage Robot Framework keyword sources for RAG', icon: BookOpen, color: '#6366F1' },
  runner:    { title: 'Jenkins Runner', desc: 'Trigger jobs and inspect console output', icon: Play, color: '#059669' },
  chat:      { title: 'Automation Assistant', desc: 'Ask questions using the indexed automation knowledge', icon: MessageSquare, color: '#D97706' },
  config:    { title: 'Configuration', desc: 'Manage connections and generated-script storage', icon: Settings, color: '#64748B' },
}

const ROLE_COLORS = {
  super_admin: { text: '#0F6CBD', bg: 'rgba(15,108,189,0.1)', label: 'Super Admin' },
  admin: { text: '#059669', bg: 'rgba(5,150,105,0.1)', label: 'Admin' },
  member: { text: '#64748B', bg: 'rgba(100,116,139,0.1)', label: 'Member' },
}

export default function TopBar() {
  const { activeTab, setActiveTab, currentUser, setCurrentUser } = useContext(AppContext)
  const meta = PAGE_META[activeTab] || PAGE_META.generator
  const Icon = meta.icon
  const roleInfo = ROLE_COLORS[currentUser?.role] || ROLE_COLORS.member

  const handleLogout = () => {
    localStorage.removeItem('token')
    setCurrentUser(null)
  }

  return (
    <header
      className="h-[56px] flex items-center justify-between px-4 md:px-5 flex-shrink-0"
      style={{
        background: '#fff',
        borderBottom: '1px solid var(--color-border)',
        boxShadow: '0 1px 0 rgba(15,23,42,0.04)',
      }}
    >
      <div className="flex items-center gap-3 min-w-0">
        <div
          className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0"
          style={{
            background: `${meta.color}14`,
            border: `1px solid ${meta.color}28`,
          }}
        >
          <Icon size={16} style={{ color: meta.color }} />
        </div>
        <div className="min-w-0">
          <h1 className="font-bold text-[15.5px] text-slate-900 truncate">{meta.title}</h1>
        </div>
      </div>

      <div className="flex items-center gap-3.5 flex-shrink-0">
        {currentUser && (
          <div className="flex items-center gap-3">
            <div
              className="w-7 h-7 rounded-lg flex items-center justify-center text-white text-[10px] font-bold flex-shrink-0"
              style={{ background: 'var(--gradient-primary)', boxShadow: '0 2px 6px rgba(15,108,189,0.22)' }}
              title={currentUser?.username}
            >
              {currentUser?.username?.slice(0, 2).toUpperCase() || 'U'}
            </div>
            <div className="min-w-0 hidden sm:block">
              <p className="text-[12px] font-semibold text-slate-800 truncate leading-tight">{currentUser?.username}</p>
              <span className="inline-flex items-center text-[9px] font-bold px-1.5 py-0.5 rounded-full mt-0.5"
                style={{ background: roleInfo.bg, color: roleInfo.text }}>
                {roleInfo.label}
              </span>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="w-7 h-7 rounded-md flex items-center justify-center transition-all ml-1.5"
              style={{ color: '#94A3B8' }}
              onMouseEnter={e => { e.currentTarget.style.color = '#DC2626'; e.currentTarget.style.background = '#FEF2F2' }}
              onMouseLeave={e => { e.currentTarget.style.color = '#94A3B8'; e.currentTarget.style.background = 'transparent' }}
              aria-label="Sign out"
              title="Sign out"
            >
              <LogOut size={14} />
            </button>
          </div>
        )}
      </div>
    </header>
  )
}
