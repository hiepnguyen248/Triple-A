import { useState, useRef, useEffect, useContext, useCallback } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
  Send, Trash2, Bot, User, Copy, Check, ToggleLeft, ToggleRight,
  Zap, Database, Wrench, GitBranch, ShieldCheck, Server, FileText,
} from 'lucide-react'
import { AppContext, ToastContext } from '../../App.jsx'
import { streamChat, generateSessionId } from '../../utils/api.js'

/* ─── Hint cards ─────────────────────────────────────────── */
const HINT_CARDS = [
  { icon: Zap,         color: '#0F6CBD', bg: 'rgba(15,108,189,0.08)',   label: 'Test case',  q: 'Convert a Codebeamer test item into a traceable Robot Framework test case.' },
  { icon: Wrench,      color: '#D97706', bg: 'rgba(217,119,6,0.08)',    label: 'Keyword',    q: 'Create a reusable Robot Framework keyword for a UDS diagnostic session.' },
  { icon: ShieldCheck, color: '#059669', bg: 'rgba(5,150,105,0.08)',    label: 'Quality',    q: 'Review a Robot Framework script for missing keywords and traceability risks.' },
  { icon: GitBranch,   color: '#6366F1', bg: 'rgba(99,102,241,0.08)',   label: 'Jenkins',    q: 'Show a Jenkins pipeline pattern for running Robot Framework tests.' },
  { icon: Database,    color: '#DC2626', bg: 'rgba(220,38,38,0.08)',    label: 'RAG source', q: 'How should a Robot keyword library be documented for accurate RAG retrieval?' },
  { icon: Server,      color: '#64748B', bg: 'rgba(100,116,139,0.08)',  label: 'Debug',      q: 'Help diagnose a failing Robot Framework automation run from its console output.' },
]

/* ─── Code block with copy ───────────────────────────────── */
function CodeBlock({ children, className }) {
  const [copied, setCopied] = useState(false)
  const code = String(children).replace(/\n$/, '')
  const language = className?.replace('language-', '') || 'text'
  const displayLanguage = language.charAt(0).toUpperCase() + language.slice(1)

  const handleCopy = () => {
    navigator.clipboard.writeText(code)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="relative my-3 rounded-xl overflow-hidden" style={{ border: '1px solid var(--color-border)', boxShadow: 'var(--shadow-sm)' }}>
      <div className="flex items-center justify-between px-4 py-2" style={{ background: 'var(--color-surface-2)', borderBottom: '1px solid var(--color-border)' }}>
        <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wide">{displayLanguage}</span>
        <button
          onClick={handleCopy}
          className="flex items-center gap-1.5 text-[11px] font-semibold px-2.5 py-1 rounded-md transition-all"
          style={copied
            ? { background: 'rgba(5,150,105,0.1)', color: '#059669' }
            : { background: 'transparent', color: '#64748B' }}
          onMouseEnter={e => { if (!copied) { e.currentTarget.style.background = 'rgba(15,108,189,0.08)'; e.currentTarget.style.color = '#0F6CBD' }}}
          onMouseLeave={e => { if (!copied) { e.currentTarget.style.background = 'transparent'; e.currentTarget.style.color = '#64748B' }}}
        >
          {copied ? <><Check size={11} /> Copied!</> : <><Copy size={11} /> Copy</>}
        </button>
      </div>
      <pre className="m-0 p-4 overflow-x-auto text-[12.5px] leading-6 font-mono"
        style={{ background: '#FAFBFC', color: '#334155' }}>
        <code>{code}</code>
      </pre>
    </div>
  )
}

