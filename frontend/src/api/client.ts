const TOKEN_KEY = 'certiverify_access_token'
const USER_KEY = 'certiverify_user'

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setStoredSession(token: string, user: unknown): void {
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}

export function clearStoredSession(): void {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}

export function getApiBase(): string {
  return import.meta.env.VITE_API_URL || ''
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken()
  const headers = new Headers(options.headers || {})
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  if (!(options.body instanceof FormData) && !headers.has('Content-Type') && options.method && options.method !== 'GET') {
    headers.set('Content-Type', 'application/json')
  }

  const res = await fetch(`${getApiBase()}${path}`, {
    ...options,
    headers,
  })

  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const data = await res.json()
      message = data.detail || data.message || message
    } catch {
      // ignore json parse failure
    }
    throw new Error(message)
  }

  if (res.status === 204) {
    return undefined as T
  }
  return res.json() as Promise<T>
}

export function uploadWithProgress(
  files: File[],
  onProgress: (pct: number) => void,
  syncVerify = false
): Promise<unknown[]> {
  return new Promise((resolve, reject) => {
    const form = new FormData()
    files.forEach((f) => form.append('files', f))

    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${getApiBase()}/api/certificates/upload?auto_verify=true&sync_verify=${syncVerify}`)
    const token = getStoredToken()
    if (token) {
      xhr.setRequestHeader('Authorization', `Bearer ${token}`)
    }
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) {
        onProgress(Math.round((e.loaded / e.total) * 100))
      }
    }
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText))
        } catch {
          reject(new Error('Invalid JSON response from upload endpoint'))
        }
      } else {
        try {
          const err = JSON.parse(xhr.responseText)
          reject(new Error(err.detail || 'Upload failed'))
        } catch {
          reject(new Error(`Upload failed (${xhr.status})`))
        }
      }
    }
    xhr.onerror = () => reject(new Error('Network error while uploading certificate'))
    xhr.send(form)
  })
}

export function authedAssetUrl(path: string): string {
  const token = getStoredToken()
  const sep = path.includes('?') ? '&' : '?'
  return `${getApiBase()}${path}${token ? `${sep}token=${encodeURIComponent(token)}` : ''}`
}

export function buildWsUrl(path: string): string {
  const base = getApiBase()
  if (base.startsWith('http')) {
    return base.replace(/^http/, 'ws') + path
  }
  if (typeof window === 'undefined') {
    return `ws://localhost:8000${path}`
  }
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}${path}`
}
