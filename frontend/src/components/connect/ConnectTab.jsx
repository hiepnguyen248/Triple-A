/**
 * Role-aware administration for shared integrations and runtime settings.
 */
import { useContext, useEffect, useState } from 'react'
import {
  ArrowLeft, CheckCircle2, ChevronRight, Cpu, Folder, FolderOpen,
  Key, Link2, Loader2, RefreshCw, Save, SearchCode, Server,
  ShieldCheck, Users, X, XCircle, Settings2, Wifi, WifiOff, User,
} from 'lucide-react'
import { AppContext, ToastContext } from '../../App.jsx'
import {
  browseDirectory,
  checkExaCodeConnection,
  checkOllamaConnection,
  checkExacodeConnection,
  codebeamerConnect,
  codebeamerDisconnect,
  codebeamerStatus,
  getAdminUsers,
  getRuntimeConfig,
  jenkinsConnect,
  jenkinsDisconnect,
  jenkinsStatus,
  updateAdminUserRole,
  updateRuntimeConfig,
} from '../../utils/api.js'

const EMPTY_RUNTIME = {
  llm_provider: 'ollama',
  ollama_base_url: 'http://localhost:11434',
  ollama_model: 'qwen3.5:4b',
  ollama_embedding_model: 'nomic-embed-text',
  exacode_base_url: 'http://exacode-chat.lge.com/v1',
  exacode_model: 'Chat-EXACODE-A',
  exacode_api_key_configured: false,
  exa_code_base_url: 'https://api.exa.ai',
  exa_api_key_configured: false,
  codebeamer_base_url: '',
  codebeamer_username: '',
  codebeamer_password_configured: false,
  jenkins_base_url: '',
  jenkins_username: '',
  jenkins_api_token_configured: false,
}

const ROLE_STYLES = {
  super_admin: { label: 'Super Admin', color: '#0F6CBD', bg: 'rgba(15,108,189,0.1)' },
  admin: { label: 'Admin', color: '#059669', bg: 'rgba(5,150,105,0.1)' },
  member: { label: 'Member', color: '#64748B', bg: 'rgba(100,116,139,0.1)' },
}