/* ─── Markdown renderer ──────────────────────────────────── */
function MarkdownContent({ content }) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      className="prose-ai"
      components={{
        code({ node, className, children, ...props }) {
          const match = /language-(\w+)/.exec(className || '')
          const inline = !match
          if (inline) {
            return (
              <code
                style={{
                  background: 'rgba(15,108,189,0.08)',
                  color: '#0F6CBD',
                  padding: '0.15em 0.45em',
                  borderRadius: '0.35em',
                  fontFamily: "'JetBrains Mono', monospace",
                  fontSize: '0.84em',
                  border: '1px solid rgba(15,108,189,0.14)',
                }}
                {...props}
              >
                {children}
              </code>
            )
          }
          return <CodeBlock className={className}>{children}</CodeBlock>
        },
        pre({ children }) { return <>{children}</> },
      }}
    >
      {content}
    </ReactMarkdown>
  )
}

/* ─── Typing indicator ───────────────────────────────────── */
function TypingIndicator() {
  return (
    <div className="flex items-start gap-3 animate-fade-in">
      <div className="w-8 h-8 rounded-xl flex items-center justify-center flex-shrink-0"
        style={{ background: 'var(--gradient-primary)', boxShadow: '0 2px 8px rgba(15,108,189,0.28)' }}>
        <Bot size={14} className="text-white" />
      </div>
      <div className="flex items-center gap-2 px-4 py-3 rounded-2xl"
        style={{ background: 'var(--color-accent-light)', border: '1px solid rgba(15,108,189,0.2)' }}>
        <span className="text-xs font-semibold text-[#0f6cbd]">Thinking</span>
        <span className="inline-flex items-center gap-1">
          <span className="typing-dot" />
          <span className="typing-dot" />
          <span className="typing-dot" />
        </span>
      </div>
    </div>
  )
}

