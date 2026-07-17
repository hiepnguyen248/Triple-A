import {
  BookOpen, Bot, ChevronLeft, ChevronRight, LogOut,
  MessageSquare, Play, Settings, Zap, LayoutDashboard,
} from 'lucide-react'
import { useContext, useState } from 'react'
import { AppContext } from '../../App.jsx'

const NAV_ITEMS = [
  { id: 'chat', label: 'Assistant', description: 'Automation Q&A', icon: MessageSquare },
  { id: 'generator', label: 'Generator', description: 'Codebeamer to Robot', icon: Zap },
  { id: 'runner', label: 'Runner', description: 'Run with Jenkins', icon: Play },
  { id: 'knowledge', label: 'Knowledge', description: 'Manage keyword sources', icon: BookOpen },
  { id: 'dashboard', label: 'AI Usage', description: 'Tokens & quota usage', icon: LayoutDashboard },
  { id: 'config', label: 'Configuration', description: 'Connections and paths', icon: Settings },
]

const ROLE_COLORS = {
  super_admin: { text: '#0F6CBD', bg: 'rgba(15,108,189,0.1)', label: 'Super Admin' },
  admin: { text: '#059669', bg: 'rgba(5,150,105,0.1)', label: 'Admin' },
  member: { text: '#64748B', bg: 'rgba(100,116,139,0.1)', label: 'Member' },
}

export default function Sidebar() {
  const {
    activeTab, setActiveTab, currentUser, setCurrentUser,
    selectedItems,
  } = useContext(AppContext)
  const [collapsed, setCollapsed] = useState(false)
  const visibleNavItems = NAV_ITEMS.filter(item => item.id !== 'config' || currentUser?.role !== 'member')
  const roleInfo = ROLE_COLORS[currentUser?.role] || ROLE_COLORS.member

  const handleLogout = () => {
    localStorage.removeItem('token')
    setCurrentUser(null)
  }

  return (
    <>
      <aside
        className={`relative hidden md:flex flex-col h-full flex-shrink-0 transition-[width] duration-220 ${
          collapsed ? 'w-[60px]' : 'w-[245px]'
        }`}
        style={{
          background: '#FFFFFF',
          borderRight: '1px solid var(--color-border)',
        }}
      >
        {/* Collapse toggle */}
        <button
          type="button"
          onClick={() => setCollapsed(value => !value)}
          className="absolute -right-3 top-[52px] z-20 w-6 h-6 rounded-full flex items-center justify-center transition-all duration-150"
          style={{
            background: '#fff',
            border: '1.5px solid var(--color-border)',
            boxShadow: '0 1px 4px rgba(15,23,42,0.10)',
            color: '#64748B',
          }}
          onMouseEnter={e => { e.currentTarget.style.borderColor = 'var(--color-accent)'; e.currentTarget.style.color = 'var(--color-accent)' }}
          onMouseLeave={e => { e.currentTarget.style.borderColor = 'var(--color-border)'; e.currentTarget.style.color = '#64748B' }}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <ChevronRight size={12} /> : <ChevronLeft size={12} />}
        </button>

        {/* Logo */}
        <div
          className={`flex items-center gap-2.5 px-3.5 h-[56px] flex-shrink-0 ${collapsed ? 'justify-center' : ''}`}
          style={{ borderBottom: '1px solid var(--color-border)' }}
        >
          <div
            className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0"
            style={{ background: 'var(--gradient-primary)', boxShadow: '0 2px 8px rgba(15,108,189,0.28)' }}
          >
            <Bot size={16} className="text-white" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <p className="font-bold text-[15.5px] text-slate-900 tracking-tight">Triple-A</p>
            </div>
          )}
        </div>

        {/* Navigation */}
        <nav className="flex-1 overflow-y-auto no-scrollbar p-2 space-y-0.5" aria-label="Main navigation">
          {visibleNavItems.map(item => {
            const Icon = item.icon
            const isActive = activeTab === item.id
            const itemCount = item.id === 'generator' ? selectedItems.length : 0
            return (
              <button
                type="button"
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                aria-current={isActive ? 'page' : undefined}
                title={collapsed ? item.label : undefined}
                className={`sidebar-nav-item w-full flex items-center gap-2.5 text-left ${
                  collapsed ? 'justify-center px-0 py-2.5' : 'px-3.5 py-2.5'
                } ${isActive ? 'active' : ''}`}
              >
                <span className={`w-8 h-8 rounded-md flex items-center justify-center flex-shrink-0 transition-all ${
                  isActive
                    ? 'text-white'
                    : 'text-slate-400'
                }`}
                  style={isActive ? { background: 'var(--gradient-primary)', boxShadow: '0 2px 6px rgba(15,108,189,0.25)' } : {}}
                >
                  <Icon size={16} />
                </span>
                {!collapsed && (
                  <span className="min-w-0 flex-1">
                    <span className={`block text-[13.5px] font-semibold leading-tight truncate ${isActive ? 'text-slate-900' : 'text-slate-600'}`}>
                      {item.label}
                    </span>
                    <span className="block text-[10.5px] text-slate-400 truncate mt-0.5">{item.description}</span>
                  </span>
                )}
                {!collapsed && itemCount > 0 && (
                  <span className="badge-info text-[9px] px-1.5">{itemCount}</span>
                )}
              </button>
            )
          })}
        </nav>
      </aside>

      {/* Mobile bottom nav */}
      <nav
        className="fixed md:hidden bottom-0 inset-x-0 z-40 h-[58px] flex items-stretch overflow-x-auto"
        style={{ background: '#fff', borderTop: '1px solid var(--color-border)', boxShadow: '0 -2px 12px rgba(15,23,42,0.08)' }}
        aria-label="Mobile navigation"
      >
        {visibleNavItems.map(item => {
          const Icon = item.icon
          const isActive = activeTab === item.id
          return (
            <button
              type="button"
              key={item.id}
              onClick={() => setActiveTab(item.id)}
              aria-current={isActive ? 'page' : undefined}
              className={`relative min-w-[62px] flex-1 flex flex-col items-center justify-center gap-1 text-[9px] font-bold transition-colors`}
              style={{ color: isActive ? 'var(--color-accent)' : '#94A3B8' }}
            >
              {isActive && (
                <span className="absolute top-0 inset-x-2 h-0.5 rounded-b-full"
                  style={{ background: 'var(--gradient-primary)' }} />
              )}
              <Icon size={17} />
              <span>{item.label === 'Configuration' ? 'Config' : item.label}</span>
              {item.id === 'generator' && selectedItems.length > 0 && (
                <span className="absolute top-1.5 right-2 min-w-4 h-4 px-1 rounded-full text-white text-[9px] flex items-center justify-center"
                  style={{ background: 'var(--gradient-primary)' }}>
                  {selectedItems.length}
                </span>
              )}
            </button>
          )
        })}
      </nav>
    </>
  )
}
