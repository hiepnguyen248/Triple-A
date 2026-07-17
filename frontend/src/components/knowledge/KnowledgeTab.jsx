import { useState, useEffect, useContext } from 'react'
import {
  Database, Zap,
  BookOpen, Search, Loader2, RefreshCw,
  FileText, AlertCircle, CheckCircle, SlidersHorizontal,
  ChevronDown, Activity, Upload, X, Play, Eye, Download,
  Folder, FolderOpen, ChevronRight
} from 'lucide-react'
import { ToastContext } from '../../App.jsx'
import {
  getKnowledgeStats,
  seedKnowledge,
  searchKnowledge,
  uploadFiles,
  processFiles,
  getIndexedDocuments,
  viewDocumentContent,
  downloadDocumentFile
} from '../../utils/api.js'

/* ─── Topic config ───────────────────────────────────────── */
const TOPICS = {
  automation: { name: 'Robot Automation', icon: Zap, color: '#0f6cbd', bg: 'rgba(15,108,189,0.08)', border: 'rgba(15,108,189,0.2)' },
}

/* ─── Stat card ──────────────────────────────────────────── */
function StatCard({ topic, chunkCount, docCount, loading }) {
  const t = TOPICS[topic]
  if (!t) return null
  const Icon = t.icon

  return (
    <div
      className="relative flex flex-col p-4 rounded-lg bg-white"
      style={{ background: t.bg, border: `1px solid ${t.border}` }}
    >
      <div className="flex items-center justify-between mb-3">
        <div
          className="w-9 h-9 rounded-lg flex items-center justify-center"
          style={{ background: `${t.color}20`, border: `1px solid ${t.color}30` }}
        >
          <Icon size={16} style={{ color: t.color }} />
        </div>
        <span className="text-[10px] font-bold uppercase tracking-wider" style={{ color: t.color }}>
          {t.name}
        </span>
      </div>

      {loading ? (
        <div className="skeleton h-12 w-20 mt-1" />
      ) : (
        <div>
          <div className="flex items-baseline gap-1">
            <span className="text-2xl font-black text-slate-800">{chunkCount ?? 0}</span>
            <span className="text-[10px] text-slate-500 font-semibold uppercase">chunks</span>
          </div>
          <p className="text-[11px] text-slate-500 font-medium mt-1">
            {docCount ?? 0} {docCount === 1 ? 'document' : 'documents'}
          </p>
        </div>
      )}

    </div>
  )
}

/* ─── Search result item ─────────────────────────────────── */
function ResultItem({ result, index }) {
  const [expanded, setExpanded] = useState(false)
  const topic = result.topic || result.metadata?.topic || 'unknown'
  const t = TOPICS[topic]
  const color = t?.color || '#0f6cbd'
  const score = result.score || result.similarity || 0
  const content = result.content || result.document || ''

  const preview = content.slice(0, expanded ? undefined : 200)
  const hasMore = content.length > 200

  return (
    <div
      className="p-4 rounded-xl transition-all duration-200 animate-fade-in-up"
      style={{
        animationDelay: `${index * 50}ms`,
        background: '#ffffff',
        border: '1px solid rgba(99,102,241,0.12)',
        boxShadow: '0 2px 12px rgba(99,102,241,0.04)',
      }}
    >
      <div className="flex items-start justify-between gap-3 mb-2">
        <div className="flex items-center gap-2 flex-wrap">
          {/* Topic badge */}
          <span
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold"
            style={{ background: t?.bg || 'rgba(99,102,241,0.1)', color, border: `1px solid ${t?.border || 'rgba(99,102,241,0.2)'}` }}
          >
            {t ? (() => { const Icon = t.icon; return <Icon size={9} /> })() : null}
            {t?.name || topic}
          </span>

          {/* Relevance score */}
          <span
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium"
            style={{ background: 'rgba(99,102,241,0.04)', color: '#64748b', border: '1px solid rgba(99,102,241,0.08)' }}
          >
            <Activity size={8} />
            {(score * 100).toFixed(0)}% match
          </span>
        </div>

        <div className="flex items-center gap-1.5 flex-shrink-0">
          <FileText size={11} className="text-slate-400" />
          <span className="text-[10px] text-slate-400 font-medium">#{index + 1}</span>
        </div>
      </div>

      <p className="text-xs text-slate-600 leading-relaxed font-mono whitespace-pre-wrap" style={{ fontFamily: "'JetBrains Mono', monospace" }}>
        {preview}
        {hasMore && !expanded && <span className="text-indigo-650">…</span>}
      </p>

      {hasMore && (
        <button
          onClick={() => setExpanded(e => !e)}
          className="mt-2 flex items-center gap-1 text-[10px] text-indigo-600 hover:text-indigo-700 transition-colors"
        >
          <ChevronDown size={10} className={`transition-transform ${expanded ? 'rotate-180' : ''}`} />
          {expanded ? 'Show less' : 'Show more'}
        </button>
      )}
    </div>
  )
}

/* ─── Directory Tree Helper & Components ─────────────────── */