/* ─── Sources Panel ───────────────────────────────────────── */
function SourcesPanel({ sources }) {
  if (!sources || sources.length === 0) return null

  return (
    <div className="mt-3 pt-2.5 space-y-1.5" style={{ borderTop: '1px solid var(--color-border)' }}>
      <p className="text-[10px] font-bold uppercase tracking-widest flex items-center gap-1" style={{ color: '#6366F1' }}>
        <Database size={9} /> Retrieved Sources ({sources.length})
      </p>
      <div className="flex flex-wrap gap-1.5">
        {sources.map((src, i) => {
          const matchPercent = src.similarity ? Math.round(src.similarity * 100) : 0
          return (
            <div
              key={i}
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-medium"
              style={{ background: 'var(--color-surface-2)', border: '1px solid var(--color-border)', color: '#475569' }}
              title={`Topic: ${src.topic} | Similarity: ${matchPercent}%`}
            >
              <FileText size={9} style={{ color: '#94A3B8' }} />
              <span className="truncate max-w-[150px] font-semibold text-slate-700">{src.source}</span>
              {matchPercent > 0 && (
                <span className="text-[9px] px-1 rounded font-bold ml-0.5"
                  style={{ background: 'rgba(99,102,241,0.1)', color: '#6366F1' }}>
                  {matchPercent}%
                </span>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}

/* ─── Single message ─────────────────────────────────────── */
function ChatMessage({ role, content, isStreaming, sources }) {
  const isUser = role === 'user'

  if (isUser) {
    return (
      <div className="flex justify-end animate-fade-in-up">
        <div className="flex items-start gap-2.5 max-w-[75%]">
          <div
            className="px-4 py-3 rounded-2xl rounded-tr-sm text-sm leading-relaxed text-white"
            style={{
              background: 'var(--gradient-primary)',
              boxShadow: '0 2px 10px rgba(15,108,189,0.22)',
            }}
          >
            {content}
          </div>
          <div
            className="w-8 h-8 rounded-xl flex items-center justify-center flex-shrink-0"
            style={{ background: 'var(--color-accent-light)', border: '1px solid rgba(15,108,189,0.2)' }}
          >
            <User size={14} style={{ color: '#0F6CBD' }} />
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="flex items-start gap-3 animate-fade-in-up">
      <div
        className="w-8 h-8 rounded-xl flex items-center justify-center flex-shrink-0"
        style={{ background: 'var(--gradient-primary)', boxShadow: '0 2px 8px rgba(15,108,189,0.25)' }}
      >
        <Bot size={14} className="text-white" />
      </div>
      <div
        className={`px-4 py-3 rounded-2xl rounded-tl-sm text-sm flex-1 min-w-0 ${isStreaming ? 'streaming-cursor' : ''}`}
        style={{
          background: '#fff',
          border: '1px solid var(--color-border)',
          boxShadow: 'var(--shadow-sm)',
        }}
      >
        <MarkdownContent content={content} />
        <SourcesPanel sources={sources} />
      </div>
    </div>
  )
}

/* ─── Welcome screen ──────────────────────────────────── */
function WelcomeScreen({ onSend }) {
  return (
    <div className="flex flex-col h-full px-4 md:px-6 py-6 animate-fade-in" style={{ background: 'var(--color-surface-2)' }}>
      {/* Hero */}
      <div className="text-center pt-4 pb-6">
        <div className="relative inline-flex mb-4">
          <div style={{
            position: 'absolute', inset: '-10px', borderRadius: '50%',
            background: 'radial-gradient(circle, rgba(15,108,189,0.14) 0%, transparent 70%)',
          }} />
          <div
            className="w-14 h-14 rounded-2xl flex items-center justify-center animate-float"
            style={{ background: 'var(--gradient-primary)', boxShadow: '0 4px 16px rgba(15,108,189,0.32)' }}
          >
            <Bot size={26} className="text-white" />
          </div>
        </div>
        <h2 className="text-lg font-bold text-slate-800 mb-1.5">Automation Assistant</h2>
        <p className="text-slate-400 text-[13px] max-w-lg mx-auto leading-relaxed">
          Ask about Robot Framework scripts, Codebeamer test cases, RAG keywords, or Jenkins execution.
        </p>
      </div>

      {/* Hint grid */}
      <div className="flex-1 flex items-center justify-center min-h-0">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 w-full" style={{ maxWidth: 780 }}>
          {HINT_CARDS.map((card, i) => {
            const Icon = card.icon
            return (
              <button
                key={i}
                onClick={() => onSend(card.q)}
                className="text-left p-4 rounded-xl transition-all group flex flex-col animate-fade-in-up"
                style={{
                  background: '#fff',
                  border: '1px solid var(--color-border)',
                  boxShadow: 'var(--shadow-xs)',
                  animationDelay: `${i * 55}ms`,
                }}
                onMouseEnter={e => {
                  e.currentTarget.style.borderColor = card.color + '50'
                  e.currentTarget.style.boxShadow = `0 4px 16px ${card.color}18`
                  e.currentTarget.style.transform = 'translateY(-2px)'
                }}
                onMouseLeave={e => {
                  e.currentTarget.style.borderColor = 'var(--color-border)'
                  e.currentTarget.style.boxShadow = 'var(--shadow-xs)'
                  e.currentTarget.style.transform = 'translateY(0)'
                }}
              >
                <div className="flex items-center gap-2.5 mb-3">
                  <div
                    className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0"
                    style={{ background: card.bg, border: `1px solid ${card.color}28` }}
                  >
                    <Icon size={15} style={{ color: card.color }} />
                  </div>
                  <span className="text-[11px] font-bold uppercase tracking-wide" style={{ color: card.color }}>
                    {card.label}
                  </span>
                </div>
                <p className="text-[12.5px] text-slate-500 group-hover:text-slate-700 transition-colors leading-relaxed">
                  {card.q}
                </p>
              </button>
            )
          })}
        </div>
      </div>
    </div>
  )
}

/* ─── ChatTab ────────────────────────────────────────────── */
export default function ChatTab() {
  const { model } = useContext(AppContext)
  const { showToast } = useContext(ToastContext)

  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)
  const [useRag, setUseRag] = useState(true)
  const [sessionId] = useState(() => generateSessionId())

  const messagesEndRef = useRef(null)
  const textareaRef    = useRef(null)
  const abortRef       = useRef(false)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleInputChange = (e) => {
    setInput(e.target.value)
    const ta = e.target
    ta.style.height = 'auto'
    ta.style.height = Math.min(ta.scrollHeight, 160) + 'px'
  }

  const sendMessage = useCallback(async (text) => {
    const msg = (text || input).trim()
    if (!msg || isStreaming) return

    setInput('')
    if (textareaRef.current) textareaRef.current.style.height = '32px'

    const userMsg = { role: 'user', content: msg, id: Date.now() }
    setMessages(prev => [...prev, userMsg])
    setIsStreaming(true)
    abortRef.current = false

    const assistantId = Date.now() + 1
    let messageCreated = false

    await streamChat(
      { message: msg, session_id: sessionId, use_rag: useRag, model },
      (chunk) => {
        if (abortRef.current) return
        if (!messageCreated) {
          messageCreated = true
          setMessages(prev => [...prev, { role: 'assistant', content: chunk, id: assistantId, isStreaming: true, sources: [] }])
        } else {
          setMessages(prev =>
            prev.map(m => m.id === assistantId ? { ...m, content: m.content + chunk } : m)
          )
        }
      },
      () => {
        if (!messageCreated) {
          messageCreated = true
          setMessages(prev => [
            ...prev,
            { role: 'assistant', content: 'No response was returned by the LLM service. Please check Ollama/model status and try again.', id: assistantId, isStreaming: false, sources: [] },
          ])
        } else {
          setMessages(prev =>
            prev.map(m => m.id === assistantId ? { ...m, isStreaming: false } : m)
          )
        }
        setIsStreaming(false)
      },
      (err) => {
        showToast(`Error: ${err}`, 'error')
        const errorContent = `Chat error: ${err || 'Unable to stream a response.'}`
        if (!messageCreated) {
          messageCreated = true
          setMessages(prev => [...prev, { role: 'assistant', content: errorContent, id: assistantId, isStreaming: false, sources: [] }])
        } else {
          setMessages(prev =>
            prev.map(m => m.id === assistantId ? { ...m, content: errorContent, isStreaming: false } : m)
          )
        }
        setIsStreaming(false)
      },
      (sources) => {
        if (abortRef.current) return
        if (!messageCreated) {
          messageCreated = true
          setMessages(prev => [...prev, { role: 'assistant', content: '', id: assistantId, isStreaming: true, sources }])
        } else {
          setMessages(prev =>
            prev.map(m => m.id === assistantId ? { ...m, sources } : m)
          )
        }
      }
    )
  }, [input, isStreaming, sessionId, useRag, model, showToast])

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  const clearHistory = () => {
    setMessages([])
    showToast('Chat history cleared', 'info')
  }

  const isEmpty = messages.length === 0

  return (
    <div className="flex flex-col h-full">
      {/* Messages / Welcome area */}
      <div className="flex-1 overflow-y-auto min-h-0" style={{ background: 'var(--color-surface-2)' }}>
        {isEmpty ? (
          <WelcomeScreen onSend={sendMessage} />
        ) : (
          <div className="max-w-4xl mx-auto px-5 py-6 space-y-5">
            {messages.map((msg) => (
              <ChatMessage
                key={msg.id}
                role={msg.role}
                content={msg.content}
                isStreaming={msg.isStreaming}
                sources={msg.sources}
              />
            ))}
            {isStreaming && messages[messages.length - 1]?.role === 'user' && <TypingIndicator />}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input bar */}
      <div
        className="flex-shrink-0 px-4 md:px-5 py-3"
        style={{
          background: '#fff',
          borderTop: '1px solid var(--color-border)',
          boxShadow: '0 -2px 10px rgba(15,23,42,0.04)',
        }}
      >
        <div className="max-w-4xl mx-auto">
          <div
            className="flex items-end gap-2 px-3 py-2.5 rounded-2xl transition-all"
            style={{
              background: 'var(--color-surface-2)',
              border: '1.5px solid var(--color-border)',
            }}
            onFocusCapture={e => {
              e.currentTarget.style.borderColor = 'var(--color-accent)'
              e.currentTarget.style.boxShadow = 'var(--shadow-glow)'
              e.currentTarget.style.background = '#fff'
            }}
            onBlurCapture={e => {
              if (!e.currentTarget.contains(e.relatedTarget)) {
                e.currentTarget.style.borderColor = 'var(--color-border)'
                e.currentTarget.style.boxShadow = 'none'
                e.currentTarget.style.background = 'var(--color-surface-2)'
              }
            }}
          >
            <div
              className="hidden sm:flex w-7 h-7 rounded-lg items-center justify-center flex-shrink-0 mb-0.5"
              style={{ background: 'var(--gradient-primary)' }}
            >
              <Bot size={13} className="text-white" />
            </div>

            <textarea
              ref={textareaRef}
              value={input}
              onChange={handleInputChange}
              onKeyDown={handleKeyDown}
              placeholder="Ask about Robot Framework, Jenkins, Codebeamer..."
              aria-label="Ask about Robot Framework, Jenkins, Codebeamer, or automation topics"
              disabled={isStreaming}
              rows={1}
              className="flex-1 bg-transparent text-[13.5px] text-slate-700 placeholder-slate-400 outline-none resize-none leading-relaxed py-1.5 min-h-[32px]"
              style={{ maxHeight: '120px' }}
            />

            {/* RAG toggle */}
            <button
              type="button"
              onClick={() => setUseRag(r => !r)}
              className="flex items-center gap-1.5 text-xs px-2.5 py-1.5 rounded-xl transition-all flex-shrink-0 font-semibold"
              style={{
                background: useRag ? 'var(--color-accent-light)' : 'transparent',
                border: `1px solid ${useRag ? 'rgba(15,108,189,0.25)' : 'var(--color-border)'}`,
                color: useRag ? '#0F6CBD' : '#94A3B8',
                minHeight: '34px',
              }}
              aria-label={useRag ? 'Disable RAG context' : 'Enable RAG context'}
              aria-pressed={useRag}
              title={useRag ? 'RAG On — click to disable' : 'RAG Off — click to enable'}
            >
              {useRag ? <ToggleRight size={15} /> : <ToggleLeft size={15} />}
              <span className="hidden sm:inline">RAG</span>
            </button>

            {/* Clear */}
            {!isEmpty && (
              <button
                type="button"
                onClick={clearHistory}
                className="w-8 h-8 rounded-xl flex items-center justify-center flex-shrink-0 transition-all"
                style={{ background: 'rgba(220,38,38,0.07)', border: '1px solid rgba(220,38,38,0.14)', color: '#DC2626' }}
                onMouseEnter={e => { e.currentTarget.style.background = 'rgba(220,38,38,0.12)' }}
                onMouseLeave={e => { e.currentTarget.style.background = 'rgba(220,38,38,0.07)' }}
                aria-label="Clear chat history"
                title="Clear history"
              >
                <Trash2 size={13} />
              </button>
            )}

            {/* Send */}
            <button
              type="button"
              onClick={() => sendMessage()}
              disabled={!input.trim() || isStreaming}
              className="w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0 transition-all disabled:opacity-30 disabled:cursor-not-allowed"
              style={{
                background: input.trim() && !isStreaming ? 'var(--gradient-primary)' : 'var(--color-surface-3)',
                boxShadow: input.trim() && !isStreaming ? '0 2px 8px rgba(15,108,189,0.28)' : 'none',
              }}
              aria-label="Send message"
              title="Send message"
            >
              <Send size={14} className="text-white" />
            </button>
          </div>

          <p className="text-center text-[10px] text-slate-400 mt-2">
            Review generated scripts before execution. RAG sources can be incomplete.
          </p>
        </div>
      </div>
    </div>
  )
}
