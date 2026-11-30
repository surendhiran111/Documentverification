import { useEffect, useState } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import {
  CheckCircle2,
  Loader2,
  AlertTriangle,
  Save,
  RefreshCw,
  Eye,
  Flame,
  ArrowRight,
  Gavel,
} from 'lucide-react'
import { apiFetch, authedAssetUrl, buildWsUrl } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { DecisionBadge } from '../components/StatusBadge'
import type { VerificationDetail } from '../types'

const STEP_LABELS = [
  'Upload Received',
  'Security & Format',
  'AI OCR & Classify',
  'QR & Metadata',
  'Trusted DB Match',
  'Image Forensics',
  'Duplicate Hashing',
  'Decision Engine',
  'Persist Evidence',
  'PDF Report Ready',
]

export function VerificationWorkspacePage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const { user } = useAuth()
  const { pushToast } = useToast()

  const [detail, setDetail] = useState<VerificationDetail | null>(null)
  const [recentList, setRecentList] = useState<VerificationDetail[]>([])
  const [loading, setLoading] = useState(true)
  const [viewMode, setViewMode] = useState<'preview' | 'ela'>('preview')
  const [editedFields, setEditedFields] = useState<Record<string, string>>({})
  const [savingFields, setSavingFields] = useState(false)
  const [manualDecision, setManualDecision] = useState('VERIFIED')
  const [manualNotes, setManualNotes] = useState('')
  const [submittingReview, setSubmittingReview] = useState(false)

  const loadDetail = async (targetId: string) => {
    try {
      const d = await apiFetch<VerificationDetail>(`/api/verifications/${targetId}`)
      setDetail(d)
      const map: Record<string, string> = {}
      d.extracted_fields.forEach((f) => {
        map[f.field_name] = f.corrected_value ?? f.extracted_value ?? ''
      })
      setEditedFields(map)
    } catch (err) {
      pushToast('error', 'Failed to load verification', err instanceof Error ? err.message : '')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (!id) {
      apiFetch<VerificationDetail[]>('/api/verifications?limit=15')
        .then((list) => {
          setRecentList(list)
          if (list.length > 0) {
            navigate(`/verify/${list[0].id}`, { replace: true })
          }
        })
        .finally(() => setLoading(false))
      return
    }
    loadDetail(id)

    const ws = new WebSocket(buildWsUrl(`/ws/verifications/${id}`))
    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data)
        setDetail((prev) =>
          prev
            ? {
                ...prev,
                current_step: msg.step ?? prev.current_step,
                status: msg.status ?? prev.status,
                step_message: msg.message ?? prev.step_message,
              }
            : prev
        )
        if (msg.status === 'completed' || msg.status === 'failed') {
          loadDetail(id)
        }
      } catch {
        // ignore parse issues
      }
    }

    const poll = setInterval(() => {
      loadDetail(id)
    }, 3500)

    return () => {
      ws.close()
      clearInterval(poll)
    }
  }, [id])

  const handleSaveFields = async () => {
    if (!id) return
    setSavingFields(true)
    try {
      const updated = await apiFetch<VerificationDetail>(`/api/verifications/${id}/fields`, {
        method: 'PUT',
        body: JSON.stringify({ fields: editedFields, re_verify: true }),
      })
      setDetail(updated)
      pushToast('success', 'OCR fields updated & re-verified', `Decision: ${updated.result?.decision}`)
    } catch (err) {
      pushToast('error', 'Failed to update fields', err instanceof Error ? err.message : '')
    } finally {
      setSavingFields(false)
    }
  }

  const handleRunNow = async () => {
    if (!id) return
    try {
      const updated = await apiFetch<VerificationDetail>(`/api/verifications/${id}/run`, { method: 'POST' })
      setDetail(updated)
      pushToast('success', 'Pipeline completed')
    } catch (err) {
      pushToast('error', 'Pipeline error', err instanceof Error ? err.message : '')
    }
  }

  const handleManualReview = async () => {
    if (!id || manualNotes.trim().length < 3) {
      pushToast('warning', 'Reviewer notes required', 'Enter at least 3 characters explaining the decision.')
      return
    }
    setSubmittingReview(true)
    try {
      const updated = await apiFetch<VerificationDetail>(`/api/verifications/${id}/manual-review`, {
        method: 'POST',
        body: JSON.stringify({ decision: manualDecision, reviewer_notes: manualNotes }),
      })
      setDetail(updated)
      pushToast('success', 'Manual review recorded & PDF updated')
    } catch (err) {
      pushToast('error', 'Review submission failed', err instanceof Error ? err.message : '')
    } finally {
      setSubmittingReview(false)
    }
  }

  if (loading) {
    return <div className="p-12 text-center text-sm text-slate-500">Loading verification workspace...</div>
  }

  if (!detail) {
    return (
      <div className="bg-white border border-slate-200 rounded-2xl p-12 text-center">
        <h2 className="text-lg font-semibold text-navy-900">No verification job selected</h2>
        <p className="text-sm text-slate-500 mt-1">Upload a certificate first to inspect OCR fields and live pipeline steps.</p>
        <Link to="/upload" className="inline-block mt-4 px-4 py-2 rounded-xl bg-navy-800 text-white text-sm font-semibold">
          Upload Certificate
        </Link>
        {recentList.length > 0 && <div className="mt-4 text-xs text-slate-400">{recentList.length} jobs available</div>}
      </div>
    )
  }

  const currentStep = detail.current_step || 1
  const isCompleted = detail.status === 'completed'

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-navy-900">Certificate Verification Workspace</h1>
            {detail.result && <DecisionBadge decision={detail.result.decision} />}
          </div>
          <p className="text-xs font-mono text-slate-500 mt-1">
            {detail.reference_code} · {detail.certificate.original_filename} · Type: {detail.certificate.document_type.toUpperCase()}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleRunNow}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Re-Run Pipeline
          </button>
          {isCompleted && (
            <Link
              to={`/results/${detail.id}`}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold"
            >
              Full Results &amp; PDF <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          )}
        </div>
      </div>

      {/* Live 10-Step Pipeline Stepper */}
      <div className="bg-white border border-slate-200 rounded-2xl p-5">
        <div className="flex items-center justify-between mb-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Live 10-Step Verification Workflow</p>
            <p className="text-sm font-medium text-navy-900 mt-0.5">{detail.step_message}</p>
          </div>
          <span className="text-xs font-mono font-semibold px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700">
            Step {currentStep} / 10 ({currentStep * 10}%)
          </span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-5 lg:grid-cols-10 gap-2">
          {STEP_LABELS.map((label, idx) => {
            const stepNum = idx + 1
            const done = isCompleted || currentStep > stepNum
            const active = !isCompleted && currentStep === stepNum
            return (
              <div
                key={label}
                className={`p-2 rounded-xl border text-center transition-colors ${
                  done
                    ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                    : active
                    ? 'bg-blue-50 border-blue-300 text-blue-800'
                    : 'bg-slate-50 border-slate-200 text-slate-400'
                }`}
              >
                <div className="flex justify-center mb-1">
                  {done ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                  ) : active ? (
                    <Loader2 className="w-4 h-4 text-blue-600 animate-spin" />
                  ) : (
                    <span className="w-4 h-4 text-[10px] font-bold leading-4">{stepNum}</span>
                  )}
                </div>
                <p className="text-[10px] font-semibold leading-tight">{label}</p>
              </div>
            )
          })}
        </div>
      </div>

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Left: Document Preview & ELA Forensic Toggle */}
        <div className="lg:col-span-5 bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-navy-900">Document &amp; Forensic View</h2>
            <div className="flex gap-1 p-1 bg-slate-100 rounded-lg">
              <button
                onClick={() => setViewMode('preview')}
                className={`px-2.5 py-1 rounded-md text-xs font-semibold flex items-center gap-1 ${
                  viewMode === 'preview' ? 'bg-white text-navy-900 shadow-xs' : 'text-slate-600'
                }`}
              >
                <Eye className="w-3.5 h-3.5" /> Original
              </button>
              <button
                onClick={() => setViewMode('ela')}
                className={`px-2.5 py-1 rounded-md text-xs font-semibold flex items-center gap-1 ${
                  viewMode === 'ela' ? 'bg-white text-navy-900 shadow-xs' : 'text-slate-600'
                }`}
              >
                <Flame className="w-3.5 h-3.5" /> ELA Heatmap
              </button>
            </div>
          </div>

          <div className="border border-slate-200 rounded-xl overflow-hidden bg-slate-100 min-h-[360px] flex items-center justify-center">
            <img
              src={
                viewMode === 'preview'
                  ? authedAssetUrl(`/api/certificates/${detail.certificate.id}/preview`)
                  : authedAssetUrl(`/api/certificates/${detail.certificate.id}/ela/${detail.id}`)
              }
              alt={viewMode === 'preview' ? 'Certificate preview' : 'Error Level Analysis heatmap'}
              className="max-h-[520px] w-auto object-contain"
            />
          </div>

          {viewMode === 'ela' && (
            <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-800 flex gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>
                ELA highlights JPEG re-compression variance as a preliminary forensic indicator only — never conclusive proof of tampering.
              </span>
            </div>
          )}
        </div>

        {/* Right: Editable OCR Extraction Form + Manual Review */}
        <div className="lg:col-span-7 space-y-6">
          <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-sm font-semibold text-navy-900">Extracted Certificate Fields (Editable)</h2>
                <p className="text-xs text-slate-500">
                  OCR confidence measures text legibility only — not certificate authenticity. Correct any OCR misread and re-verify.
                </p>
              </div>
              <button
                onClick={handleSaveFields}
                disabled={savingFields}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-navy-800 hover:bg-navy-700 disabled:opacity-60 text-white text-xs font-semibold"
              >
                <Save className="w-3.5 h-3.5" />
                {savingFields ? 'Re-Verifying...' : 'Save & Re-Verify'}
              </button>
            </div>

            <div className="grid sm:grid-cols-2 gap-3.5">
              {detail.extracted_fields.map((field) => (
                <div key={field.id} className="p-3 rounded-xl border border-slate-200 bg-slate-50/70">
                  <div className="flex items-center justify-between mb-1">
                    <label className="text-xs font-semibold text-slate-700 capitalize">
                      {field.field_name.replace(/_/g, ' ')}
                    </label>
                    <div className="flex items-center gap-1.5">
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-white border border-slate-200 text-slate-600">
                        OCR {(field.ocr_confidence * 100).toFixed(0)}%
                      </span>
                      <span
                        className={`text-[10px] font-semibold uppercase px-1.5 py-0.5 rounded ${
                          field.validation_status === 'matched'
                            ? 'bg-emerald-100 text-emerald-700'
                            : field.validation_status === 'mismatched'
                            ? 'bg-rose-100 text-rose-700'
                            : 'bg-slate-200 text-slate-700'
                        }`}
                      >
                        {field.validation_status}
                      </span>
                    </div>
                  </div>
                  <input
                    type="text"
                    value={editedFields[field.field_name] ?? ''}
                    onChange={(e) => setEditedFields((prev) => ({ ...prev, [field.field_name]: e.target.value }))}
                    placeholder="Not detected — enter manually if visible"
                    className="w-full px-2.5 py-1.5 text-sm bg-white border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500 outline-none"
                  />
                  {field.source_location?.bbox && (
                    <p className="text-[10px] font-mono text-slate-400 mt-1">
                      p.{field.source_location.page || 1} bbox [{field.source_location.bbox.join(', ')}]
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>

          {(user?.role === 'admin' || user?.role === 'recruiter') && detail.result && (
            <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
              <div className="flex items-center gap-2">
                <Gavel className="w-4 h-4 text-navy-800" />
                <h2 className="text-sm font-semibold text-navy-900">Human Reviewer Verification Override</h2>
              </div>
              <div className="grid sm:grid-cols-3 gap-3">
                <select
                  value={manualDecision}
                  onChange={(e) => setManualDecision(e.target.value)}
                  className="px-3 py-2 border border-slate-300 rounded-xl text-sm bg-white"
                >
                  <option value="VERIFIED">VERIFIED</option>
                  <option value="SUSPICIOUS">SUSPICIOUS</option>
                  <option value="NOT_VERIFIED">NOT VERIFIED</option>
                  <option value="MANUAL_REVIEW_REQUIRED">MANUAL REVIEW REQUIRED</option>
                </select>
                <input
                  type="text"
                  value={manualNotes}
                  onChange={(e) => setManualNotes(e.target.value)}
                  placeholder="Enter authoritative review rationale..."
                  className="sm:col-span-2 px-3 py-2 border border-slate-300 rounded-xl text-sm"
                />
              </div>
              <button
                onClick={handleManualReview}
                disabled={submittingReview}
                className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold"
              >
                {submittingReview ? 'Recording Decision...' : 'Record Reviewer Decision & Regenerate PDF'}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