function buildDirectoryTree(docs) {
  const root = { name: 'Root', isFolder: true, children: {} }
  
  docs.forEach(doc => {
    const normalizedPath = doc.file_path.replace(/\\/g, '/')
    const parts = normalizedPath.split('/')
    
    let startIdx = 0
    if (parts[0] === 'data') {
      startIdx = 1
    }
    
    let current = root
    for (let i = startIdx; i < parts.length; i++) {
      const part = parts[i]
      const isLast = i === parts.length - 1
      
      if (isLast) {
        current.children[part] = {
          name: part,
          isFolder: false,
          doc: doc
        }
      } else {
        let folderName = part
        if (part === 'knowledge_base') folderName = 'Knowledge Base'
        else if (part === 'uploads') folderName = 'User Uploads'
        else if (TOPICS[part]) folderName = TOPICS[part].name
        
        if (!current.children[part]) {
          current.children[part] = {
            name: folderName,
            isFolder: true,
            children: {}
          }
        }
        current = current.children[part]
      }
    }
  })
  
  function toSortedArray(node) {
    if (!node.isFolder) return node
    
    const childrenArray = Object.values(node.children).map(child => toSortedArray(child))
    
    childrenArray.sort((a, b) => {
      if (a.isFolder && !b.isFolder) return -1
      if (!a.isFolder && b.isFolder) return 1
      return a.name.localeCompare(b.name)
    })
    
    return {
      ...node,
      children: childrenArray
    }
  }
  
  return toSortedArray(root).children
}

function FileRow({ node, onView, onDownload }) {
  const doc = node.doc
  const t = TOPICS[doc.topic] || { name: doc.topic, color: '#6366f1', bg: 'rgba(99,102,241,0.08)', border: 'rgba(99,102,241,0.2)' }
  
  return (
    <div className="flex flex-col sm:flex-row sm:items-center justify-between py-2 px-3 hover:bg-slate-50/60 rounded-xl transition-all border border-transparent hover:border-slate-100 gap-2 sm:gap-4">
      <div className="flex items-center gap-2 overflow-hidden min-w-0">
        <FileText size={14} className="text-indigo-500 flex-shrink-0" />
        <span className="text-xs font-semibold text-slate-700 truncate" title={doc.source}>
          {doc.source}
        </span>
      </div>
      
      <div className="flex items-center gap-3 sm:gap-4 flex-shrink-0 justify-between sm:justify-end">
        {/* Topic Badge */}
        <span
          className="inline-flex items-center px-2 py-0.5 rounded-full text-[9px] font-bold"
          style={{ background: t.bg, color: t.color, border: `1px solid ${t.border}` }}
        >
          {t.name}
        </span>
        
        {/* Chunks */}
        <span className="text-[10px] font-bold text-slate-500 min-w-[50px] text-center">
          {doc.chunk_count} / {doc.total_chunks} <span className="text-[9px] text-slate-400 font-medium">chks</span>
        </span>
        
        {/* Type Badge */}
        {doc.is_upload ? (
          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[9px] font-bold bg-emerald-50 text-emerald-600 border border-emerald-100">
            Upload
          </span>
        ) : (
          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[9px] font-bold bg-slate-50 text-slate-500 border border-slate-200">
            System
          </span>
        )}
        
        {/* Action buttons */}
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => onView(doc)}
            className="w-8 h-8 flex items-center justify-center text-slate-450 hover:text-indigo-650 hover:bg-indigo-50/50 rounded-lg transition-all"
            aria-label={`View ${doc.title || doc.filename || 'document'}`}
            title="View document text content"
          >
            <Eye size={13} />
          </button>
          <button
            type="button"
            onClick={() => onDownload(doc)}
            className="w-8 h-8 flex items-center justify-center text-slate-450 hover:text-emerald-600 hover:bg-emerald-50/50 rounded-lg transition-all"
            aria-label={`Download ${doc.title || doc.filename || 'document'}`}
            title="Download original file"
          >
            <Download size={13} />
          </button>
        </div>
      </div>
    </div>
  )
}