export default function ConnectTab() {
  const {
    currentUser,
    cbConnected,
    setCbConnected,
    jkConnected,
    setJkConnected,
    outputDir,
    setOutputDir,
    setModel,
  } = useContext(AppContext)
  const { showToast } = useContext(ToastContext)
  const isAdmin = currentUser?.role === 'admin' || currentUser?.role === 'super_admin'
  const isSuperAdmin = currentUser?.role === 'super_admin'

  const [loadingPage, setLoadingPage] = useState(true)
  const [checkingConnections, setCheckingConnections] = useState(false)
  const [showBrowser, setShowBrowser] = useState(false)
  const [runtime, setRuntime] = useState(EMPTY_RUNTIME)
  const [exacodeApiKey, setExacodeApiKey] = useState('')
  const [exaApiKey, setExaApiKey] = useState('')
  const [savingRuntime, setSavingRuntime] = useState(false)
  const [users, setUsers] = useState([])
  const [roleUpdating, setRoleUpdating] = useState('')

  const [cbPass, setCbPass] = useState('')
  const [jkToken, setJkToken] = useState('')

  useEffect(() => {
    let active = true
    async function loadPage() {
      try {
        const requests = [getRuntimeConfig(), codebeamerStatus(), jenkinsStatus()]
        if (isSuperAdmin) requests.push(getAdminUsers())
        const results = await Promise.all(requests)
        if (!active) return
        setRuntime({ ...EMPTY_RUNTIME, ...results[0] })
        setModel(results[0].llm_provider === 'exacode' ? results[0].exacode_model : results[0].ollama_model || 'qwen3.5:4b')
        setCbConnected(Boolean(results[1].connected))
        setJkConnected(Boolean(results[2].connected))
        if (isSuperAdmin) setUsers(results[3].users || [])
      } catch (error) {
        if (active) showToast(error.message, 'error')
      } finally {
        if (active) setLoadingPage(false)
      }
    }
    loadPage()
    return () => { active = false }
  }, [isSuperAdmin, setCbConnected, setJkConnected, setModel, showToast])

  async function testAllConnections(config = runtime) {
    setCheckingConnections(true)
    
    // We will test all 4 configurations
    const cbPromise = codebeamerStatus()
    const jkPromise = jenkinsStatus()
    const ollamaPromise = checkOllamaConnection()
    const exacodePromise = (config.exacode_api_key_configured || exacodeApiKey.trim())
      ? checkExacodeConnection()
      : Promise.resolve({ success: true, skip: true })

    try {
      const [cbRes, jkRes, ollamaRes, exacodeRes] = await Promise.allSettled([
        cbPromise,
        jkPromise,
        ollamaPromise,
        exacodePromise
      ])
      
      const cbConn = cbRes.status === 'fulfilled' && cbRes.value.connected
      const jkConn = jkRes.status === 'fulfilled' && jkRes.value.connected
      setCbConnected(cbConn)
      setJkConnected(jkConn)
      
      const cbStatus = cbConn ? '✓ Codebeamer Connected' : '✗ Codebeamer Connection Failed'
      const jkStatus = jkConn ? '✓ Jenkins Connected' : '✗ Jenkins Connection Failed'
      
      let ollamaStatus = '✗ Ollama Connection Failed'
      if (ollamaRes.status === 'fulfilled') {
        ollamaStatus = `✓ Ollama Connected (${ollamaRes.value.latency_ms}ms)`
      } else if (ollamaRes.reason) {
        ollamaStatus = `✗ Ollama: ${ollamaRes.reason.message || 'Unavailable'}`
      }

      let exacodeStatus = '✗ EXACODE Connection Failed'
      if (config.exacode_api_key_configured || exacodeApiKey.trim()) {
        if (exacodeRes.status === 'fulfilled') {
          if (!exacodeRes.value.skip) {
            exacodeStatus = `✓ EXACODE Connected (${exacodeRes.value.latency_ms}ms)`
          } else {
            exacodeStatus = '✓ EXACODE Configured'
          }
        } else if (exacodeRes.reason) {
          exacodeStatus = `✗ EXACODE: ${exacodeRes.reason.message || 'Unavailable'}`
        }
      }
      
      const isExacodeOk = exacodeRes.status === 'fulfilled' && !exacodeRes.value?.skip
      
      showToast(
        <div className="space-y-1 text-xs">
          <p className="font-bold border-b border-slate-100 pb-1 mb-1.5 text-slate-800">Connection Test Results:</p>
          <p className={cbConn ? "text-emerald-600 font-semibold" : "text-rose-600 font-semibold"}>{cbStatus}</p>
          <p className={jkConn ? "text-emerald-600 font-semibold" : "text-rose-600 font-semibold"}>{jkStatus}</p>
          <p className={ollamaRes.status === 'fulfilled' ? "text-emerald-600 font-semibold" : "text-rose-600 font-semibold"}>{ollamaStatus}</p>
          <p className={isExacodeOk ? "text-emerald-600 font-semibold" : "text-rose-600 font-semibold"}>{exacodeStatus}</p>
        </div>,
        'info'
      )
    } catch (e) {
      showToast('Error testing connections: ' + e.message, 'error')
    } finally {
      setCheckingConnections(false)
    }
  }

  async function handleSaveConfig(event) {
    if (event) event.preventDefault()
    setSavingRuntime(true)
    try {
      const payload = {
        llm_provider: runtime.llm_provider || 'ollama',
        ollama_base_url: runtime.ollama_base_url,
        ollama_model: runtime.ollama_model,
        ollama_embedding_model: runtime.ollama_embedding_model,
        exacode_base_url: runtime.exacode_base_url,
        exacode_model: runtime.exacode_model,
        exa_code_base_url: runtime.exa_code_base_url,
        codebeamer_base_url: runtime.codebeamer_base_url,
        codebeamer_username: runtime.codebeamer_username,
        jenkins_base_url: runtime.jenkins_base_url,
        jenkins_username: runtime.jenkins_username,
      }
      if (exacodeApiKey.trim()) payload.exacode_api_key = exacodeApiKey.trim()
      if (exaApiKey.trim()) payload.exa_api_key = exaApiKey.trim()
      if (cbPass.trim()) payload.codebeamer_password = cbPass.trim()
      if (jkToken.trim()) payload.jenkins_api_token = jkToken.trim()

      const updated = await updateRuntimeConfig(payload)
      setRuntime({ ...EMPTY_RUNTIME, ...updated })
      setModel(updated.llm_provider === 'exacode' ? updated.exacode_model : updated.ollama_model)
      setExacodeApiKey('')
      setExaApiKey('')
      setCbPass('')
      setJkToken('')
      
      showToast('All configuration settings saved', 'success')
      
      // Auto trigger verification check
      await testAllConnections(updated)
    } catch (error) {
      showToast(error.message, 'error')
    } finally {
      setSavingRuntime(false)
    }
  }

  async function handleRoleChange(userId, role) {
    setRoleUpdating(userId)
    try {
      const result = await updateAdminUserRole(userId, role)
      setUsers(previous => previous.map(user => user.id === userId ? result.user : user))
      showToast(`${result.user.username} is now ${role}`, 'success')
    } catch (error) {
      showToast(error.message, 'error')
    } finally {
      setRoleUpdating('')
    }
  }

  function updateOutputDir(value) {
    setOutputDir(value)
    localStorage.setItem('output_dir', value)
  }

  if (loadingPage) {
    return (
      <div className="h-full flex items-center justify-center" style={{ background: 'var(--color-surface-2)' }}>
        <div className="flex flex-col items-center gap-3">
          <Loader2 size={28} className="animate-spin" style={{ color: 'var(--color-accent)' }} />
          <p className="text-[13px] text-slate-400">Loading configuration...</p>
        </div>
      </div>
    )
  }

  return (
    <div className="h-full overflow-y-auto" style={{ background: 'var(--color-surface-2)' }}>
      {showBrowser && (
        <FolderBrowser currentPath={outputDir || '.'} onSelect={updateOutputDir} onClose={() => setShowBrowser(false)} />
      )}

      <div className="max-w-5xl mx-auto px-5 py-6 space-y-5">
        {/* Page header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0"
              style={{ background: 'var(--gradient-primary)', boxShadow: '0 3px 10px rgba(15,108,189,0.28)' }}>
              <Settings2 size={18} className="text-white" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">Administration</h2>
              <p className="text-[12px] text-slate-400 mt-px">
                {isAdmin ? 'Integrations, AI providers, storage, and active services configuration' : 'Read-only system configuration'}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 flex-shrink-0">
            <span className="inline-flex items-center gap-1.5 text-[11px] font-bold px-2.5 py-1 rounded-full"
              style={{ background: isAdmin ? 'rgba(5,150,105,0.1)' : 'rgba(100,116,139,0.1)', color: isAdmin ? '#059669' : '#64748B' }}>
              <ShieldCheck size={12} />
              {isAdmin ? 'Admin' : 'Member'}
            </span>
            <button type="button" onClick={() => testAllConnections()} disabled={checkingConnections} className="btn-ghost text-xs">
              <RefreshCw size={13} className={checkingConnections ? 'animate-spin' : ''} />
              Test Connections
            </button>
          </div>
        </div>

        {/* Integration cards */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <IntegrationCard title="Codebeamer ALM" icon={Server} connected={cbConnected} accentColor="#0F6CBD">
            {isAdmin ? (
              <div className="space-y-3">
                <Field label="Server URL"><IconInput icon={Link2} type="url" value={runtime.codebeamer_base_url || ''} onChange={value => setRuntime(prev => ({ ...prev, codebeamer_base_url: value }))} placeholder="https://codebeamer.example.com" /></Field>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <Field label="Username"><IconInput icon={User} type="text" value={runtime.codebeamer_username || ''} onChange={value => setRuntime(prev => ({ ...prev, codebeamer_username: value }))} placeholder="Username" /></Field>
                  <Field label={`Password${runtime.codebeamer_password_configured ? ' (configured ✓)' : ''}`}><IconInput icon={Key} type="password" value={cbPass} onChange={setCbPass} placeholder={runtime.codebeamer_password_configured ? 'Leave blank to keep current' : 'Enter Password'} /></Field>
                </div>
              </div>
            ) : <ReadOnlyNotice text="Connection credentials are managed by the admin." />}
          </IntegrationCard>

          <IntegrationCard title="Jenkins CI" icon={Server} connected={jkConnected} accentColor="#059669">
            {isAdmin ? (
              <div className="space-y-3">
                <Field label="Jenkins URL"><IconInput icon={Link2} type="url" value={runtime.jenkins_base_url || ''} onChange={value => setRuntime(prev => ({ ...prev, jenkins_base_url: value }))} placeholder="http://jenkins.example.com:8080" /></Field>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <Field label="Username"><IconInput icon={User} type="text" value={runtime.jenkins_username || ''} onChange={value => setRuntime(prev => ({ ...prev, jenkins_username: value }))} placeholder="Username" /></Field>
                  <Field label={`API token${runtime.jenkins_api_token_configured ? ' (configured ✓)' : ''}`}><IconInput icon={Key} type="password" value={jkToken} onChange={setJkToken} placeholder={runtime.jenkins_api_token_configured ? 'Leave blank to keep current' : 'Enter API token'} /></Field>
                </div>
              </div>
            ) : <ReadOnlyNotice text="Connection credentials are managed by the admin." />}
          </IntegrationCard>
        </div>

        {/* AI Providers */}
        <ConfigSection icon={Cpu} title="LLM Provider" subtitle="Configure generative LLM provider and context API" iconColor="#6366F1">
          <div className="space-y-4">
            {/* Provider selection tabs */}
            <div>
              <label className="text-[11px] font-bold text-slate-400 uppercase tracking-wider block mb-2">Provider</label>
              <div className="flex bg-slate-100 p-1 rounded-xl w-full max-w-md">
                <button
                  type="button"
                  disabled={!isAdmin}
                  onClick={() => setRuntime(prev => ({ ...prev, llm_provider: 'exacode' }))}
                  className={`flex-1 py-2 px-3 rounded-lg text-xs font-semibold transition-all ${
                    (runtime.llm_provider || 'ollama') === 'exacode'
                      ? 'bg-white text-[#0F6CBD] shadow-sm'
                      : 'text-slate-500 hover:text-slate-800'
                  }`}
                >
                  LGE EXACODE
                </button>
                <button
                  type="button"
                  disabled={!isAdmin}
                  onClick={() => setRuntime(prev => ({ ...prev, llm_provider: 'ollama' }))}
                  className={`flex-1 py-2 px-3 rounded-lg text-xs font-semibold transition-all ${
                    (runtime.llm_provider || 'ollama') === 'ollama'
                      ? 'bg-white text-[#0F6CBD] shadow-sm'
                      : 'text-slate-500 hover:text-slate-800'
                  }`}
                >
                  Ollama (Local)
                </button>
              </div>
            </div>

            {/* Provider fields */}
            {(runtime.llm_provider || 'ollama') === 'exacode' ? (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                <Field label="Base URL">
                  <IconInput
                    icon={Link2}
                    value={runtime.exacode_base_url || ''}
                    onChange={value => setRuntime(prev => ({ ...prev, exacode_base_url: value }))}
                    placeholder="http://exacode-chat.lge.com/v1"
                    readOnly={!isAdmin}
                  />
                </Field>
                <Field label={`API Key${runtime.exacode_api_key_configured ? ' (configured ✓)' : ''}`}>
                  <IconInput
                    icon={Key}
                    type="password"
                    value={exacodeApiKey}
                    onChange={setExacodeApiKey}
                    placeholder={runtime.exacode_api_key_configured ? 'Leave blank to keep current' : 'Enter your EXACODE API key'}
                    readOnly={!isAdmin}
                  />
                </Field>
                <Field label="Available Model" className="md:col-span-2">
                  <IconInput
                    icon={Cpu}
                    value={runtime.exacode_model || ''}
                    onChange={value => setRuntime(prev => ({ ...prev, exacode_model: value }))}
                    placeholder="Chat-EXACODE-A"
                    readOnly={!isAdmin}
                  />
                </Field>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                <Field label="Ollama base URL">
                  <IconInput
                    icon={Link2}
                    value={runtime.ollama_base_url || ''}
                    onChange={value => setRuntime(prev => ({ ...prev, ollama_base_url: value }))}
                    readOnly={!isAdmin}
                  />
                </Field>
                <Field label="Generation model">
                  <IconInput
                    icon={Cpu}
                    value={runtime.ollama_model || ''}
                    onChange={value => setRuntime(prev => ({ ...prev, ollama_model: value }))}
                    readOnly={!isAdmin}
                  />
                </Field>
                <Field label="Embedding model" className="md:col-span-2">
                  <IconInput
                    icon={Cpu}
                    value={runtime.ollama_embedding_model || ''}
                    onChange={value => setRuntime(prev => ({ ...prev, ollama_embedding_model: value }))}
                    readOnly={!isAdmin}
                  />
                </Field>
              </div>
            )}
          </div>
        </ConfigSection>

        {/* Output folder */}
        <ConfigSection icon={FolderOpen} title="Output Folder" subtitle="Destination for generated Robot scripts" iconColor="#D97706">
          <div className="flex flex-col sm:flex-row gap-2">
            <input
              className="input-dark font-mono text-sm py-2 px-3 flex-1"
              value={outputDir}
              onChange={event => updateOutputDir(event.target.value)}
              placeholder="./data/robot_scripts"
            />
            <button type="button" onClick={() => setShowBrowser(true)} className="btn-ghost flex-shrink-0">
              <FolderOpen size={14} /> Browse
            </button>
          </div>
        </ConfigSection>

        {/* Save button */}
        {isAdmin && (
          <div className="flex justify-end pt-2">
            <button type="button" onClick={handleSaveConfig} disabled={savingRuntime} className="btn-primary px-8 py-2.5 shadow-lg">
              {savingRuntime ? <Loader2 size={15} className="animate-spin" /> : <Save size={15} />}
              Save Configuration
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

/* ─── Sub-components ─────────────────────────────────────── */

function IntegrationCard({ title, icon: Icon, connected, accentColor, children }) {
  return (
    <div className="rounded-2xl overflow-hidden transition-all duration-200"
      style={{
        background: '#fff',
        border: `1px solid ${connected ? accentColor + '20' : 'var(--color-border)'}`,
        boxShadow: connected ? `0 4px 20px ${accentColor}0a` : 'var(--shadow-sm)',
      }}>
      <div className="px-5 py-4 flex items-center"
        style={{ borderBottom: '1px solid var(--color-border)', background: 'var(--color-surface-2)' }}>
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg flex items-center justify-center"
            style={{ background: `${accentColor}10`, border: `1px solid ${accentColor}20` }}>
            <Icon size={15} style={{ color: accentColor }} />
          </div>
          <h3 className="text-[13.5px] font-bold text-slate-800">{title}</h3>
        </div>
      </div>
      <div className="p-5">{children}</div>
    </div>
  )
}

function ConnectedActions({ onDisconnect }) {
  return (
    <div className="flex items-center justify-between gap-3 min-h-[72px]">
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl flex items-center justify-center"
          style={{ background: 'rgba(5,150,105,0.1)' }}>
          <CheckCircle2 size={20} style={{ color: '#059669' }} />
        </div>
        <div>
          <p className="text-[13px] font-semibold text-slate-800">Connection active</p>
          <p className="text-[11px] text-slate-400">Successfully authenticated</p>
        </div>
      </div>
      <button type="button" onClick={onDisconnect} className="btn-danger flex-shrink-0">
        <XCircle size={14} /> Disconnect
      </button>
    </div>
  )
}

function ReadOnlyNotice({ text }) {
  return (
    <div className="min-h-[72px] flex items-center gap-3 px-4 py-3 rounded-xl"
      style={{ background: 'var(--color-surface-2)', border: '1px solid var(--color-border)' }}>
      <ShieldCheck size={16} style={{ color: '#94A3B8' }} className="flex-shrink-0" />
      <p className="text-[12.5px] text-slate-500">{text}</p>
    </div>
  )
}

function ConfigSection({ icon: Icon, title, subtitle, iconColor = '#0F6CBD', children }) {
  return (
    <div className="rounded-2xl overflow-hidden"
      style={{ background: '#fff', border: '1px solid var(--color-border)', boxShadow: 'var(--shadow-sm)' }}>
      <div className="px-5 py-4 flex items-center gap-3"
        style={{ borderBottom: '1px solid var(--color-border)', background: 'var(--color-surface-2)' }}>
        <div className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0"
          style={{ background: `${iconColor}12`, border: `1px solid ${iconColor}24` }}>
          <Icon size={15} style={{ color: iconColor }} />
        </div>
        <div>
          <h3 className="text-[13px] font-bold text-slate-800">{title}</h3>
          <p className="text-[11px] text-slate-400">{subtitle}</p>
        </div>
      </div>
      <div className="p-5">{children}</div>
    </div>
  )
}

function Field({ label, children, className = '' }) {
  return (
    <label className={`block ${className}`}>
      <span className="block text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1.5">{label}</span>
      {children}
    </label>
  )
}

function TextInput({ value, onChange, readOnly = false, required = false }) {
  return (
    <input
      className="input-dark text-sm py-2 px-3"
      value={value}
      onChange={event => onChange?.(event.target.value)}
      readOnly={readOnly}
      required={required}
    />
  )
}

function IconInput({ icon: Icon, value, onChange, type = 'text', placeholder = '', readOnly = false, required = false }) {
  return (
    <div className="relative">
      <Icon size={14} className="absolute left-3.5 top-1/2 -translate-y-1/2" style={{ color: '#94A3B8' }} />
      <input
        className="input-dark text-sm pl-10 pr-3 py-2"
        type={type}
        value={value}
        onChange={event => onChange?.(event.target.value)}
        placeholder={placeholder}
        readOnly={readOnly}
        required={required}
      />
    </div>
  )
}

function FolderBrowser({ currentPath, onSelect, onClose }) {
  const [path, setPath] = useState(currentPath || '.')
  const [entries, setEntries] = useState([])
  const [parent, setParent] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function navigate(target) {
    setLoading(true)
    setError('')
    try {
      const data = await browseDirectory(target)
      setPath(data.current)
      setParent(data.parent)
      setEntries(data.entries || [])
    } catch (navigationError) {
      setError(navigationError.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { navigate(currentPath || '.') }, [])

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 animate-fade-in"
      style={{ background: 'rgba(15,23,42,0.5)', backdropFilter: 'blur(6px)' }}>
      <div className="w-full max-w-lg bg-white rounded-2xl shadow-2xl flex flex-col animate-scale-in overflow-hidden"
        style={{ maxHeight: '75vh', border: '1px solid var(--color-border)' }}>
        {/* Header */}
        <div className="px-5 py-4 flex items-center justify-between flex-shrink-0"
          style={{ borderBottom: '1px solid var(--color-border)', background: 'var(--color-surface-2)' }}>
          <div className="flex items-center gap-2.5">
            <FolderOpen size={16} style={{ color: '#D97706' }} />
            <h3 className="text-[13px] font-bold text-slate-800">Select output folder</h3>
          </div>
          <button type="button" onClick={onClose}
            className="w-7 h-7 flex items-center justify-center rounded-lg transition-colors"
            style={{ color: '#94A3B8' }}
            onMouseEnter={e => { e.currentTarget.style.color = '#0F172A'; e.currentTarget.style.background = 'rgba(15,23,42,0.06)' }}
            onMouseLeave={e => { e.currentTarget.style.color = '#94A3B8'; e.currentTarget.style.background = 'transparent' }}
            aria-label="Close folder browser"
          >
            <X size={14} />
          </button>
        </div>

        {/* Path bar */}
        <div className="px-5 py-2 flex-shrink-0" style={{ borderBottom: '1px solid var(--color-border)' }}>
          <p className="text-[11px] font-mono text-slate-500 truncate">{path}</p>
        </div>

        {/* File list */}
        <div className="flex-1 overflow-y-auto p-3 min-h-48 space-y-0.5">
          {parent && (
            <button type="button" onClick={() => navigate(parent)} className="tree-item w-full">
              <ArrowLeft size={13} />
              <span className="text-xs text-slate-500">..</span>
            </button>
          )}
          {loading && (
            <div className="py-8 flex justify-center">
              <Loader2 size={20} className="animate-spin" style={{ color: 'var(--color-accent)' }} />
            </div>
          )}
          {!loading && entries.map(entry => (
            <button type="button" key={entry.path} onClick={() => navigate(entry.path)} className="tree-item w-full">
              <Folder size={14} style={{ color: '#F59E0B' }} />
              <span className="text-xs flex-1 text-left truncate font-medium">{entry.name}</span>
              <ChevronRight size={12} style={{ color: '#CBD5E1' }} />
            </button>
          ))}
          {!loading && entries.length === 0 && !error && (
            <p className="text-[12px] text-slate-400 text-center py-6">Empty folder</p>
          )}
          {error && <p className="text-[12px] text-red-500 p-2">{error}</p>}
        </div>

        {/* Footer */}
        <div className="p-4 flex justify-end gap-2 flex-shrink-0"
          style={{ borderTop: '1px solid var(--color-border)', background: 'var(--color-surface-2)' }}>
          <button type="button" onClick={onClose} className="btn-ghost">Cancel</button>
          <button type="button" onClick={() => { onSelect(path); onClose() }} className="btn-primary">
            <CheckCircle2 size={14} /> Select this folder
          </button>
        </div>
      </div>
    </div>
  )
}
