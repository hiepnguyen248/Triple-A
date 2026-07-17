import { useState, useContext, useEffect } from 'react'
import {
  Bot, Eye, EyeOff, KeyRound, LogIn, ShieldAlert, User,
  UserPlus, Sparkles,
} from 'lucide-react'
import { login, register, getMe } from '../../utils/api.js'
import { ToastContext } from '../../App.jsx'

export default function Login({ onLoginSuccess }) {
  const [isLogin, setIsLogin] = useState(true)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [rememberUsername, setRememberUsername] = useState(
    () => localStorage.getItem('rememberUsername') === 'true',
  )
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const { showToast } = useContext(ToastContext)

  useEffect(() => {
    localStorage.removeItem('savedPassword')
    localStorage.removeItem('rememberMe')
    if (localStorage.getItem('rememberUsername') === 'true') {
      setUsername(localStorage.getItem('savedUsername') || '')
    }
  }, [])

  const handleTabChange = (loginMode) => {
    setIsLogin(loginMode)
    setError('')
    setPassword('')
    setConfirmPassword('')
    setShowPassword(false)
    setUsername(
      loginMode && localStorage.getItem('rememberUsername') === 'true'
        ? localStorage.getItem('savedUsername') || ''
        : '',
    )
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')

    const cleanUsername = username.trim()
    if (!cleanUsername || !password) {
      setError('Enter both username and password.')
      return
    }
    if (cleanUsername.length < 3) {
      setError('Username must contain at least 3 characters.')
      return
    }
    if (password.length < 6) {
      setError('Password must contain at least 6 characters.')
      return
    }
    if (!isLogin && password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }

    setLoading(true)
    try {
      if (!isLogin) {
        await register(cleanUsername, password)
      }

      const authData = await login(cleanUsername, password)
      localStorage.setItem('token', authData.access_token)

      if (rememberUsername) {
        localStorage.setItem('rememberUsername', 'true')
        localStorage.setItem('savedUsername', cleanUsername)
      } else {
        localStorage.setItem('rememberUsername', 'false')
        localStorage.removeItem('savedUsername')
      }

      const userData = await getMe()
      showToast(isLogin ? `Signed in as ${userData.username}` : 'Account created', 'success')
      onLoginSuccess(userData)
    } catch (err) {
      const message = err.message || 'Authentication failed'
      setError(message)
      showToast(message, 'error')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="fixed inset-0 z-50 overflow-y-auto" style={{ background: 'linear-gradient(135deg, #EEF4FF 0%, #E8F3FC 40%, #EDF5F0 100%)' }}>
      {/* Decorative blobs */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div style={{
          position: 'absolute', top: '-10%', left: '-10%',
          width: '50vw', height: '50vw', borderRadius: '50%',
          background: 'radial-gradient(circle, rgba(15,108,189,0.10) 0%, transparent 70%)',
          filter: 'blur(40px)',
        }} />
        <div style={{
          position: 'absolute', bottom: '-10%', right: '-5%',
          width: '40vw', height: '40vw', borderRadius: '50%',
          background: 'radial-gradient(circle, rgba(5,150,105,0.08) 0%, transparent 70%)',
          filter: 'blur(40px)',
        }} />
        <div style={{
          position: 'absolute', top: '40%', right: '15%',
          width: '25vw', height: '25vw', borderRadius: '50%',
          background: 'radial-gradient(circle, rgba(99,102,241,0.07) 0%, transparent 70%)',
          filter: 'blur(30px)',
        }} />
      </div>

      <div className="min-h-full flex items-center justify-center px-4 py-8">
        <div className="w-full max-w-[400px] animate-scale-in">

          {/* Logo hero */}
          <div className="text-center mb-7">
            <div className="relative inline-flex items-center justify-center mb-4">
              <div style={{
                position: 'absolute', inset: '-8px', borderRadius: '50%',
                background: 'radial-gradient(circle, rgba(15,108,189,0.18) 0%, transparent 70%)',
                animation: 'ringPulse 2.5s ease-out infinite',
              }} />
              <div className="w-16 h-16 rounded-2xl flex items-center justify-center shadow-lg animate-float"
                style={{ background: 'var(--gradient-primary)' }}>
                <Bot size={30} className="text-white" />
              </div>
            </div>
            <h1 className="text-2xl font-black text-slate-900 tracking-tight">Triple-A</h1>
            <p className="text-sm text-slate-500 mt-1">Robot Framework Automation</p>
          </div>

          {/* Card */}
          <section className="rounded-2xl overflow-hidden shadow-xl" style={{
            background: 'rgba(255,255,255,0.88)',
            backdropFilter: 'blur(20px)',
            border: '1px solid rgba(255,255,255,0.9)',
            boxShadow: '0 20px 48px rgba(15,23,42,0.12), 0 0 0 1px rgba(255,255,255,0.6) inset',
          }}>

            {/* Tab toggle */}
            <div className="px-6 pt-6 pb-2">
              <div className="relative grid grid-cols-2 p-1 rounded-xl" style={{ background: '#F1F4F9' }}>
                <div
                  className="absolute top-1 bottom-1 rounded-lg transition-all duration-250 shadow-sm"
                  style={{
                    background: '#fff',
                    width: 'calc(50% - 4px)',
                    left: isLogin ? '4px' : 'calc(50% + 0px)',
                    boxShadow: '0 1px 4px rgba(15,23,42,0.08)',
                    transition: 'left 0.22s cubic-bezier(0.4,0,0.2,1)',
                  }}
                />
                <button
                  type="button"
                  role="tab"
                  aria-selected={isLogin}
                  onClick={() => handleTabChange(true)}
                  className="relative z-10 flex items-center justify-center gap-2 py-2.5 text-sm font-semibold transition-colors"
                  style={{ color: isLogin ? '#0F172A' : '#64748B' }}
                >
                  <LogIn size={14} /> Sign in
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={!isLogin}
                  onClick={() => handleTabChange(false)}
                  className="relative z-10 flex items-center justify-center gap-2 py-2.5 text-sm font-semibold transition-colors"
                  style={{ color: !isLogin ? '#0F172A' : '#64748B' }}
                >
                  <UserPlus size={14} /> Register
                </button>
              </div>
            </div>

            <div className="px-6 pb-6 pt-4">
              {error && (
                <div role="alert" className="flex items-start gap-2.5 p-3 mb-4 rounded-xl animate-fade-in"
                  style={{ background: '#FEF2F2', border: '1px solid rgba(220,38,38,0.2)', color: '#991B1B' }}>
                  <ShieldAlert size={15} className="mt-0.5 flex-shrink-0" style={{ color: '#DC2626' }} />
                  <span style={{ fontSize: '13px' }}>{error}</span>
                </div>
              )}

              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <label htmlFor="username" className="block text-xs font-semibold text-slate-600 mb-1.5">Username</label>
                  <div className="relative">
                    <User size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: '#94A3B8' }} />
                    <input
                      id="username"
                      className="input-dark pl-9 py-2.5"
                      type="text"
                      autoComplete="username"
                      value={username}
                      onChange={(event) => setUsername(event.target.value)}
                      placeholder="Enter username"
                      disabled={loading}
                      autoFocus
                    />
                  </div>
                </div>

                <div>
                  <label htmlFor="password" className="block text-xs font-semibold text-slate-600 mb-1.5">Password</label>
                  <div className="relative">
                    <KeyRound size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: '#94A3B8' }} />
                    <input
                      id="password"
                      className="input-dark pl-9 pr-10 py-2.5"
                      type={showPassword ? 'text' : 'password'}
                      autoComplete={isLogin ? 'current-password' : 'new-password'}
                      value={password}
                      onChange={(event) => setPassword(event.target.value)}
                      placeholder="Minimum 6 characters"
                      disabled={loading}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(value => !value)}
                      className="absolute right-1.5 top-1/2 -translate-y-1/2 w-8 h-8 flex items-center justify-center rounded-lg transition-colors"
                      style={{ color: '#94A3B8' }}
                      onMouseEnter={e => e.currentTarget.style.color = '#475569'}
                      onMouseLeave={e => e.currentTarget.style.color = '#94A3B8'}
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                    >
                      {showPassword ? <EyeOff size={14} /> : <Eye size={14} />}
                    </button>
                  </div>
                </div>

                {!isLogin && (
                  <div className="animate-fade-in">
                    <label htmlFor="confirm-password" className="block text-xs font-semibold text-slate-600 mb-1.5">Confirm password</label>
                    <div className="relative">
                      <KeyRound size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: '#94A3B8' }} />
                      <input
                        id="confirm-password"
                        className="input-dark pl-9 py-2.5"
                        type={showPassword ? 'text' : 'password'}
                        autoComplete="new-password"
                        value={confirmPassword}
                        onChange={(event) => setConfirmPassword(event.target.value)}
                        placeholder="Repeat password"
                        disabled={loading}
                      />
                    </div>
                  </div>
                )}

                {isLogin && (
                  <label className="inline-flex items-center gap-2 text-xs text-slate-500 cursor-pointer select-none">
                    <input
                      type="checkbox"
                      checked={rememberUsername}
                      onChange={(event) => setRememberUsername(event.target.checked)}
                      className="w-4 h-4 rounded border-slate-300 text-[#0f6cbd] focus:ring-[#0f6cbd]"
                    />
                    Remember username
                  </label>
                )}

                <button
                  type="submit"
                  disabled={loading}
                  className="btn-primary w-full py-3 mt-2 rounded-xl text-sm"
                  style={{ boxShadow: '0 4px 14px rgba(15,108,189,0.32)' }}
                >
                  {loading
                    ? <span className="w-4 h-4 border-2 border-white/60 border-t-white rounded-full animate-spin" />
                    : isLogin ? <LogIn size={16} /> : <UserPlus size={16} />}
                  {loading ? 'Please wait...' : isLogin ? 'Sign in' : 'Create account'}
                </button>
              </form>
            </div>

            <footer className="px-6 py-3 text-center"
              style={{ borderTop: '1px solid rgba(226,232,240,0.6)' }}>
              <div className="flex items-center justify-center gap-2 flex-wrap">
                {['Codebeamer', 'Robot Framework', 'Jenkins'].map(tech => (
                  <span key={tech} className="inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-full"
                    style={{ background: 'rgba(15,108,189,0.07)', color: '#64748B', border: '1px solid rgba(15,108,189,0.12)' }}>
                    {tech}
                  </span>
                ))}
              </div>
            </footer>
          </section>

          <p className="text-center text-[11px] text-slate-400 mt-5 flex items-center justify-center gap-1">
            <Sparkles size={10} /> Powered by Ollama + RAG
          </p>
        </div>
      </div>
    </main>
  )
}