function FolderNode({ node, onView, onDownload, level = 0 }) {
  const [isOpen, setIsOpen] = useState(level === 0)
  
  if (!node.isFolder) {
    return <FileRow node={node} onView={onView} onDownload={onDownload} />
  }
  
  return (
    <div className="space-y-1">
      {/* Folder Row */}
      <div
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-2 py-2 px-3 rounded-xl hover:bg-slate-50 cursor-pointer transition-all border border-transparent hover:border-slate-100/50"
      >
        <span className="text-slate-400">
          {isOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        </span>
        <span className="text-indigo-650">
          {isOpen ? <FolderOpen size={15} fill="rgba(99,102,241,0.06)" /> : <Folder size={15} fill="rgba(99,102,241,0.04)" />}
        </span>
        <span className="text-xs font-bold text-slate-750 tracking-wide select-none">
          {node.name}
        </span>
      </div>
      
      {/* Children */}
      {isOpen && (
        <div className="pl-4 border-l border-slate-150/80 ml-4.5 space-y-1">
          {node.children.map((child, idx) => (
            <FolderNode
              key={idx}
              node={child}
              onView={onView}
              onDownload={onDownload}
              level={level + 1}
            />
          ))}
        </div>
      )}
    </div>
  )
}


/* ─── KnowledgeTab ───────────────────────────────────────── */
export default function KnowledgeTab() {
  const { showToast } = useContext(ToastContext)

  const [activeSubTab, setActiveSubTab] = useState('explore') // 'explore', 'manage', or 'documents'
  const [stats, setStats]       = useState(null)
  const [statsLoading, setStatsLoading] = useState(true)
  const [seeding, setSeeding]   = useState(false)
  const [seedDone, setSeedDone] = useState(false)
  const [seedProgress, setSeedProgress] = useState(null)

  // Search states
  const [query, setQuery]       = useState('')
  const [topicFilter] = useState('automation')
  const [searching, setSearching] = useState(false)
  const [results, setResults]   = useState(null)

  // Upload & Ingest states
  const [dragActive, setDragActive] = useState(false)
  const [selectedFiles, setSelectedFiles] = useState([])
  const [isUploading, setIsUploading] = useState(false)
  const [selectedTopic] = useState('automation')
  const [chunkSize, setChunkSize] = useState(800)
  const [chunkOverlap, setChunkOverlap] = useState(150)

  // Processing SSE states
  const [isProcessing, setIsProcessing] = useState(false)
  const [processStatus, setProcessStatus] = useState({}) // { filename: { current, total, status: 'pending'|'processing'|'done'|'error' } }
  const [overallSummary, setOverallSummary] = useState(null)

  // Documents list & viewing states
  const [documents, setDocuments] = useState([])
  const [docsLoading, setDocsLoading] = useState(false)
  const [docSearchQuery, setDocSearchQuery] = useState('')
  const [docTopicFilter] = useState('automation')
  const [viewingDoc, setViewingDoc] = useState(null)
  const [loadingContent, setLoadingContent] = useState(false)

  // Load stats and documents on mount
  useEffect(() => {
    loadStatsAndDocs()
  }, [])

  const loadStatsAndDocs = async () => {
    setStatsLoading(true)
    setDocsLoading(true)
    try {
      const data = await getKnowledgeStats()
      setStats(data)
    } catch {
      // Stats might not be available yet
    }
    try {
      const docs = await getIndexedDocuments()
      setDocuments(docs)
    } catch {
      // Documents might not be available yet
    }
    setStatsLoading(false)
    setDocsLoading(false)
  }

  const handleSeed = async () => {
    setSeeding(true)
    setSeedDone(false)
    setSeedProgress({ current: 0, total: 0, file: 'Scanning directory...', percent: 0 })
    try {
      await seedKnowledge(
        { force: true, directory: './data/knowledge_base/automation' },
        (progressEvent) => {
          const { type, file, chunk, total, chunks_added, message } = progressEvent
          if (type === 'start') {
            setSeedProgress({ current: 0, total, file, percent: 0 })
          } else if (type === 'chunk_done') {
            const percent = total > 0 ? Math.round((chunk / total) * 100) : 0
            setSeedProgress({ current: chunk, total, file, percent })
          } else if (type === 'file_done') {
            setSeedProgress(prev => ({ ...prev, current: chunks_added, total: chunks_added, percent: 100 }))
          } else if (type === 'error') {
            showToast(`Seeding error: ${message}`, 'error')
          }
        },
        (doneEvent) => {
          setSeeding(false)
          setSeedDone(true)
          setSeedProgress(null)
          showToast('Automation knowledge seeded successfully', 'success')
          loadStatsAndDocs()
        },
        (err) => {
          setSeeding(false)
          setSeedProgress(null)
          showToast(`Seeding failed: ${err}`, 'error')
        }
      )
    } catch (err) {
      setSeeding(false)
      setSeedProgress(null)
      showToast(`Seeding failed: ${err.message}`, 'error')
    }
  }

  const handleSearch = async (e) => {
    e.preventDefault()
    if (!query.trim()) return
    setSearching(true)
    setResults(null)
    try {
      const data = await searchKnowledge(query.trim(), 'automation')
      const items = data.results || data.documents || data || []
      setResults(items)
      if (items.length === 0) showToast('No results found for your query', 'info')
    } catch (err) {
      showToast(`Search failed: ${err.message}`, 'error')
    } finally {
      setSearching(false)
    }
  }

  /* ─── Upload & Processing Handlers ─── */
  const handleFileChange = (filesList) => {
    if (!filesList || filesList.length === 0) return

    const supportedExtensions = ['.txt', '.md', '.pdf', '.docx', '.py', '.robot']
    const validFiles = Array.from(filesList).filter(file => {
      const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase()
      return supportedExtensions.includes(ext)
    })

    if (validFiles.length === 0) {
      showToast('Please select supported files (.pdf, .txt, .md, .docx, .py, .robot)', 'warning')
      return
    }

    const newFiles = validFiles.map(file => ({
      fileObject: file,
      name: file.name,
      size: file.size,
      status: 'idle', // idle, uploading, uploaded, error
      id: null,
      error: null
    }))

    setSelectedFiles(prev => [...prev, ...newFiles])
  }

  const removeFile = (index) => {
    setSelectedFiles(prev => prev.filter((_, i) => i !== index))
  }

  const triggerUpload = async () => {
    const idleFiles = selectedFiles.filter(f => f.status === 'idle')
    if (idleFiles.length === 0) {
      showToast('No new files selected for upload.', 'info')
      return
    }

    setIsUploading(true)
    setSelectedFiles(prev => prev.map(f => f.status === 'idle' ? { ...f, status: 'uploading' } : f))

    try {
      const fileObjects = idleFiles.map(f => f.fileObject)
      const result = await uploadFiles(fileObjects)
      
      setSelectedFiles(prev => prev.map(f => {
        const found = result.files.find(rf => {
          const rfBase = rf.name.slice(0, rf.name.lastIndexOf('.')) || rf.name
          const fBase = f.name.slice(0, f.name.lastIndexOf('.')) || f.name
          return rfBase === fBase || rf.original_name === f.name || rf.name === f.name
        })
        if (found) {
          return { ...f, status: 'uploaded', id: found.id }
        }
        return f
      }))
      showToast('Files uploaded successfully!', 'success')
    } catch (err) {
      setSelectedFiles(prev => prev.map(f => f.status === 'uploading' ? { ...f, status: 'error', error: err.message } : f))
      showToast(`Upload failed: ${err.message}`, 'error')
    } finally {
      setIsUploading(false)
    }
  }

  const startEmbedding = async () => {
    const uploadedFiles = selectedFiles.filter(f => f.status === 'uploaded')
    if (uploadedFiles.length === 0) {
      showToast('Please upload files first.', 'warning')
      return
    }

    const fileIds = uploadedFiles.map(f => f.id)
    setIsProcessing(true)
    setOverallSummary(null)

    // Initialise statuses
    const initialStatus = {}
    uploadedFiles.forEach(f => {
      initialStatus[f.name] = { current: 0, total: 0, status: 'pending' }
    })
    setProcessStatus(initialStatus)

    try {
      await processFiles(
        {
          fileIds,
          topic: selectedTopic,
          chunkSize,
          chunkOverlap
        },
        (progressEvent) => {
          const { type, file, chunk, total, chunks_added, message } = progressEvent
          
          if (type === 'start') {
            setProcessStatus(prev => ({
              ...prev,
              [file]: { ...prev[file], total, current: 0, status: 'processing' }
            }))
          } else if (type === 'chunk_done') {
            setProcessStatus(prev => ({
              ...prev,
              [file]: { ...prev[file], current: chunk, total }
            }))
          } else if (type === 'file_done') {
            setProcessStatus(prev => ({
              ...prev,
              [file]: { ...prev[file], status: 'done', current: chunks_added, total: chunks_added }
            }))
          } else if (type === 'error') {
            if (file) {
              setProcessStatus(prev => ({
                ...prev,
                [file]: { ...prev[file], status: 'error', errorMsg: message }
              }))
            } else {
              showToast(`Error: ${message}`, 'error')
            }
          }
        },
        (doneEvent) => {
          setIsProcessing(false)
          setOverallSummary(doneEvent)
          setSelectedFiles([]) // Clear file list on complete success
          showToast('All documents embedded successfully!', 'success')
          loadStatsAndDocs()
        },
        (errMessage) => {
          setIsProcessing(false)
          showToast(`Embedding failed: ${errMessage}`, 'error')
        }
      )
    } catch (err) {
      setIsProcessing(false)
      showToast(`Process failed: ${err.message}`, 'error')
    }
  }

  const handleViewDocument = async (doc) => {
    setLoadingContent(true)
    setViewingDoc({ source: doc.source, file_path: doc.file_path, content: '' })
    try {
      const data = await viewDocumentContent(doc.file_path)
      setViewingDoc({ source: doc.source, file_path: doc.file_path, content: data.content })
    } catch (err) {
      showToast(`Failed to load document content: ${err.message}`, 'error')
      setViewingDoc(null)
    } finally {
      setLoadingContent(false)
    }
  }

  const handleDownloadDocument = async (doc) => {
    try {
      await downloadDocumentFile(doc.file_path)
      showToast(`Downloading ${doc.source}...`, 'success')
    } catch (err) {
      showToast(`Download failed: ${err.message}`, 'error')
    }
  }

  const filteredDocuments = documents.filter(doc => {
    const matchesSearch = doc.source.toLowerCase().includes(docSearchQuery.toLowerCase())
    const matchesTopic = doc.topic === docTopicFilter
    return matchesSearch && matchesTopic
  })

  const automationChunks = stats?.per_topic_chunks?.automation ?? stats?.per_topic?.automation ?? 0
  const automationDocuments = stats?.per_topic_documents?.automation ?? 0

  const topicCounts = stats ? (stats.per_topic || stats.topics || stats.by_topic || {}) : {}

  const hasUploadedFiles = selectedFiles.some(f => f.status === 'uploaded')
  const hasIdleFiles = selectedFiles.some(f => f.status === 'idle')

  return (
    <div className="h-full overflow-y-auto" style={{ background: 'var(--color-surface-2)' }}>
      <div className="max-w-4xl mx-auto px-5 py-6 space-y-5 animate-fade-in">
        {/* ── Header ── */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0"
              style={{ background: 'linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)', boxShadow: '0 3px 10px rgba(99,102,241,0.28)' }}>
              <BookOpen size={18} className="text-white" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">Knowledge Base</h2>
              <p className="text-[12px] text-slate-400 mt-px">Manage Robot Framework keywords and automation references used by RAG</p>
            </div>
          </div>
          <button
            onClick={loadStatsAndDocs}
            disabled={statsLoading || docsLoading}
            className="btn-ghost flex items-center gap-1.5 text-xs"
          >
            <RefreshCw size={13} className={(statsLoading || docsLoading) ? 'animate-spin' : ''} />
            Refresh
          </button>
        </div>

        {/* ── Segment Navigation ── */}
        <div className="flex gap-1 p-1 rounded-xl" style={{ background: 'rgba(15,23,42,0.05)' }}>
          {[
            { id: 'explore', label: 'Explore & Search' },
            { id: 'manage', label: 'Upload & Ingest' },
            { id: 'documents', label: 'Indexed Documents' },
          ].map(tab => (
            <button
              key={tab.id}
              onClick={() => setActiveSubTab(tab.id)}
              className="flex-1 py-2 px-3 rounded-lg text-[12.5px] font-semibold transition-all"
              style={{
                background: activeSubTab === tab.id ? '#fff' : 'transparent',
                color: activeSubTab === tab.id ? '#0F172A' : '#64748B',
                boxShadow: activeSubTab === tab.id ? '0 1px 4px rgba(15,23,42,0.10)' : 'none',
              }}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* ── Explore & Search Sub-tab ── */}
        {activeSubTab === 'explore' && (
          <div className="space-y-6 animate-fade-in">
            {/* Overall stats */}
            <div
              className="flex items-center justify-between p-4 rounded-lg bg-white border border-slate-200 shadow-sm"
            >
              <div className="flex items-center gap-6">
                <div className="flex items-center gap-3">
                  <div
                    className="w-10 h-10 rounded-lg flex items-center justify-center bg-[#0f6cbd]"
                  >
                    <Database size={18} className="text-white" />
                  </div>
                  <div>
                    <p className="text-[10px] text-slate-450 font-bold uppercase tracking-wider">Total Chunks</p>
                    {statsLoading
                      ? <div className="skeleton h-6 w-12 mt-1" />
                      : <p className="text-2xl font-black text-slate-800">{automationChunks}</p>}
                  </div>
                </div>

                <div className="h-8 w-px bg-slate-200" />

                <div className="flex items-center gap-3">
                  <div
                    className="w-10 h-10 rounded-xl flex items-center justify-center"
                    style={{ background: 'rgba(99,102,241,0.08)', border: '1px solid rgba(99,102,241,0.15)' }}
                  >
                    <BookOpen size={18} className="text-indigo-650" />
                  </div>
                  <div>
                    <p className="text-[10px] text-slate-450 font-bold uppercase tracking-wider">Total Documents</p>
                    {statsLoading
                      ? <div className="skeleton h-6 w-12 mt-1" />
                      : <p className="text-2xl font-black text-slate-800">{automationDocuments}</p>}
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2">
                {seedDone && (
                  <span className="flex items-center gap-1.5 text-xs text-emerald-600 font-semibold bg-emerald-50 px-2.5 py-1 rounded-full border border-emerald-100">
                    <CheckCircle size={12} />
                    Seeded Successfully
                  </span>
                )}
                <button
                  onClick={handleSeed}
                  disabled={seeding}
                  className="btn-primary disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-1.5 bg-indigo-600 text-white font-semibold py-2 px-4 rounded-xl shadow-md hover:bg-indigo-750 transition-all text-xs"
                >
                  {seeding ? (
                    <>
                      <Loader2 size={13} className="animate-spin" />
                      Seeding Core KB…
                    </>
                  ) : (
                    <>
                      <Database size={13} />
                      Seed Automation KB
                    </>
                  )}
                </button>
              </div>
            </div>

            {/* Seeding progress bar */}
            {seeding && seedProgress && (
              <div className="space-y-2 p-4 bg-white border border-slate-200 rounded-lg shadow-sm animate-fade-in">
                <div className="flex justify-between text-xs text-slate-500">
                  <span className="font-semibold truncate max-w-[250px] md:max-w-[400px]">Seeding: {seedProgress.file}</span>
                  <span className="text-indigo-650 font-bold text-xs">
                    {seedProgress.total > 0 ? `${seedProgress.current}/${seedProgress.total} (${seedProgress.percent}%)` : 'Scanning...'}
                  </span>
                </div>
                <div className="h-1.5 rounded-full overflow-hidden bg-slate-100">
                  <div
                    className="h-full bg-indigo-600 transition-all duration-200"
                    style={{ width: `${seedProgress.percent}%` }}
                  />
                </div>
              </div>
            )}

            {/* Topic Grid */}
            <div>
              <h3 className="text-xs font-bold uppercase tracking-widest text-slate-400 mb-3">
                Automation corpus
              </h3>
              <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                {Object.keys(TOPICS).map(topicId => {
                  const chunkCount = stats?.per_topic_chunks?.[topicId] ?? stats?.per_topic?.[topicId] ?? 0;
                  const docCount = stats?.per_topic_documents?.[topicId] ?? 0;
                  return (
                    <StatCard
                      key={topicId}
                      topic={topicId}
                      chunkCount={chunkCount}
                      docCount={docCount}
                      loading={statsLoading}
                    />
                  );
                })}
              </div>
            </div>

            {/* Search Section */}
            <div className="p-5 rounded-lg border border-slate-200 bg-white shadow-sm space-y-4">
              <div className="flex items-center gap-2 border-b pb-2">
                <Search size={16} className="text-indigo-650" />
                <h3 className="text-sm font-bold text-slate-700">
                  Semantic Search
                </h3>
              </div>

              <form onSubmit={handleSearch} className="space-y-3">
                <div className="flex flex-col md:flex-row gap-2">
                  <div className="flex-1 relative">
                    <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                    <input
                      type="text"
                      value={query}
                      onChange={e => setQuery(e.target.value)}
                      placeholder="Search Robot keywords, libraries, or test patterns..."
                      className="w-full pl-9 pr-4 py-2 border border-slate-200 rounded-lg text-sm outline-none focus:border-[#0f6cbd] bg-slate-50/50"
                    />
                  </div>

                  <div className="inline-flex items-center justify-center px-3 py-2 rounded-lg text-xs font-semibold text-[#0f6cbd] bg-[#eaf3fb] border border-[#c9e2f5]">
                    Robot Automation
                  </div>

                  <button
                    type="submit"
                    disabled={!query.trim() || searching}
                    className="btn-primary flex items-center justify-center gap-1.5 bg-indigo-600 text-white font-semibold py-2 px-4 rounded-xl hover:bg-indigo-750 disabled:opacity-40 disabled:cursor-not-allowed whitespace-nowrap text-sm"
                  >
                    {searching ? <Loader2 size={14} className="animate-spin" /> : <Search size={14} />}
                    Search
                  </button>
                </div>
              </form>

              {/* Search Results */}
              {searching && (
                <div className="space-y-2 mt-4">
                  {[1, 2].map(i => (
                    <div key={i} className="skeleton h-20 w-full rounded-xl" />
                  ))}
                </div>
              )}

              {results !== null && !searching && (
                <div className="space-y-3 mt-4">
                  {results.length === 0 ? (
                    <div className="flex flex-col items-center justify-center py-8 border border-slate-100 rounded-xl bg-slate-50/20">
                      <AlertCircle size={24} className="text-slate-450 mb-1.5" />
                      <p className="text-xs font-semibold text-slate-550">No chunks found matching your query</p>
                    </div>
                  ) : (
                    <>
                      <div className="flex items-center gap-1.5 pb-1 text-xs text-slate-450 font-medium">
                        <CheckCircle size={12} className="text-emerald-500" />
                        Found <span className="text-slate-800 font-bold">{results.length}</span> matching chunks
                      </div>
                      {results.map((r, i) => (
                        <ResultItem key={i} result={r} index={i} />
                      ))}
                    </>
                  )}
                </div>
              )}
            </div>
          </div>
        )}

        {/* ── Upload & Ingest Sub-tab ── */}
        {activeSubTab === 'manage' && (
          <div className="space-y-6 animate-fade-in">
            {/* Upload Zone */}
            <div className="p-5 rounded-lg border border-slate-200 bg-white shadow-sm space-y-4">
              <div className="flex items-center justify-between border-b pb-2">
                <h3 className="text-sm font-bold text-slate-700 flex items-center gap-1.5">
                  <Upload size={16} className="text-indigo-650" />
                  Upload Documents
                </h3>
              </div>

              <div
                onDragOver={e => {
                  e.preventDefault();
                  setDragActive(true);
                }}
                onDragLeave={() => setDragActive(false)}
                onDrop={e => {
                  e.preventDefault();
                  setDragActive(false);
                  handleFileChange(e.dataTransfer.files);
                }}
                className={`border-2 border-dashed rounded-lg p-8 flex flex-col items-center justify-center cursor-pointer transition-all ${
                  dragActive
                    ? 'border-indigo-500 bg-indigo-50/20'
                    : 'border-slate-250 hover:border-indigo-400 bg-slate-50/10'
                }`}
                onClick={() => document.getElementById('file-upload-input').click()}
              >
                <input
                  id="file-upload-input"
                  type="file"
                  multiple
                  className="hidden"
                  onChange={e => handleFileChange(e.target.files)}
                  accept=".pdf,.txt,.md,.docx,.py,.robot"
                  disabled={isUploading || isProcessing}
                />
                <Upload className="text-slate-400 mb-3" size={32} />
                <p className="text-sm font-semibold text-slate-700 mb-1">
                  Drag & drop files here, or click to browse
                </p>
                <p className="text-xs text-slate-450">
                  Supports PDF, TXT, MD, DOCX, Python (.py), Robot (.robot)
                </p>
              </div>

              {/* File list container */}
              {selectedFiles.length > 0 && (
                <div className="space-y-2 mt-4 border-t pt-4">
                  <div className="flex items-center justify-between">
                    <h4 className="text-xs font-bold text-slate-500 uppercase tracking-wider">
                      Selected Files ({selectedFiles.length})
                    </h4>
                    {hasIdleFiles && (
                      <button
                        onClick={triggerUpload}
                        disabled={isUploading}
                        className="btn-primary bg-indigo-600 text-white py-1 px-3 rounded-lg text-xs font-bold hover:bg-indigo-750 disabled:opacity-40"
                      >
                        {isUploading ? (
                          <span className="flex items-center gap-1">
                            <Loader2 size={10} className="animate-spin" />
                            Uploading...
                          </span>
                        ) : 'Upload to Temp'}
                      </button>
                    )}
                  </div>

                  <div className="space-y-1.5 max-h-60 overflow-y-auto pr-1">
                    {selectedFiles.map((file, i) => (
                      <div
                        key={i}
                        className="flex items-center justify-between p-3 rounded-xl border border-slate-100 bg-slate-50/50"
                      >
                        <div className="flex items-center gap-2.5 overflow-hidden">
                          <FileText size={16} className="text-indigo-500 flex-shrink-0" />
                          <div className="overflow-hidden">
                            <p className="text-xs font-semibold text-slate-750 truncate max-w-[250px] md:max-w-[400px]">
                              {file.name}
                            </p>
                            <p className="text-[10px] text-slate-450">
                              {(file.size / 1024).toFixed(1)} KB
                            </p>
                          </div>
                        </div>
                        
                        <div className="flex items-center gap-2">
                          {file.status === 'idle' && (
                            <span className="text-[10px] bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full font-medium">
                              Ready
                            </span>
                          )}
                          {file.status === 'uploading' && (
                            <span className="flex items-center gap-1 text-[10px] bg-indigo-50 text-indigo-650 px-2 py-0.5 rounded-full font-medium">
                              <Loader2 size={10} className="animate-spin" />
                              Uploading
                            </span>
                          )}
                          {file.status === 'uploaded' && (
                            <span className="flex items-center gap-1 text-[10px] bg-emerald-50 text-emerald-650 px-2 py-0.5 rounded-full font-medium">
                              <CheckCircle size={10} />
                              Uploaded
                            </span>
                          )}
                          {file.status === 'error' && (
                            <span className="flex items-center gap-1 text-[10px] bg-rose-50 text-rose-600 px-2 py-0.5 rounded-full font-medium" title={file.error}>
                              <AlertCircle size={10} />
                              Failed
                            </span>
                          )}
                          
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              removeFile(i);
                            }}
                            disabled={isUploading || isProcessing}
                            className="text-slate-450 hover:text-slate-600 p-1 rounded-lg hover:bg-slate-100 transition-colors"
                          >
                            <X size={14} />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Ingestion Parameters */}
            <div className="p-5 rounded-lg border border-slate-200 bg-white shadow-sm space-y-4">
              <h3 className="text-sm font-bold text-slate-700 flex items-center gap-1.5 border-b pb-2">
                <SlidersHorizontal size={15} className="text-indigo-650" />
                Chunking & Embedding Configuration
              </h3>
              
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {/* Topic selection */}
                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-slate-500">Destination Topic</label>
                  <div className="w-full px-3 py-2 rounded-lg text-xs font-semibold text-[#0f6cbd] bg-[#eaf3fb] border border-[#c9e2f5]">
                    Robot Automation
                  </div>
                </div>
                
                {/* Chunk Size */}
                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-slate-550 flex justify-between">
                    <span>Chunk Size</span>
                    <span className="text-indigo-650 font-bold">{chunkSize} chars</span>
                  </label>
                  <input
                    type="range"
                    min="100"
                    max="3000"
                    step="50"
                    value={chunkSize}
                    onChange={e => setChunkSize(parseInt(e.target.value))}
                    disabled={isProcessing}
                    className="w-full accent-indigo-650 h-1.5 bg-slate-100 rounded-lg appearance-none cursor-pointer"
                  />
                </div>

                {/* Chunk Overlap */}
                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-slate-550 flex justify-between">
                    <span>Chunk Overlap</span>
                    <span className="text-indigo-650 font-bold">{chunkOverlap} chars</span>
                  </label>
                  <input
                    type="range"
                    min="0"
                    max="1000"
                    step="20"
                    value={chunkOverlap}
                    onChange={e => setChunkOverlap(parseInt(e.target.value))}
                    disabled={isProcessing}
                    className="w-full accent-indigo-650 h-1.5 bg-slate-100 rounded-lg appearance-none cursor-pointer"
                  />
                </div>
              </div>

              <div className="flex justify-end pt-2">
                <button
                  onClick={startEmbedding}
                  disabled={!hasUploadedFiles || isProcessing}
                  className="btn-primary flex items-center gap-1.5 bg-emerald-600 text-white font-semibold py-2 px-5 rounded-xl shadow-md hover:bg-emerald-700 disabled:opacity-40 disabled:cursor-not-allowed transition-all text-xs"
                >
                  {isProcessing ? (
                    <>
                      <Loader2 size={13} className="animate-spin" />
                      Ingesting & Embedding…
                    </>
                  ) : (
                    <>
                      <Play size={11} fill="white" />
                      Start Embedding
                    </>
                  )}
                </button>
              </div>
            </div>

            {/* Ingestion progress (SSE) */}
            {(isProcessing || Object.keys(processStatus).length > 0) && (
              <div className="p-5 rounded-lg border border-slate-200 bg-white shadow-sm space-y-4">
                <div className="flex items-center justify-between border-b pb-2">
                  <h3 className="text-sm font-bold text-slate-700 flex items-center gap-1.5">
                    <Activity size={15} className="text-indigo-650" />
                    Embedding Status
                  </h3>
                  {isProcessing && (
                    <span className="flex items-center gap-1 text-xs text-indigo-650 font-medium">
                      <Loader2 size={12} className="animate-spin" />
                      Chunking, embedding and storing in ChromaDB...
                    </span>
                  )}
                </div>

                <div className="space-y-3.5">
                  {Object.entries(processStatus).map(([filename, stat]) => {
                    const percent = stat.total > 0 ? Math.round((stat.current / stat.total) * 100) : 0
                    return (
                      <div key={filename} className="space-y-1.5">
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-semibold text-slate-755 truncate max-w-[250px] md:max-w-[400px]">
                            {filename}
                          </span>
                          <span className="text-[10px] text-slate-500 bg-slate-50 px-2 py-0.5 rounded-full border border-slate-100 font-medium">
                            {stat.status === 'pending' && 'Waiting...'}
                            {stat.status === 'processing' && `Processing chunk ${stat.current}/${stat.total}`}
                            {stat.status === 'done' && `Completed (${stat.total} chunks)`}
                            {stat.status === 'error' && `Error: ${stat.errorMsg}`}
                          </span>
                        </div>
                        
                        {stat.status !== 'pending' && (
                          <div className="h-1.5 w-full bg-slate-100 rounded-full overflow-hidden">
                            <div
                              className={`h-full rounded-full transition-all duration-300 ${
                                stat.status === 'error'
                                  ? 'bg-rose-500'
                                  : stat.status === 'done'
                                  ? 'bg-emerald-500'
                                  : 'bg-indigo-600'
                              }`}
                              style={{ width: `${percent}%` }}
                            />
                          </div>
                        )}
                      </div>
                    )
                  })}
                </div>

                {overallSummary && (
                  <div className="p-3 bg-emerald-50/50 border border-emerald-100 rounded-xl flex items-center gap-2 text-xs text-emerald-800">
                    <CheckCircle size={16} className="text-emerald-600 flex-shrink-0" />
                    <div>
                      <span className="font-bold">Embedding Completed!</span> Successfully processed{' '}
                      <span className="font-bold">{overallSummary.total_files}</span> files, producing{' '}
                      <span className="font-bold">{overallSummary.total_chunks}</span> embedding vectors for topic:{' '}
                      <span className="font-bold uppercase tracking-wider text-indigo-650">
                        {TOPICS[selectedTopic]?.name || selectedTopic}
                      </span>.
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* ── Documents List Sub-tab ── */}
        {activeSubTab === 'documents' && (
          <div className="space-y-6 animate-fade-in">
            {/* Filter / Search Bar */}
            <div className="p-4 rounded-lg border border-slate-200 bg-white shadow-sm flex flex-col md:flex-row gap-3">
              <div className="flex-1 relative">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={docSearchQuery}
                  onChange={e => setDocSearchQuery(e.target.value)}
                  placeholder="Filter documents by name..."
                  className="w-full pl-9 pr-4 py-2 border border-slate-200 rounded-xl text-xs outline-none focus:border-indigo-400 bg-slate-50/50"
                />
              </div>

              <div className="md:w-48 px-3 py-2 rounded-lg text-xs font-semibold text-[#0f6cbd] bg-[#eaf3fb] border border-[#c9e2f5] text-center">
                Robot Automation
              </div>
            </div>

            {/* Documents Table / List */}
            <div className="p-5 rounded-lg border border-slate-200 bg-white shadow-sm space-y-4">
              <div className="flex items-center justify-between border-b pb-2">
                <h3 className="text-sm font-bold text-slate-700 flex items-center gap-1.5">
                  <BookOpen size={16} className="text-indigo-650" />
                  Indexed Documents ({filteredDocuments.length})
                </h3>
              </div>

              {docsLoading ? (
                <div className="space-y-3 py-6">
                  {[1, 2, 3].map(i => (
                    <div key={i} className="skeleton h-12 w-full rounded-xl" />
                  ))}
                </div>
              ) : filteredDocuments.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-12 border border-slate-100 rounded-xl bg-slate-50/20">
                  <AlertCircle size={32} className="text-slate-400 mb-2" />
                  <p className="text-sm font-semibold text-slate-550">No documents indexed in this topic</p>
                  <p className="text-xs text-slate-400 mt-1">Upload files or seed system knowledge base to start.</p>
                </div>
              ) : (
                <div className="space-y-2">
                  {buildDirectoryTree(filteredDocuments).map((node, idx) => (
                    <FolderNode
                      key={idx}
                      node={node}
                      onView={handleViewDocument}
                      onDownload={handleDownloadDocument}
                    />
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

      </div>

      {/* ── Document Content Viewer Modal ── */}
      {viewingDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-fade-in">
          <div className="relative w-full max-w-3xl bg-white rounded-lg shadow-xl flex flex-col max-h-[85vh] overflow-hidden border border-slate-200 animate-scale-in">
            {/* Header */}
            <div className="flex items-center justify-between p-4 border-b border-slate-100 bg-slate-50/50">
              <div className="flex items-center gap-2 overflow-hidden pr-4">
                <FileText size={18} className="text-indigo-600 flex-shrink-0" />
                <h3 className="text-sm font-bold text-slate-800 truncate" title={viewingDoc.source}>
                  {viewingDoc.source}
                </h3>
              </div>
              <button
                onClick={() => setViewingDoc(null)}
                className="p-1 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
              >
                <X size={16} />
              </button>
            </div>

            {/* Content Area */}
            <div className="flex-1 overflow-y-auto p-5 min-h-[200px]">
              {loadingContent ? (
                <div className="flex flex-col items-center justify-center h-full py-12 gap-3">
                  <Loader2 className="animate-spin text-indigo-600" size={24} />
                  <p className="text-xs text-slate-500 font-medium">Loading document content...</p>
                </div>
              ) : (
                <div className="font-mono text-xs text-slate-700 bg-slate-50/50 p-4 rounded-xl border border-slate-100 whitespace-pre-wrap leading-relaxed">
                  {viewingDoc.content || "Empty document"}
                </div>
              )}
            </div>

            {/* Footer */}
            <div className="flex items-center justify-end gap-2 p-4 border-t border-slate-100 bg-slate-50/50">
              <button
                onClick={() => setViewingDoc(null)}
                className="px-4 py-2 text-xs font-semibold text-slate-550 hover:text-slate-755 transition-colors"
              >
                Close
              </button>
              <button
                onClick={() => handleDownloadDocument(viewingDoc)}
                className="btn-primary flex items-center gap-1.5 bg-emerald-600 text-white font-semibold py-2 px-4 rounded-xl shadow-md hover:bg-emerald-700 transition-all text-xs"
              >
                <Download size={12} />
                Download File
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
