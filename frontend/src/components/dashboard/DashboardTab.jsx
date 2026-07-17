import { useEffect, useState, useContext } from 'react'
import {
  ArrowLeft, Download, Search, CheckCircle2, Cpu, Zap, CheckCheck
} from 'lucide-react'
import { AppContext, ToastContext } from '../../App.jsx'
import { getDashboardStats } from '../../utils/api.js'

export default function DashboardTab() {
  const { showToast } = useContext(ToastContext)
  const { currentUser, setActiveTab } = useContext(AppContext)
  
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [searchTerm, setSearchTerm] = useState('')

  const fetchStats = async (quiet = false) => {
    if (!quiet) setLoading(true)
    else setRefreshing(true)
    try {
      const data = await getDashboardStats()
      setStats(data)
    } catch (err) {
      showToast('Failed to load dashboard metrics: ' + err.message, 'error')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => {
    fetchStats()
  }, [])

  if (loading) {
    return (
      <div className="h-full flex flex-col items-center justify-center text-slate-500">
        <div className="w-10 h-10 border-2 border-indigo-600 border-t-transparent rounded-full animate-spin mb-4" />
        <p className="text-sm font-semibold">Loading agent usage statistics...</p>
      </div>
    )
  }

  // Get metrics from stats backend
  const totalTokens = stats?.total_tokens || 0
  const scriptsGenerated = stats?.scripts_generated || 0
  const scriptsReviewed = stats?.scripts_reviewed || 0
  const totalPassed = Object.values(stats?.user_usage || {}).reduce((sum, u) => sum + (u.passed || 0), 0)

  // Map backend user statistics
  const userUsageMap = stats?.user_usage || {}
  const members = Object.values(userUsageMap).map(m => {
    const isMe = currentUser && m.username.toLowerCase() === currentUser.username.toLowerCase()
    const scripts = m.scripts || 0
    const reviewed = m.reviewed || 0
    return {
      name: m.name || m.username.toUpperCase(),
      username: m.username,
      tokens: m.tokens || 0,
      scripts,
      reviewed,
      passed: m.passed || 0,
      color: m.color || '#3B82F6',
      isMe
    }
  }).sort((a, b) => b.tokens - a.tokens)

  // Add current logged-in user if missing
  if (currentUser && !members.some(m => m.username.toLowerCase() === currentUser.username.toLowerCase())) {
    members.unshift({
      name: currentUser.username.toUpperCase(),
      username: currentUser.username,
      tokens: 0,
      scripts: 0,
      reviewed: 0,
      passed: 0,
      color: '#4F46E5',
      isMe: true
    })
  }

  // Filter based on search
  const filteredMembers = members.filter(m =>
    m.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    m.username.toLowerCase().includes(searchTerm.toLowerCase())
  )

  // CSV download function
  const handleDownloadCSV = () => {
    try {
      const headers = ['Member Name', 'Username', 'Tokens Consumed', 'Test Scripts Generated', 'Test Scripts Reviewed', 'Test Scripts Passed']
      const rows = members.map(m => [
        m.name,
        m.username,
        m.tokens,
        m.scripts,
        m.reviewed,
        m.passed
      ])
      
      const csvContent = [headers.join(','), ...rows.map(r => r.join(','))].join('\n')
      const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.setAttribute('href', url)
      link.setAttribute('download', 'agent_usage_report.csv')
      link.style.visibility = 'hidden'
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      showToast('CSV downloaded successfully', 'success')
    } catch (err) {
      showToast('Failed to export CSV: ' + err.message, 'error')
    }
  }



  return (
    <div className="h-full overflow-y-auto bg-slate-50/50 p-4 md:p-6 space-y-6">
      
      {/* Main Title Section */}
      <div>
        <h2 className="text-2xl font-black text-slate-900 tracking-tight">AI Agent Usage</h2>
        <p className="text-xs text-slate-400 font-medium mt-1">
          LLM tokens consumption and test script generation status overview
        </p>
      </div>

      {/* Card Metrics Row (4 cards) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        {/* Card 1: Tokens Consumed */}
        <div className="rounded-2xl bg-white border border-slate-100 p-5 shadow-sm min-h-[125px] flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div>
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Tokens Consumed</span>
              <span className="text-3xl font-black text-slate-800 tracking-tight mt-2 block font-mono">
                {totalTokens.toLocaleString()}
              </span>
            </div>
            <div className="w-9 h-9 rounded-xl flex items-center justify-center bg-indigo-50 border border-indigo-100 text-indigo-500">
              <Cpu size={16} />
            </div>
          </div>
          <span className="text-[11px] text-slate-400 font-medium">Accumulated token count</span>
        </div>

        {/* Card 2: Test Scripts Generated */}
        <div className="rounded-2xl bg-white border border-slate-100 p-5 shadow-sm min-h-[125px] flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div>
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Test Scripts Generated</span>
              <span className="text-3xl font-black text-indigo-600 tracking-tight mt-2 block font-mono">
                {scriptsGenerated.toLocaleString()}
              </span>
            </div>
            <div className="w-9 h-9 rounded-xl flex items-center justify-center bg-blue-50 border border-blue-100 text-[#0F6CBD]">
              <Zap size={16} />
            </div>
          </div>
          <span className="text-[11px] text-slate-400 font-medium">Robot Framework suites</span>
        </div>

        {/* Card 3: Test Scripts Reviewed */}
        <div className="rounded-2xl bg-white border border-slate-100 p-5 shadow-sm min-h-[125px] flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div>
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Test Scripts Reviewed</span>
              <span className="text-3xl font-black text-slate-800 tracking-tight mt-2 block font-mono">
                {scriptsReviewed.toLocaleString()}
              </span>
            </div>
            <div className="w-9 h-9 rounded-xl flex items-center justify-center bg-emerald-50 border border-emerald-100 text-emerald-600">
              <CheckCircle2 size={16} />
            </div>
          </div>
          <span className="text-[11px] text-slate-400 font-medium">Successfully validated suites</span>
        </div>

        {/* Card 4: Test Scripts Passed */}
        <div className="rounded-2xl bg-white border border-slate-100 p-5 shadow-sm min-h-[125px] flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div>
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Test Scripts Passed</span>
              <span className="text-3xl font-black text-slate-800 tracking-tight mt-2 block font-mono">
                {totalPassed.toLocaleString()}
              </span>
            </div>
            <div className="w-9 h-9 rounded-xl flex items-center justify-center bg-teal-50 border border-teal-100 text-teal-600">
              <CheckCheck size={16} />
            </div>
          </div>
          <span className="text-[11px] text-slate-400 font-medium">Successful execution runs</span>
        </div>
      </div>

      {/* Table Container Card */}
      <div className="rounded-2xl bg-white border border-slate-100 shadow-sm overflow-hidden">
        
        {/* Table Header Row */}
        <div className="p-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-100">
          <h3 className="text-sm font-black text-slate-800 tracking-tight">Usage by Member</h3>
          
          {/* Search & Export Actions */}
          <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2">
            <button
              type="button"
              onClick={handleDownloadCSV}
              className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-xs font-bold text-slate-600 hover:bg-slate-50 transition-all"
            >
              <Download size={13} />
              CSV
            </button>
            <div className="relative">
              <Search size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchTerm}
                onChange={e => setSearchTerm(e.target.value)}
                placeholder="Search by name or AD account..."
                className="input-dark pl-9 pr-4 py-2 text-xs min-h-[36px] w-full sm:w-[220px]"
              />
            </div>
          </div>
        </div>

        {/* Table Element */}
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-100 text-[10px] font-black text-slate-400 uppercase tracking-wider bg-slate-50/50">
                <th className="py-3 px-5" style={{ width: '32%' }}>Member</th>
                <th className="py-3 px-5 text-right" style={{ width: '17%' }}>Tokens Consumed</th>
                <th className="py-3 px-5 text-right" style={{ width: '17%' }}>Test Scripts Generated</th>
                <th className="py-3 px-5 text-right" style={{ width: '17%' }}>Test Scripts Reviewed</th>
                <th className="py-3 px-5 text-right" style={{ width: '17%' }}>Test Scripts Passed</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredMembers.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-8 text-center text-xs text-slate-400 font-medium">
                    No members matching your search query
                  </td>
                </tr>
              ) : (
                filteredMembers.map((m, index) => {
                  return (
                    <tr key={index} className="hover:bg-slate-50/30 transition-colors">
                      {/* Member Info */}
                      <td className="py-3.5 px-5 flex items-center gap-3">
                        <div
                          className="w-8 h-8 rounded-full flex items-center justify-center text-white text-xs font-black flex-shrink-0"
                          style={{ background: m.isMe ? 'var(--gradient-primary)' : m.color, boxShadow: m.isMe ? '0 2px 6px rgba(15,108,189,0.22)' : 'none' }}
                        >
                          {m.isMe ? m.username.slice(0, 2).toUpperCase() : m.name.charAt(0)}
                        </div>
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5">
                            <span className="text-[12.5px] font-bold text-slate-800">{m.name}</span>
                            {m.isMe && (
                              <span className="inline-flex items-center px-1.5 py-0.5 rounded text-[8px] font-black uppercase tracking-wider bg-indigo-50 border border-indigo-100 text-indigo-600">
                                ME
                              </span>
                            )}
                          </div>
                          <span className="text-[10px] text-slate-400 font-semibold block">{m.username}</span>
                        </div>
                      </td>
                      
                      {/* Tokens Consumed */}
                      <td className="py-3.5 px-5 text-right text-[12.5px] font-extrabold text-slate-800 font-mono">
                        {m.tokens.toLocaleString()}
                      </td>
                      
                      {/* Test Scripts Generated */}
                      <td className="py-3.5 px-5 text-right text-[12.5px] font-bold text-slate-500 font-mono">
                        {m.scripts.toLocaleString()}
                      </td>
                      
                      {/* Test Scripts Reviewed */}
                      <td className="py-3.5 px-5 text-right text-[12.5px] font-bold text-slate-500 font-mono">
                        {m.reviewed.toLocaleString()}
                      </td>

                      {/* Test Scripts Passed */}
                      <td className="py-3.5 px-5 text-right text-[12.5px] font-bold text-slate-500 font-mono">
                        {m.passed.toLocaleString()}
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>

      </div>

    </div>
  )
}
