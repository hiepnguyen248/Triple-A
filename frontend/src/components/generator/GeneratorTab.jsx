/**
 * Generate, validate, and save one Robot Framework suite from Codebeamer items.
 */
import { useContext, useEffect, useMemo, useRef, useState } from 'react'
import {
  AlertCircle, CheckCircle2, Copy, Download, ExternalLink, FileCode2,
  Hash, Loader2, Save, Send, Settings2, Trash2, X, Zap,
} from 'lucide-react'
import { AppContext, ToastContext } from '../../App.jsx'
import { fetchItems, generateScript, saveScript, validateScript } from '../../utils/api.js'

const PHASE_META = {
  1: { label: 'Searching the RAG keyword catalog', progress: 20 },
  2: { label: 'Generating the Robot Framework draft', progress: 45 },
  3: { label: 'Repairing validation issues', progress: 68 },
  4: { label: 'Streaming the validated script', progress: 85 },
  done: { label: 'Generation complete', progress: 100 },
  error: { label: 'Generation failed', progress: 0 },
}

export default function GeneratorTab() {
  const {
    selectedItems,
    setSelectedItems,
    outputDir,
    setActiveTab,
    cbConnected,
    model,
  } = useContext(AppContext)
  const { showToast } = useContext(ToastContext)

  const [tcidInput, setTcidInput] = useState('')
  const [loadingTcids, setLoadingTcids] = useState(false)
  const [suiteName, setSuiteName] = useState('Generated_Test_Suite')
  const [scriptName, setScriptName] = useState('Generated_Test_Suite.robot')
  const [oem, setOem] = useState('common')
  const [projectType, setProjectType] = useState('general')
  const [scriptContent, setScriptContent] = useState('')
  const [generating, setGenerating] = useState(false)
  const [phaseMsg, setPhaseMsg] = useState(null)
  const [phaseProgress, setPhaseProgress] = useState(0)
  const [qualityReport, setQualityReport] = useState(null)
  const [repairHistory, setRepairHistory] = useState([])
  const [validating, setValidating] = useState(false)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const editorRef = useRef(null)

  const lineCount = useMemo(() => {
    if (!scriptContent) return 0
    return scriptContent.replace(/\n$/, '').split('\n').length
  }, [scriptContent])

  useEffect(() => {
    setScriptName(`${suiteName.trim().replace(/\s+/g, '_') || 'Generated_Test_Suite'}.robot`)
    setSaved(false)
  }, [suiteName])

  useEffect(() => {
    if (editorRef.current && generating) {
      editorRef.current.scrollTop = editorRef.current.scrollHeight
    }
  }, [scriptContent, generating])

  async function loadTcidsFromInput({ clearInput = true } = {}) {
    if (!cbConnected) {
      showToast('Connect Codebeamer before loading TCIDs', 'error')
      return null
    }

    const ids = parseTcidInput(tcidInput)
    if (ids.length === 0) {
      showToast('Enter one or more valid numeric TCIDs', 'error')
      return null
    }

    setLoadingTcids(true)
    try {
      const data = await fetchItems(ids)
      const validItems = (data.items || []).filter(item => item?.id && !item.error)
      const failedIds = (data.items || []).filter(item => item?.error).map(item => item.id)

      if (validItems.length === 0) {
        showToast('Codebeamer did not return any usable test cases', 'error')
        return null
      }

      const merged = mergeItems(selectedItems, validItems.map(normalizeItem))
      setSelectedItems(merged)
      if (clearInput) setTcidInput('')

      if (suiteName === 'Generated_Test_Suite') {
        setSuiteName(`TCID_${ids.slice(0, 4).join('_')}${ids.length > 4 ? '_Batch' : ''}_Suite`)
      }

      showToast(`${validItems.length} Codebeamer test case(s) loaded`, 'success')
      if (failedIds.length) {
        showToast(`Could not load TCID: ${failedIds.join(', ')}`, 'error')
      }
      return merged
    } catch (error) {
      showToast(error.message, 'error')
      return null
    } finally {
      setLoadingTcids(false)
    }
  }

  async function handleGenerate() {
    let itemsToGenerate = selectedItems

    if (tcidInput.trim()) {
      const loadedItems = await loadTcidsFromInput()
      if (!loadedItems) return
      itemsToGenerate = loadedItems
    }

    if (itemsToGenerate.length === 0) {
      showToast('Load at least one Codebeamer test case', 'error')
      return
    }

    setGenerating(true)
    setScriptContent('')
    setPhaseMsg({ phase: 1, msg: 'Preparing source test cases' })
    setPhaseProgress(5)
    setQualityReport(null)
    setRepairHistory([])
    setSaved(false)
    let accumulated = ''

    try {
      await generateScript(
        {
          testItems: itemsToGenerate,
          suiteName,
          model: model || 'qwen3.5:4b',
          topKKeywords: 20,
          oem,
          projectType,
          runDryrun: false,
        },
        event => {
          if (event.type === 'phase') {
            const meta = PHASE_META[event.phase]
            setPhaseMsg({ phase: event.phase, msg: event.message || meta?.label })
            if (meta) setPhaseProgress(previous => Math.max(previous, meta.progress))
          } else if (event.type === 'token') {
            accumulated += event.content
            setScriptContent(accumulated)
          } else if (event.type === 'validation') {
            if (event.quality_report) setQualityReport(event.quality_report)
            if (event.repair_history) setRepairHistory(event.repair_history)
          } else if (event.type === 'done') {
            setPhaseMsg({ phase: 'done', msg: event.message || PHASE_META.done.label })
            setPhaseProgress(100)
            if (event.quality_report) setQualityReport(event.quality_report)
            if (event.repair_history) setRepairHistory(event.repair_history)
            showToast('Robot Framework suite generated', 'success')
          } else if (event.type === 'error') {
            setPhaseMsg({ phase: 'error', msg: event.message })
            setPhaseProgress(0)
            showToast(event.message, 'error')
          }
        },
      )
    } catch (error) {
      setPhaseMsg({ phase: 'error', msg: error.message })
      setPhaseProgress(0)
      showToast(error.message, 'error')
    } finally {
      setGenerating(false)
    }
  }

  async function handleValidate() {
    if (!scriptContent.trim()) {
      showToast('There is no script to validate', 'error')
      return
    }

    setValidating(true)
    try {
      const report = await validateScript({
        content: scriptContent,
        expectedTestCount: selectedItems.length,
        runDryrun: false,
      })
      setQualityReport(report)
      showToast(
        report.valid ? `Quality gate passed (${report.score}/100)` : `Quality gate needs review (${report.score}/100)`,
        report.valid ? 'success' : 'error',
      )
    } catch (error) {
      showToast(error.message, 'error')
    } finally {
      setValidating(false)
    }
  }

  async function handleSave() {
    if (!scriptContent.trim()) {
      showToast('There is no script to save', 'error')
      return
    }

    setSaving(true)
    try {
      const result = await saveScript({
        content: scriptContent,
        scriptName,
        outputDir: outputDir || null,
      })
      setSaved(true)
      showToast(`Saved: ${result.name}`, 'success')
    } catch (error) {
      showToast(error.message, 'error')
    } finally {
      setSaving(false)
    }
  }

  function handleDownload() {
    if (!scriptContent.trim()) return
    const blob = new Blob([scriptContent], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = scriptName || 'Generated_Test_Suite.robot'
    anchor.click()
    URL.revokeObjectURL(url)
  }

  async function handleCopy() {
    if (!scriptContent.trim()) return
    await navigator.clipboard.writeText(scriptContent)
    showToast('Script copied to clipboard', 'success')
  }

  function removeItem(id) {
    setSelectedItems(previous => previous.filter(item => String(item.id) !== String(id)))
    setSaved(false)
  }

  function clearSourceItems() {
    setSelectedItems([])
    setPhaseMsg(null)
    setPhaseProgress(0)
    setSaved(false)
  }

  const busy = generating || loadingTcids
  const canGenerate = !busy && (selectedItems.length > 0 || tcidInput.trim())

  return (
    <div className="h-full flex flex-col overflow-y-auto lg:overflow-hidden" style={{ background: 'var(--color-surface-2)' }}>
      <section className="flex-shrink-0" style={{ background: '#fff', borderBottom: '1px solid var(--color-border)' }}>
        <div className="px-4 md:px-5 py-3.5 space-y-3">
          <div className="flex flex-col xl:flex-row xl:items-end gap-3">
            <div className="flex-1 min-w-0">
              <div className="flex items-center justify-between gap-3 mb-2">
                <label htmlFor="tcid-input" className="text-[12.5px] font-bold text-slate-800">
                  Source test cases
                </label>
              </div>

              <div className="flex flex-col sm:flex-row gap-2">
                <div className="relative flex-1 min-w-0">
                  <Hash size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: '#94A3B8' }} />
                  <input
                    id="tcid-input"
                    className="input-dark text-sm pl-9 min-h-[38px]"
                    placeholder="TCID-12345, TCID-12346"
                    value={tcidInput}
                    onChange={event => setTcidInput(event.target.value)}
                    onKeyDown={event => {
                      if (event.key === 'Enter' && canGenerate) handleGenerate()
                    }}
                    disabled={busy}
                  />
                </div>
                <button
                  type="button"
                  onClick={() => loadTcidsFromInput()}
                  disabled={!cbConnected || busy || !tcidInput.trim()}
                  className="btn-ghost"
                >
                  {loadingTcids ? <Loader2 size={14} className="animate-spin" /> : <Hash size={14} />}
                  Load
                </button>
                <button type="button" onClick={handleGenerate} disabled={!canGenerate || !cbConnected} className="btn-primary px-5">
                  {generating ? <Loader2 size={14} className="animate-spin" /> : <Zap size={14} />}
                  {generating ? 'Generating...' : 'Generate suite'}
                </button>
              </div>
            </div>
          </div>

          {selectedItems.length > 0 && (
            <div className="flex items-center gap-2 min-w-0">
              <span className="text-[11px] font-bold text-slate-400 flex-shrink-0 uppercase tracking-wide">
                {selectedItems.length} loaded
              </span>
              <div className="flex gap-1.5 overflow-x-auto no-scrollbar min-w-0 flex-1">
                {selectedItems.map(item => (
                  <div
                    key={itemKey(item)}
                    className="h-7 flex items-center gap-1.5 px-2.5 rounded-full text-[11px] flex-shrink-0 max-w-64"
                    style={{ background: 'var(--color-accent-light)', border: '1px solid rgba(15,108,189,0.2)' }}
                    title={item.name}
                  >
                    <span className="font-bold" style={{ color: 'var(--color-accent)' }}>#{item.id}</span>
                    <span className="truncate text-slate-600">{item.name}</span>
                    <button
                      type="button"
                      onClick={() => removeItem(item.id)}
                      disabled={generating}
                      className="w-4 h-4 flex items-center justify-center rounded-full transition-colors flex-shrink-0"
                      style={{ color: '#94A3B8' }}
                      onMouseEnter={e => { e.currentTarget.style.color = '#DC2626'; e.currentTarget.style.background = 'rgba(220,38,38,0.1)' }}
                      onMouseLeave={e => { e.currentTarget.style.color = '#94A3B8'; e.currentTarget.style.background = 'transparent' }}
                      aria-label={`Remove TCID ${item.id}`}
                    >
                      <X size={10} />
                    </button>
                  </div>
                ))}
              </div>
              <button
                type="button"
                onClick={clearSourceItems}
                disabled={generating}
                className="w-7 h-7 flex items-center justify-center rounded-lg transition-all flex-shrink-0"
                style={{ color: '#94A3B8' }}
                onMouseEnter={e => { e.currentTarget.style.color = '#DC2626'; e.currentTarget.style.background = '#FEF2F2' }}
                onMouseLeave={e => { e.currentTarget.style.color = '#94A3B8'; e.currentTarget.style.background = 'transparent' }}
                aria-label="Clear source test cases"
                title="Clear all test cases"
              >
                <Trash2 size={13} />
              </button>
            </div>
          )}

          <details className="group" style={{ borderTop: '1px solid var(--color-border)', paddingTop: '10px' }}>
            <summary className="inline-flex items-center gap-2 text-xs font-semibold cursor-pointer select-none transition-colors"
              style={{ color: '#64748B' }}
              onMouseEnter={e => e.currentTarget.style.color = '#0F172A'}
              onMouseLeave={e => e.currentTarget.style.color = '#64748B'}>
              <Settings2 size={13} />
              Generation settings
            </summary>
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-3 pt-3">
              <Field label="Suite name">
                <input className="input-dark text-xs" value={suiteName} onChange={event => setSuiteName(event.target.value)} disabled={generating} />
              </Field>
              <Field label="Keyword OEM scope">
                <select className="input-dark text-xs" value={oem} onChange={event => setOem(event.target.value)} disabled={generating}>
                  <option value="common">Common</option>
                  <option value="vinfast">VinFast</option>
                  <option value="toyota">Toyota</option>
                  <option value="hyundai">Hyundai</option>
                  <option value="all">All OEMs</option>
                </select>
              </Field>
              <Field label="Keyword project scope">
                <select className="input-dark text-xs" value={projectType} onChange={event => setProjectType(event.target.value)} disabled={generating}>
                  <option value="general">General</option>
                  <option value="avn">AVN</option>
                  <option value="telematics">Telematics</option>
                  <option value="cluster">Cluster</option>
                  <option value="all">All projects</option>
                </select>
              </Field>
              <Field label="File name">
                <input className="input-dark text-xs font-mono" value={scriptName} onChange={event => { setScriptName(event.target.value); setSaved(false) }} disabled={generating} />
              </Field>
              <Field label="Output folder">
                <div className="h-[34px] px-3 flex items-center rounded-md text-xs font-mono truncate"
                  style={{ background: 'var(--color-surface-2)', border: '1px solid var(--color-border)', color: '#64748B' }}
                  title={outputDir || 'Backend default'}>
                  {outputDir || './data/robot_scripts'}
                </div>
              </Field>
            </div>
          </details>
        </div>

        {(phaseMsg || generating) && (
          <div className="px-4 md:px-5 pb-3">
            <div className="flex items-center justify-between gap-3 text-[11px] mb-2">
              <span className="font-medium" style={{ color: phaseMsg?.phase === 'error' ? '#DC2626' : '#475569' }}>
                {phaseMsg?.msg || 'Starting generation...'}
              </span>
              <span className="font-bold text-[12px]" style={{ color: phaseMsg?.phase === 'error' ? '#DC2626' : 'var(--color-accent)' }}>
                {phaseProgress}%
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full" style={{ background: 'var(--color-surface-3)' }}>
              <div
                className="h-full rounded-full transition-all duration-400"
                style={{
                  width: `${phaseProgress}%`,
                  background: phaseMsg?.phase === 'error' ? '#DC2626' : 'var(--gradient-primary)',
                  boxShadow: phaseMsg?.phase !== 'error' && phaseProgress > 0 ? '0 0 8px rgba(15,108,189,0.40)' : 'none',
                }}
              />
            </div>
          </div>
        )}
      </section>

      <section className="flex-1 min-h-[480px] lg:min-h-0 flex flex-col" style={{ background: 'var(--color-surface-2)' }}>
        <div className="min-h-12 px-4 md:px-5 py-2 flex flex-col lg:flex-row lg:items-center justify-between gap-2"
          style={{ background: '#fff', borderBottom: '1px solid var(--color-border)' }}>
          <div className="flex items-center gap-2 min-w-0">
            <FileCode2 size={15} style={{ color: 'var(--color-accent)', flexShrink: 0 }} />
            <span className="text-[12.5px] font-bold text-slate-800 truncate">{scriptName}</span>
            <span className="text-[11px] flex-shrink-0" style={{ color: '#94A3B8' }}>{lineCount ? `${lineCount} lines` : 'No output'}</span>
            {saved && (
              <span className="inline-flex items-center gap-1 text-[11px] font-bold px-2 py-0.5 rounded-full"
                style={{ background: 'rgba(5,150,105,0.1)', color: '#059669' }}>
                <CheckCircle2 size={11} /> Saved
              </span>
            )}
          </div>

          <div className="flex items-center gap-1 overflow-x-auto no-scrollbar">
            <button type="button" onClick={handleValidate} disabled={!scriptContent || validating || generating} className="btn-ghost text-xs px-2.5">
              {validating ? <Loader2 size={13} className="animate-spin" /> : <CheckCircle2 size={13} />}
              Validate
            </button>
            <button type="button" onClick={handleSave} disabled={!scriptContent || saving || generating} className="btn-ghost text-xs px-2.5">
              {saving ? <Loader2 size={13} className="animate-spin" /> : <Save size={13} />}
              Save
            </button>
            <button type="button" onClick={handleCopy} disabled={!scriptContent} className="btn-ghost text-xs px-2.5" title="Copy script">
              <Copy size={13} />
              <span className="hidden sm:inline">Copy</span>
            </button>
            <button type="button" onClick={handleDownload} disabled={!scriptContent} className="btn-ghost text-xs px-2.5" title="Download script">
              <Download size={13} />
              <span className="hidden sm:inline">Download</span>
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('runner')}
              disabled={!saved}
              className="btn-ghost text-xs px-2.5"
              title={saved ? 'Open Jenkins Runner' : 'Save the script before running'}
            >
              <Send size={13} />
              Run
            </button>
          </div>
        </div>

        <div className="relative flex-1 min-h-[360px] lg:min-h-0 p-3 md:p-4">
          {!scriptContent && !generating && (
            <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
              <div className="text-center px-6 animate-fade-in">
                <div className="w-16 h-16 rounded-2xl flex items-center justify-center mx-auto mb-4"
                  style={{ background: 'rgba(15,108,189,0.06)', border: '1px solid rgba(15,108,189,0.12)' }}>
                  <FileCode2 size={28} style={{ color: 'rgba(15,108,189,0.4)' }} />
                </div>
                <p className="text-[13px] font-semibold text-slate-400">Generated Robot suite will appear here</p>
                <p className="text-[11px] text-slate-300 mt-1">Load TCIDs and click Generate suite</p>
              </div>
            </div>
          )}
          {generating && !scriptContent && (
            <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
              <div className="text-center">
                <Loader2 size={32} className="animate-spin mx-auto mb-3" style={{ color: 'var(--color-accent)' }} />
                <p className="text-[13px] font-semibold text-slate-600">{phaseMsg?.msg}</p>
              </div>
            </div>
          )}
          <textarea
            ref={editorRef}
            className="robot-editor"
            value={scriptContent}
            onChange={event => {
              setScriptContent(event.target.value)
              setQualityReport(null)
              setSaved(false)
            }}
            aria-label="Robot Framework script editor"
            spellCheck={false}
          />
        </div>

        <QualityPanel report={qualityReport} repairHistory={repairHistory} />
      </section>
    </div>
  )
}

