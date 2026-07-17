/**
 * utils/api.js — API client for RF Test Script Generator.
 * Handles auth, Codebeamer, Generator, Jenkins, Knowledge Base calls.
 */

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

/* ─── Auth Helpers ─────────────────────────────────────────── */

export function getAuthHeader() {
  const token = localStorage.getItem('token')
  return token ? { 'Authorization': `Bearer ${token}` } : {}
}

export async function register(username, password) {
  const res = await fetch(`${BASE_URL}/api/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Registration failed')
  }
  return res.json()
}

export async function login(username, password) {
  const params = new URLSearchParams()
  params.append('username', username)
  params.append('password', password)
  const res = await fetch(`${BASE_URL}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: params,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Login failed')
  }
  return res.json()
}

export async function getMe() {
  const res = await fetch(`${BASE_URL}/api/auth/me`, { headers: getAuthHeader() })
  if (!res.ok) throw new Error('Failed to retrieve user profile')
  return res.json()
}

/* Administration */

export async function getAdminUsers() {
  const res = await fetch(`${BASE_URL}/api/admin/users`, { headers: getAuthHeader() })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Failed to load users')
  }
  return res.json()
}

export async function updateAdminUserRole(userId, role) {
  const res = await fetch(`${BASE_URL}/api/admin/users/${encodeURIComponent(userId)}/role`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
    body: JSON.stringify({ role }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Failed to update role')
  }
  return res.json()
}

export async function getRuntimeConfig() {
  const res = await fetch(`${BASE_URL}/api/admin/runtime-config`, { headers: getAuthHeader() })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Failed to load runtime configuration')
  }
  return res.json()
}

export async function updateRuntimeConfig(config) {
  const res = await fetch(`${BASE_URL}/api/admin/runtime-config`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
    body: JSON.stringify(config),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Failed to update runtime configuration')
  }
  return res.json()
}

export async function checkOllamaConnection() {
  const res = await fetch(`${BASE_URL}/api/admin/ollama/check`, { method: 'POST', headers: getAuthHeader() })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Ollama check failed')
  }
  return res.json()
}

export async function checkExaCodeConnection() {
  const res = await fetch(`${BASE_URL}/api/admin/exa-code/check`, { method: 'POST', headers: getAuthHeader() })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Exa Code check failed')
  }
  return res.json()
}

export async function checkExacodeConnection() {
  const res = await fetch(`${BASE_URL}/api/admin/exacode/check`, { method: 'POST', headers: getAuthHeader() })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'LGE EXACODE connection test failed')
  }
  return res.json()
}

export async function getDashboardStats() {
  const res = await fetch(`${BASE_URL}/api/admin/dashboard-stats`, { headers: getAuthHeader() })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Failed to load dashboard statistics')
  }
  return res.json()
}


/* ─── SSE Helper ─────────────────────────────────────────────── */

async function streamSSE(response, onEvent) {
  if (!response.body) {
    throw new Error('Streaming response is not available in this browser')
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop()
    for (const line of lines) {
      if (!line.trim() || !line.startsWith('data: ')) continue
      const data = line.slice(6).trim()
      try { onEvent(JSON.parse(data)) } catch { /* skip */ }
    }
  }
}

/* ─── Codebeamer ─────────────────────────────────────────────── */

