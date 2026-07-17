/**
 * RunnerTab.jsx — Jenkins job management, build triggering, and console log streaming.
 */
import { useState, useContext, useRef, useEffect } from 'react'
import {
  Play, RefreshCw, Loader2, CheckCircle2, XCircle, PlugZap,
  Clock, Terminal, ListChecks, ChevronDown, ChevronUp, Zap, Settings,
} from 'lucide-react'
import { AppContext, ToastContext } from '../../App.jsx'
import { getJenkinsJobs, triggerBuild, streamJenkinsLog } from '../../utils/api.js'

function ResultBadge({ result }) {
  if (!result) return <span className="badge-neutral">Pending</span>
  const map = {
    SUCCESS: 'badge-success', FAILURE: 'badge-error', UNSTABLE: 'badge-warning',
    ABORTED: 'badge-neutral', RUNNING: 'badge-info',
  }
  return <span className={map[result] || 'badge-neutral'}>{result}</span>
}

function JobStatusIndicator({ status }) {
  const colors = {
    SUCCESS: '#22C55E',
    FAILED: '#EF4444',
    RUNNING: '#F59E0B',
    UNKNOWN: '#64748B',
  }
  const color = colors[status] || colors.UNKNOWN
  const isRunning = status === 'RUNNING'

  return (
    <span className="relative flex-shrink-0" style={{ width: 8, height: 8 }}>
      <span style={{
        display: 'block', width: 8, height: 8,
        borderRadius: '50%', background: color,
      }} />
      {isRunning && (
        <span style={{
          position: 'absolute', inset: '-3px', borderRadius: '50%',
          background: color, opacity: 0.35,
          animation: 'ringPulse 1.4s ease-out infinite',
        }} />
      )}
    </span>
  )
}