function Field({ label, children }) {
  return (
    <label className="block min-w-0">
      <span className="block text-[11px] font-semibold mb-1.5" style={{ color: '#64748B' }}>{label}</span>
      {children}
    </label>
  )
}

function QualityPanel({ report, repairHistory }) {
  if (!report) return null

  const validation = report.validation || {}
  const errors = validation.errors || []
  const warnings = [...(validation.warnings || []), ...(report.hallucination_risks || [])]
  const missingKeywords = report.missing_keywords || []
  const issueCount = errors.length + warnings.length + missingKeywords.length
  const passed = Boolean(report.valid)

  return (
    <details className="flex-shrink-0" style={{ borderTop: '1px solid var(--color-border)', background: '#fff' }} open={!passed}>
      <summary className="min-h-12 px-4 md:px-5 flex items-center gap-3 cursor-pointer select-none">
        <span className="w-6 h-6 rounded-lg flex items-center justify-center flex-shrink-0"
          style={{ background: passed ? 'rgba(5,150,105,0.1)' : 'rgba(217,119,6,0.1)' }}>
          {passed
            ? <CheckCircle2 size={14} style={{ color: '#059669' }} />
            : <AlertCircle size={14} style={{ color: '#D97706' }} />}
        </span>
        <span className="text-[12.5px] font-bold" style={{ color: passed ? '#059669' : '#D97706' }}>
          Quality Score: {report.score}/100
        </span>
        <span className="text-[11px]" style={{ color: '#94A3B8' }}>
          {passed ? '— All checks passed' : `— ${issueCount} item(s) need review`}
        </span>
        {repairHistory?.length > 0 && (
          <span className="ml-auto text-[11px] font-medium" style={{ color: '#94A3B8' }}>
            Auto-repair: {repairHistory.at(-1)?.status}
          </span>
        )}
      </summary>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3 px-4 md:px-5 pb-4 pt-1">
        <IssueGroup title="Validation errors" items={errors} tone="error" />
        <IssueGroup title="Warnings" items={warnings} tone="warning" />
        <IssueGroup title="Missing keywords" items={missingKeywords} tone="neutral" />
      </div>
    </details>
  )
}