export async function codebeamerConnect({ base_url, username, password }) {
  const res = await fetch(`${BASE_URL}/api/codebeamer/connect`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
    body: JSON.stringify({ base_url, username, password }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Connection failed')
  }
  return res.json()
}

export async function codebeamerStatus() {
  const res = await fetch(`${BASE_URL}/api/codebeamer/status`, { headers: getAuthHeader() })
  if (!res.ok) throw new Error('Failed to get status')
  return res.json()
}

export async function codebeamerDisconnect() {
  const res = await fetch(`${BASE_URL}/api/codebeamer/disconnect`, {
    method: 'POST', headers: getAuthHeader()
  })
  if (!res.ok) throw new Error('Disconnect failed')
  return res.json()
}

export async function getProjects() {
  const res = await fetch(`${BASE_URL}/api/codebeamer/projects`, { headers: getAuthHeader() })
  if (!res.ok) throw new Error('Failed to fetch projects')
  return res.json()
}

export async function getTrackers(projectId) {
  const res = await fetch(`${BASE_URL}/api/codebeamer/projects/${projectId}/trackers`, { headers: getAuthHeader() })
  if (!res.ok) throw new Error('Failed to fetch trackers')
  return res.json()
}

export async function getTrackerItems(trackerId, page = 1, pageSize = 50) {
  const res = await fetch(
    `${BASE_URL}/api/codebeamer/trackers/${trackerId}/items?page=${page}&page_size=${pageSize}`,
    { headers: getAuthHeader() }
  )
  if (!res.ok) throw new Error('Failed to fetch tracker items')
  return res.json()
}

export async function fetchItems(itemIds) {
  const res = await fetch(`${BASE_URL}/api/codebeamer/items/fetch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
    body: JSON.stringify({ item_ids: itemIds }),
  })
  if (!res.ok) throw new Error('Failed to fetch item details')
  return res.json()
}

/* ─── Generator ─────────────────────────────────────────────── */

export async function generateScript({ testItems, suiteName, model, topKKeywords, oem, projectType, runDryrun }, onEvent) {
  const response = await fetch(`${BASE_URL}/api/generator/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
    body: JSON.stringify({
      test_items: testItems,
      suite_name: suiteName || 'Generated Test Suite',
      model: model || 'qwen3.5:4b',
      top_k_keywords: topKKeywords || 20,
      oem: oem || null,
      project_type: projectType || null,
      run_dryrun: Boolean(runDryrun),
    }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({ detail: response.statusText }))
    throw new Error(err.detail || 'Generation failed')
  }
  await streamSSE(response, onEvent)
}

export async function validateScript({ content, expectedTestCount = 0, runDryrun = false }) {
  const res = await fetch(`${BASE_URL}/api/generator/validate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
    body: JSON.stringify({
      content,
      expected_test_count: expectedTestCount,
      run_dryrun: runDryrun,
    }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Validation failed')
  }
  return res.json()
}

export async function saveScript({ content, scriptName, outputDir }) {
  const res = await fetch(`${BASE_URL}/api/generator/save`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
    body: JSON.stringify({ content, script_name: scriptName, output_dir: outputDir }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Save failed')
  }
  return res.json()
}

export async function listScripts(scriptsDir) {
  const params = scriptsDir ? `?scripts_dir=${encodeURIComponent(scriptsDir)}` : ''
  const res = await fetch(`${BASE_URL}/api/generator/scripts${params}`, { headers: getAuthHeader() })
  if (!res.ok) throw new Error('Failed to list scripts')
  return res.json()
}

async function downloadBlob(url, fallbackName) {
  const res = await fetch(url, { headers: getAuthHeader() })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || `Download failed: ${res.status}`)
  }

  const blob = await res.blob()
  const objectUrl = URL.createObjectURL(blob)
  const a = document.createElement('a')
  const disposition = res.headers.get('Content-Disposition') || ''
  const match = /filename="?([^"]+)"?/i.exec(disposition)
  a.href = objectUrl
  a.download = match?.[1] || fallbackName || ''
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(objectUrl)
}

export async function downloadScript(scriptPath, scriptsDir) {
  const params = new URLSearchParams()
  if (scriptsDir) params.set('scripts_dir', scriptsDir)
  const url = `${BASE_URL}/api/generator/download/${encodeURIComponent(scriptPath)}?${params}`
  await downloadBlob(url, scriptPath?.split(/[\\/]/).pop() || 'script.robot')
}

export async function browseDirectory(path = '.') {
  const res = await fetch(`${BASE_URL}/api/generator/browse`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
    body: JSON.stringify({ path }),
  })
  if (!res.ok) throw new Error('Failed to browse directory')
  return res.json()
}

/* ─── Jenkins ────────────────────────────────────────────────── */

export async function jenkinsConnect({ base_url, username, api_token }) {
  const res = await fetch(`${BASE_URL}/api/jenkins/connect`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
    body: JSON.stringify({ base_url, username, api_token }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Connection failed')
  }
  return res.json()
}

export async function jenkinsStatus() {
  const res = await fetch(`${BASE_URL}/api/jenkins/status`, { headers: getAuthHeader() })
  if (!res.ok) throw new Error('Failed to get Jenkins status')
  return res.json()
}

export async function jenkinsDisconnect() {
  const res = await fetch(`${BASE_URL}/api/jenkins/disconnect`, {
    method: 'POST', headers: getAuthHeader()
  })
  if (!res.ok) throw new Error('Disconnect failed')
  return res.json()
}

export async function getJenkinsJobs() {
  const res = await fetch(`${BASE_URL}/api/jenkins/jobs`, { headers: getAuthHeader() })
  if (!res.ok) throw new Error('Failed to fetch jobs')
  return res.json()
}

export async function triggerBuild({ jobName, parameters }) {
  const res = await fetch(`${BASE_URL}/api/jenkins/trigger`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
    body: JSON.stringify({ job_name: jobName, parameters: parameters || null }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Build trigger failed')
  }
  return res.json()
}

export async function getBuildStatus(jobName, buildNumber) {
  const res = await fetch(`${BASE_URL}/api/jenkins/jobs/${jobName}/builds/${buildNumber}/status`, {
    headers: getAuthHeader()
  })
  if (!res.ok) throw new Error('Failed to get build status')
  return res.json()
}

export async function streamJenkinsLog({ jobName, buildNumber, start = 0 }, onEvent) {
  const response = await fetch(
    `${BASE_URL}/api/jenkins/jobs/${jobName}/builds/${buildNumber}/log?start=${start}`,
    { headers: getAuthHeader() }
  )
  if (!response.ok) throw new Error('Failed to connect to log stream')
  await streamSSE(response, onEvent)
}

/* ─── Knowledge Base ─────────────────────────────────────────── */

export async function getKnowledgeStats() {
  const res = await fetch(`${BASE_URL}/api/knowledge/stats`, { headers: getAuthHeader() })
  if (!res.ok) throw new Error('Failed to fetch knowledge stats')
  return res.json()
}

export async function getIndexedDocuments() {
  const res = await fetch(`${BASE_URL}/api/knowledge/documents`, { headers: getAuthHeader() })
  if (!res.ok) throw new Error('Failed to fetch indexed documents')
  return res.json()
}

export async function seedKnowledge({ force = false, directory = null } = {}, onProgress, onDone, onError) {
  try {
    const response = await fetch(`${BASE_URL}/api/knowledge/seed`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
      body: JSON.stringify({ force, directory }),
    })
    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: response.statusText }))
      onError?.(err.detail || 'Seeding failed'); return
    }
    await streamSSE(response, (event) => {
      onProgress?.(event)
      if (event.type === 'complete') onDone?.(event)
      else if (event.type === 'error') onError?.(event.message || 'Error')
    })
    onDone?.()
  } catch (err) {
    onError?.(err.message || 'Network error')
  }
}

export async function uploadFiles(files) {
  const formData = new FormData()
  for (const file of files) formData.append('files', file)
  const res = await fetch(`${BASE_URL}/api/knowledge/upload`, {
    method: 'POST',
    headers: getAuthHeader(),
    body: formData,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Upload failed')
  }
  return res.json()
}

export async function processFiles({ fileIds, topic, chunkSize = 800, chunkOverlap = 150 }, onProgress, onDone, onError) {
  try {
    const response = await fetch(`${BASE_URL}/api/knowledge/process`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
      body: JSON.stringify({ file_ids: fileIds, topic, chunk_size: chunkSize, chunk_overlap: chunkOverlap }),
    })
    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: response.statusText }))
      onError?.(err.detail || 'Processing failed'); return
    }
    await streamSSE(response, (event) => {
      onProgress?.(event)
      if (event.type === 'complete') onDone?.(event)
      else if (event.type === 'error') onError?.(event.message || 'Error')
    })
    onDone?.()
  } catch (err) {
    onError?.(err.message || 'Network error')
  }
}

export async function searchKnowledge(query, topic = null) {
  const res = await fetch(`${BASE_URL}/api/knowledge/search`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
    body: JSON.stringify({ query, topic_filter: topic || null, top_k: 10 }),
  })
  if (!res.ok) throw new Error('Failed to search knowledge')
  return res.json()
}

export async function viewDocumentContent(filePath) {
  const res = await fetch(`${BASE_URL}/api/knowledge/documents/view?file_path=${encodeURIComponent(filePath)}`, {
    headers: getAuthHeader()
  })
  if (!res.ok) throw new Error('Failed to fetch document content')
  return res.json()
}

export async function downloadDocumentFile(filePath) {
  const url = `${BASE_URL}/api/knowledge/documents/download?file_path=${encodeURIComponent(filePath)}`
  await downloadBlob(url, filePath?.split(/[\\/]/).pop() || 'document')
}

export function generateSessionId() {
  return `session_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`
}

export async function streamChat({ message, session_id, use_rag, model, topic = 'general' }, onChunk, onDone, onError, onSources) {
  try {
    const response = await fetch(`${BASE_URL}/api/chat/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...getAuthHeader() },
      body: JSON.stringify({
        message,
        session_id,
        use_rag,
        model,
        topic,
      }),
    })
    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: response.statusText }))
      onError(err.detail || 'Chat request failed')
      return
    }
    await streamSSE(response, (event) => {
      if (event.type === 'sources') {
        onSources(event.sources)
      } else if (event.type === 'chunk' || event.type === 'token') {
        onChunk(event.content)
      } else if (event.type === 'done') {
        onDone()
      } else if (event.type === 'error') {
        onError(event.message)
      }
    })
  } catch (err) {
    onError(err.message || 'Network error')
  }
}