export default function RunnerTab() {
  const { jkConnected, setActiveTab } = useContext(AppContext)
  const { showToast } = useContext(ToastContext)

  const [jobs, setJobs] = useState([])
  const [loadingJobs, setLoadingJobs] = useState(false)
  const [activeJob, setActiveJob] = useState(null)
  const [buildNumber, setBuildNumber] = useState('')
  const [running, setRunning] = useState(false)
  const [logs, setLogs] = useState([])
  const [buildResult, setBuildResult] = useState(null)
  const [streaming, setStreaming] = useState(false)
  const [showLogs, setShowLogs] = useState(true)
  const terminalRef = useRef(null)

  useEffect(() => {
    if (terminalRef.current && showLogs) {
      terminalRef.current.scrollTop = terminalRef.current.scrollHeight
    }
  }, [logs, showLogs])

  async function loadJobs() {
    setLoadingJobs(true)
    try {
      const data = await getJenkinsJobs()
      setJobs(data.jobs || [])
    } catch (e) {
      showToast(e.message, 'error')
    } finally {
      setLoadingJobs(false)
    }
  }

  async function handleTrigger() {
    if (!activeJob) { showToast('Select a Jenkins job', 'error'); return }
    setRunning(true)
    setLogs([])
    setBuildResult(null)

    try {
      const result = await triggerBuild({ jobName: activeJob.name })
      if (!result.success) throw new Error(result.error || 'Trigger failed')

      const bNum = result.build_number
      if (bNum) {
        setBuildNumber(bNum)
        showToast(`Build #${bNum} triggered for ${activeJob.name}`, 'success')
        await streamLog(activeJob.name, bNum)
      } else {
        showToast('Build triggered (number not yet available). Check Jenkins.', 'info')
      }
    } catch (e) {
      showToast(e.message, 'error')
    } finally {
      setRunning(false)
    }
  }

  async function handleStreamExisting() {
    if (!activeJob || !buildNumber) {
      showToast('Select job and enter build number', 'error'); return
    }
    setLogs([])
    setBuildResult(null)
    await streamLog(activeJob.name, Number(buildNumber))
  }

  async function streamLog(jobName, bNum) {
    setStreaming(true)
    try {
      await streamJenkinsLog({ jobName, buildNumber: bNum }, (event) => {
        if (event.type === 'log') {
          setLogs(prev => [...prev, event.line])
        } else if (event.type === 'complete') {
          setBuildResult(event.result)
          showToast(`Build #${bNum} ${event.result}`, event.result === 'SUCCESS' ? 'success' : 'error')
        } else if (event.type === 'error') {
          showToast(event.message, 'error')
        }
      })
    } catch (e) {
      showToast(e.message, 'error')
    } finally {
      setStreaming(false)
    }
  }

  function getJobStatus(job) {
    return job.last_build?.result || (job.color?.includes('anime') ? 'RUNNING' : 'UNKNOWN')
  }

  if (!jkConnected) {
    return (
      <div className="h-full flex items-center justify-center p-5" style={{ background: 'var(--color-surface-2)' }}>
        <div className="w-full max-w-sm text-center rounded-2xl overflow-hidden" style={{
          background: '#fff',
          border: '1px solid var(--color-border)',
          boxShadow: 'var(--shadow-lg)',
        }}>
          <div className="px-8 pt-10 pb-8">
            <div className="w-14 h-14 rounded-2xl flex items-center justify-center mx-auto mb-5"
              style={{ background: 'var(--gradient-primary)', boxShadow: '0 4px 16px rgba(15,108,189,0.30)' }}>
              <PlugZap size={24} className="text-white" />
            </div>
            <h2 className="text-base font-bold text-slate-900 mb-2">Jenkins Not Connected</h2>
            <p className="text-[13px] text-slate-500 mb-6 leading-relaxed">
              A connection is required to load jobs, trigger builds, and stream console output.
            </p>
            <button className="btn-primary w-full" onClick={() => setActiveTab('config')}>
              <Settings size={14} /> Open Configuration
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="h-full flex flex-col lg:flex-row overflow-y-auto lg:overflow-hidden">

      {/* Left: Job list */}
      <div className="flex flex-col border-b lg:border-b-0 lg:border-r w-full lg:w-64 lg:min-w-52 max-h-72 lg:max-h-none flex-shrink-0"
        style={{ background: '#fff', borderColor: 'var(--color-border)' }}>
        <div className="px-4 py-3 flex items-center justify-between flex-shrink-0"
          style={{ borderBottom: '1px solid var(--color-border)' }}>
          <div className="flex items-center gap-2">
            <ListChecks size={14} style={{ color: '#059669' }} />
            <h2 className="text-[13px] font-bold text-slate-800">Jenkins Jobs</h2>
            {jobs.length > 0 && (
              <span className="badge-neutral text-[10px] px-1.5">{jobs.length}</span>
            )}
          </div>
          <button
            type="button"
            onClick={loadJobs}
            disabled={loadingJobs}
            className="w-7 h-7 rounded-lg flex items-center justify-center transition-all"
            style={{ color: '#94A3B8' }}
            onMouseEnter={e => { e.currentTarget.style.color = 'var(--color-accent)'; e.currentTarget.style.background = 'var(--color-accent-light)' }}
            onMouseLeave={e => { e.currentTarget.style.color = '#94A3B8'; e.currentTarget.style.background = 'transparent' }}
            aria-label="Refresh Jenkins jobs"
            title="Refresh Jenkins jobs"
          >
            {loadingJobs ? <Loader2 size={13} className="animate-spin" /> : <RefreshCw size={13} />}
          </button>
        </div>

        {jobs.length === 0 ? (
          <div className="flex-1 flex flex-col items-center justify-center p-4 gap-3">
            <div className="w-10 h-10 rounded-xl flex items-center justify-center"
              style={{ background: 'rgba(5,150,105,0.08)' }}>
              <ListChecks size={20} style={{ color: '#059669' }} />
            </div>
            <button onClick={loadJobs} className="btn-primary text-xs">
              <RefreshCw size={12} /> Load Jobs
            </button>
          </div>
        ) : (
          <div className="flex-1 overflow-y-auto p-2 space-y-0.5">
            {jobs.map(job => {
              const status = getJobStatus(job)
              const isSelected = activeJob?.name === job.name
              return (
                <button key={job.name}
                  onClick={() => { setActiveJob(job); setBuildResult(null); setLogs([]) }}
                  className={`tree-item w-full text-left ${isSelected ? 'selected' : ''}`}
                >
                  <JobStatusIndicator status={status} />
                  <div className="flex-1 min-w-0">
                    <p className="text-[12.5px] font-semibold truncate">{job.name}</p>
                    {job.last_build && (
                      <p className="text-[10px] text-muted">#{job.last_build.number} · {job.last_build.result || 'RUNNING'}</p>
                    )}
                  </div>
                </button>
              )
            })}
          </div>
        )}
      </div>

      {/* Right: Build controls + console */}
      <div className="flex-1 flex flex-col min-w-0 min-h-[460px] lg:min-h-0" style={{ background: 'var(--color-surface-2)' }}>

        {/* Controls */}
        <div className="px-4 py-3 flex-shrink-0" style={{ background: '#fff', borderBottom: '1px solid var(--color-border)' }}>
          {!activeJob ? (
            <div className="flex items-center gap-2 text-[13px] text-slate-400">
              <Zap size={14} />
              Select a job from the list to get started
            </div>
          ) : (
            <div className="flex items-center gap-3 flex-wrap">
              <div className="flex-1 min-w-[140px]">
                <p className="text-[10px] text-muted uppercase font-bold tracking-wide mb-0.5">Selected Job</p>
                <p className="text-[13.5px] font-bold text-slate-900">{activeJob.name}</p>
              </div>

              <button
                onClick={handleTrigger}
                disabled={running || streaming}
                className="btn-success flex-shrink-0"
              >
                {running ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />}
                {running ? 'Triggering...' : 'Trigger Build'}
              </button>

              <div className="flex items-center gap-2">
                <input
                  className="input-dark w-24 text-xs font-mono py-1.5"
                  type="number"
                  placeholder="Build #"
                  value={buildNumber}
                  onChange={e => setBuildNumber(e.target.value)}
                  style={{ borderRadius: 'var(--radius-md)' }}
                />
                <button onClick={handleStreamExisting} disabled={!buildNumber || streaming || running}
                  className="btn-ghost text-xs px-3 py-1.5">
                  {streaming ? <Loader2 size={12} className="animate-spin" /> : <Terminal size={12} />}
                  {streaming ? 'Streaming...' : 'View Log'}
                </button>
              </div>

              {buildResult && <ResultBadge result={buildResult} />}
            </div>
          )}
        </div>

        {/* Terminal section */}
        <div className="flex-1 flex flex-col min-h-0 p-4">
          {/* Terminal header */}
          <div className="flex items-center justify-between mb-2 flex-shrink-0">
            <div className="flex items-center gap-2">
              {/* macOS-style dots */}
              <div className="flex items-center gap-1.5 mr-1">
                <span className="w-3 h-3 rounded-full" style={{ background: '#FF5F57' }} />
                <span className="w-3 h-3 rounded-full" style={{ background: '#FFBD2E' }} />
                <span className="w-3 h-3 rounded-full" style={{ background: '#28C840' }} />
              </div>
              <Terminal size={13} style={{ color: '#94A3B8' }} />
              <span className="text-[12px] font-bold text-slate-700">Console Output</span>
              {streaming && (
                <span className="badge-info text-[10px] flex items-center gap-1">
                  <Loader2 size={9} className="animate-spin" /> Live
                </span>
              )}
              {logs.length > 0 && (
                <span className="text-[11px] text-muted">{logs.length} lines</span>
              )}
            </div>
            <div className="flex items-center gap-2">
              {logs.length > 0 && (
                <button onClick={() => setLogs([])}
                  className="text-[11px] font-medium px-2 py-1 rounded-md transition-all"
                  style={{ color: '#94A3B8' }}
                  onMouseEnter={e => { e.currentTarget.style.color = '#0F172A'; e.currentTarget.style.background = 'rgba(15,23,42,0.06)' }}
                  onMouseLeave={e => { e.currentTarget.style.color = '#94A3B8'; e.currentTarget.style.background = 'transparent' }}
                >
                  Clear
                </button>
              )}
              <button onClick={() => setShowLogs(v => !v)}
                className="w-6 h-6 flex items-center justify-center rounded-md transition-colors"
                style={{ color: '#94A3B8' }}
                onMouseEnter={e => e.currentTarget.style.color = '#0F172A'}
                onMouseLeave={e => e.currentTarget.style.color = '#94A3B8'}
              >
                {showLogs ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
              </button>
            </div>
          </div>

          {showLogs && (
            <div ref={terminalRef} className="terminal-panel flex-1" style={{ minHeight: '200px' }}>
              {logs.length === 0 ? (
                <p className="text-muted italic" style={{ fontSize: '12px' }}>
                  {streaming ? '⏳ Waiting for output...' : '── No output yet. Trigger a build or stream an existing one.'}
                </p>
              ) : (
                logs.map((line, i) => (
                  <div key={i} className="leading-relaxed flex gap-2">
                    <span className="select-none flex-shrink-0" style={{ fontSize: '10px', color: '#4A5568', fontVariantNumeric: 'tabular-nums', minWidth: '32px', textAlign: 'right' }}>
                      {String(i + 1).padStart(4, ' ')}
                    </span>
                    <span style={{
                      color: line.includes('FAIL') || line.includes('ERROR') ? '#FF7B7B'
                        : line.includes('PASS') || line.includes('SUCCESS') ? '#63E6BE'
                        : line.includes('WARN') ? '#FFD93D'
                        : '#C9D1D9',
                      wordBreak: 'break-word',
                    }}>
                      {line}
                    </span>
                  </div>
                ))
              )}
            </div>
          )}

          {/* Result summary */}
          {buildResult && (
            <div
              className="mt-3 p-4 rounded-xl flex items-center gap-3 animate-fade-in flex-shrink-0"
              style={{
                background: buildResult === 'SUCCESS' ? 'rgba(5,150,105,0.07)' : 'rgba(220,38,38,0.07)',
                border: `1px solid ${buildResult === 'SUCCESS' ? 'rgba(5,150,105,0.25)' : 'rgba(220,38,38,0.25)'}`,
              }}
            >
              {buildResult === 'SUCCESS'
                ? <CheckCircle2 size={20} style={{ color: '#059669' }} />
                : <XCircle size={20} style={{ color: '#DC2626' }} />}
              <div>
                <p className="text-[13px] font-bold" style={{ color: buildResult === 'SUCCESS' ? '#059669' : '#DC2626' }}>
                  Build {buildResult}
                </p>
                <p className="text-[11px] text-muted">{activeJob?.name} #{buildNumber}</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