function IssueGroup({ title, items, tone }) {
  const styles = {
    error:   { border: 'rgba(220,38,38,0.2)',  bg: 'rgba(220,38,38,0.04)',  color: '#991B1B' },
    warning: { border: 'rgba(217,119,6,0.2)',  bg: 'rgba(217,119,6,0.04)',  color: '#92400E' },
    neutral: { border: 'var(--color-border)',   bg: 'var(--color-surface-2)', color: '#475569' },
  }
  const s = styles[tone]

  return (
    <div className="rounded-xl p-3 min-h-20" style={{ border: `1px solid ${s.border}`, background: s.bg }}>
      <p className="text-[11px] font-bold mb-1.5" style={{ color: s.color }}>{title} ({items.length})</p>
      {items.length === 0 ? (
        <p className="text-[11px] opacity-50" style={{ color: s.color }}>None ✓</p>
      ) : (
        <ul className="space-y-1 max-h-24 overflow-y-auto">
          {items.slice(0, 8).map((item, index) => (
            <li key={`${title}-${index}`} className="text-[11px] leading-snug" style={{ color: s.color }}>{String(item)}</li>
          ))}
        </ul>
      )}
    </div>
  )
}

function parseTcidInput(value) {
  const ids = []
  const seen = new Set()

  for (const raw of value.split(/[\s,;]+/)) {
    const token = raw.trim()
    if (!token) continue
    const match = token.match(/^(?:TCID[-_]?|#)?(\d+)$/i)
    if (!match) continue
    const id = Number(match[1])
    if (!Number.isInteger(id) || id <= 0 || seen.has(id)) continue
    seen.add(id)
    ids.push(id)
  }

  return ids
}

function normalizeItem(item) {
  return {
    ...item,
    id: item.id,
    name: item.name || `TCID ${item.id}`,
    test_steps: Array.isArray(item.test_steps) ? item.test_steps : [],
  }
}

function mergeItems(existing, incoming) {
  const byId = new Map()
  for (const item of existing) byId.set(itemKey(item), item)
  for (const item of incoming) byId.set(itemKey(item), item)
  return Array.from(byId.values())
}

function itemKey(item) {
  return String(item?.id ?? item?.name ?? '')
}
