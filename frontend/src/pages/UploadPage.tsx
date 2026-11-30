import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { UploadCloud, FileText, X, ShieldCheck, ArrowRight, Loader2 } from 'lucide-react'
import { uploadWithProgress } from '../api/client'
import { useToast } from '../context/ToastContext'
import type { VerificationDetail } from '../types'

interface QueuedFile {
  file: File
  previewUrl?: string
}

export function UploadPage() {
  const [queued, setQueued] = useState<QueuedFile[]>([])
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [results, setResults] = useState<VerificationDetail[]>([])
  const { pushToast } = useToast()
  const navigate = useNavigate()

  const addFiles = (fileList: FileList | null) => {
    if (!fileList) return
    const allowed = ['.pdf', '.png', '.jpg', '.jpeg']
    const next: QueuedFile[] = []
    for (const f of Array.from(fileList)) {
      const lower = f.name.toLowerCase()
      if (!allowed.some((ext) => lower.endsWith(ext))) {
        pushToast('error', 'Unsupported file format', `${f.name} is not PDF, PNG, JPG, or JPEG.`)
        continue
      }
      if (f.size > 15 * 1024 * 1024) {
        pushToast('error', 'File too large', `${f.name} exceeds 15 MB limit.`)
        continue
      }
      const previewUrl = f.type.startsWith('image/') ? URL.createObjectURL(f) : undefined
      next.push({ file: f, previewUrl })
    }
    setQueued((prev) => [...prev, ...next].slice(0, 10))
  }

  const removeFile = (idx: number) => {
    setQueued((prev) => {
      const item = prev[idx]
      if (item?.previewUrl) URL.revokeObjectURL(item.previewUrl)
      return prev.filter((_, i) => i !== idx)
    })
  }

  const handleUpload = async () => {
    if (queued.length === 0) return
    setUploading(true)
    setProgress(0)
    try {
      const created = (await uploadWithProgress(
        queued.map((q) => q.file),
        setProgress,
        false
      )) as VerificationDetail[]
      setResults(created)
      pushToast('success', `${created.length} certificate(s) uploaded`, '10-step verification pipeline started.')
      if (created.length === 1) {
        navigate(`/verify/${created[0].id}`)
      }
    } catch (err) {
      pushToast('error', 'Upload rejected', err instanceof Error ? err.message : 'Upload failed')
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Upload Certificates</h1>
        <p className="text-sm text-slate-500 mt-1">
          Supports PDF, PNG, JPG, and JPEG up to 15 MB. Every file undergoes magic-byte signature validation,
          malicious PDF script checks, malware scanning, and automatic classification.
        </p>
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragging(false)
          addFiles(e.dataTransfer.files)
        }}
        className={`border-2 border-dashed rounded-2xl p-10 text-center transition-colors bg-white ${
          dragging ? 'border-blue-500 bg-blue-50/40' : 'border-slate-300 hover:border-slate-400'
        }`}
      >
        <div className="w-14 h-14 rounded-2xl bg-navy-800 text-blue-400 flex items-center justify-center mx-auto mb-4">
          <UploadCloud className="w-7 h-7" />
        </div>
        <h3 className="text-base font-semibold text-navy-900">Drag &amp; drop certificate files here</h3>
        <p className="text-xs text-slate-500 mt-1">
          Degree, University, School, Course Completion, Internship, or Professional Certificates (max 10 files)
        </p>
        <label className="inline-block mt-5 px-5 py-2.5 rounded-xl bg-navy-800 hover:bg-navy-700 text-white text-sm font-semibold cursor-pointer">
          Browse Files
          <input
            type="file"
            multiple
            accept=".pdf,.png,.jpg,.jpeg"
            className="hidden"
            onChange={(e) => addFiles(e.target.files)}
          />
        </label>
      </div>

      {queued.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-navy-900">Selected Certificates ({queued.length})</h2>
            <button
              onClick={handleUpload}
              disabled={uploading}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-sm font-semibold"
            >
              {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <ShieldCheck className="w-4 h-4" />}
              {uploading ? `Uploading ${progress}%...` : 'Validate & Run Verification'}
            </button>
          </div>

          {uploading && (
            <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
              <div className="h-full bg-blue-600 transition-all duration-200" style={{ width: `${progress}%` }} />
            </div>
          )}

          <div className="grid sm:grid-cols-2 gap-3">
            {queued.map((item, idx) => (
              <div key={idx} className="flex items-center gap-3 p-3 border border-slate-200 rounded-xl bg-slate-50">
                {item.previewUrl ? (
                  <img src={item.previewUrl} alt={item.file.name} className="w-14 h-14 object-cover rounded-lg border border-slate-200" />
                ) : (
                  <div className="w-14 h-14 rounded-lg bg-navy-800/10 text-navy-800 flex items-center justify-center">
                    <FileText className="w-6 h-6" />
                  </div>
                )}
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-slate-900 truncate">{item.file.name}</p>
                  <p className="text-xs text-slate-500">{(item.file.size / 1024).toFixed(1)} KB</p>
                </div>
                <button onClick={() => removeFile(idx)} className="p-1.5 text-slate-400 hover:text-rose-600">
                  <X className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {results.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
          <h2 className="text-sm font-semibold text-navy-900">Queued Verification Jobs</h2>
          {results.map((r) => (
            <div key={r.id} className="flex items-center justify-between p-3 rounded-xl border border-slate-200">
              <div>
                <p className="text-sm font-semibold text-slate-900">{r.certificate.original_filename}</p>
                <p className="text-xs text-slate-500 font-mono">
                  {r.reference_code} · Detected type: {r.certificate.document_type.toUpperCase()}
                </p>
              </div>
              <button
                onClick={() => navigate(`/verify/${r.id}`)}
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-600 hover:text-blue-700"
              >
                Open Live Pipeline <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
