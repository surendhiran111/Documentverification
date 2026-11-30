import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  Download,
  ShieldAlert,
  Database,
  QrCode,
  Copy,
  Info,
  ArrowLeft,
  CheckCircle2,
  XCircle,
} from 'lucide-react'
import { apiFetch, authedAssetUrl } from '../api/client'
import { DecisionBadge } from '../components/StatusBadge'
import type { VerificationDetail } from '../types'

export function VerificationResultsPage() {
  const { id } = useParams<{ id: string }>()
  const [detail, setDetail] = useState<VerificationDetail | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const load = async () => {
      try {
        if (id) {
          setDetail(await apiFetch<VerificationDetail>(`/api/verifications/${id}`))
        } else {
          const all = await apiFetch<VerificationDetail[]>('/api/verifications?limit=1')
          if (all.length > 0) setDetail(all[0])
        }
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [id])

  if (loading) return <div className="p-10 text-center text-sm text-slate-500">Loading verification report...</div>
  if (!detail || !detail.result) {
    return (
      <div className="bg-white border border-slate-200 rounded-2xl p-10 text-center">
        <p className="text-sm text-slate-600">No completed verification result found.</p>
        <Link to="/upload" className="inline-block mt-4 px-4 py-2 rounded-xl bg-navy-800 text-white text-sm font-semibold">
          Upload Certificate
        </Link>
      </div>
    )
  }

  const res = detail.result
  const dbMatch = res.db_match_details as {
    record_found?: boolean
    matched_institution_name?: string
    record_status?: string
    field_comparisons?: Record<string, { extracted: string | null; expected: string | null; similarity: number; status: string }>
  }
  const qr = res.qr_verification_details as {
    qr_detected?: boolean
    raw_payload?: string
    verification_url?: string
    ssrf_check_passed?: boolean
    domain?: string
    belongs_to_approved_institution?: boolean
    external_api_status?: string
    status?: string
    warnings?: string[]
  }

  const scoreCards = [
    {
      title: 'OCR Extraction Confidence',
      value: `${(res.ocr_confidence_score * 100).toFixed(1)}%`,
      note: 'Text legibility only — NOT certificate authenticity.',
      color: 'border-slate-200',
    },
    {
      title: 'Record Matching Score',
      value: `${(res.record_matching_score * 100).toFixed(1)}%`,
      note: 'Authoritative institutional registry comparison.',
      color: 'border-emerald-200',
    },
    {
      title: 'Visual Anomaly Indicator',
      value: `${(res.visual_anomaly_score * 100).toFixed(1)}%`,
      note: 'Advisory forensic indicator (0% = clean). Not proof of forgery.',
      color: res.visual_anomaly_score >= 0.5 ? 'border-rose-200' : 'border-slate-200',
    },
    {
      title: 'Overall Evidence Index',
      value: `${(res.overall_confidence_score * 100).toFixed(1)}%`,
      note: 'Transparent multi-source summary (not a statistical probability).',
      color: 'border-blue-200',
    },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <Link to={`/verify/${detail.id}`} className="inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-navy-900 mb-2">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Verification Workspace
          </Link>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-navy-900">Verification Results &amp; Evidence</h1>
            <DecisionBadge decision={res.decision} />
          </div>
          <p className="text-xs font-mono text-slate-500 mt-1">
            Ref: {detail.reference_code} · Processed in {detail.processing_time_ms ?? 0} ms · SHA-256: {detail.certificate.sha256_hash.slice(0, 20)}...
          </p>
        </div>

        {detail.report && (
          <a
            href={authedAssetUrl(`/api/reports/${detail.id}/download`)}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-navy-800 hover:bg-navy-700 text-white text-sm font-semibold shadow-sm"
          >
            <Download className="w-4 h-4" /> Download PDF Report
          </a>
        )}
      </div>

      {/* Separated Transparent Score Cards */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {scoreCards.map((s) => (
          <div key={s.title} className={`bg-white border ${s.color} rounded-xl p-5`}>
            <p className="text-xs font-semibold text-slate-500">{s.title}</p>
            <p className="text-2xl font-bold text-navy-900 mt-2 tabular-nums">{s.value}</p>
            <p className="text-[11px] text-slate-500 mt-2 leading-snug">{s.note}</p>
          </div>
        ))}
      </div>

      {/* Decision Reasons */}
      <div className="bg-white border border-slate-200 rounded-2xl p-5">
        <h2 className="text-sm font-semibold text-navy-900 mb-3">Evidence Supporting Final Decision</h2>
        <ul className="space-y-2">
          {res.decision_reasons.map((r, idx) => (
            <li key={idx} className="flex items-start gap-2.5 text-sm text-slate-700">
              <Info className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
              <span>{r}</span>
            </li>
          ))}
        </ul>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        {/* Authoritative Database Verification */}
        <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Database className="w-4 h-4 text-navy-800" />
            <h2 className="text-sm font-semibold text-navy-900">Trusted Database Verification</h2>
          </div>
          <p className="text-xs text-slate-600">
            {dbMatch.record_found
              ? `Matched institutional record at ${dbMatch.matched_institution_name} (status: ${dbMatch.record_status}).`
              : 'No matching record found in approved institutional registries.'}
          </p>
          {dbMatch.field_comparisons && Object.keys(dbMatch.field_comparisons).length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="text-left p-2">Field</th>
                    <th className="text-left p-2">Extracted</th>
                    <th className="text-left p-2">Trusted Record</th>
                    <th className="text-left p-2">Match</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {Object.entries(dbMatch.field_comparisons).map(([k, v]) => (
                    <tr key={k}>
                      <td className="p-2 font-medium capitalize">{k.replace(/_/g, ' ')}</td>
                      <td className="p-2 text-slate-600">{v.extracted || '—'}</td>
                      <td className="p-2 text-slate-800">{v.expected || '—'}</td>
                      <td className="p-2">
                        {v.status === 'matched' ? (
                          <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                            <CheckCircle2 className="w-3.5 h-3.5" /> Match
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-rose-700 font-semibold">
                            <XCircle className="w-3.5 h-3.5" /> {v.status}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* QR & URL Security Verification */}
        <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <QrCode className="w-4 h-4 text-navy-800" />
            <h2 className="text-sm font-semibold text-navy-900">QR Code &amp; Verification URL Analysis</h2>
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs">
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <span className="text-slate-500 block">QR Detected</span>
              <span className="font-semibold text-navy-900">{qr.qr_detected ? 'Yes' : 'No'}</span>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <span className="text-slate-500 block">Approved Institution Domain</span>
              <span className="font-semibold text-navy-900">{qr.belongs_to_approved_institution ? 'Yes' : 'No'}</span>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <span className="text-slate-500 block">SSRF Policy Check</span>
              <span className="font-semibold text-navy-900">
                {qr.ssrf_check_passed === null || qr.ssrf_check_passed === undefined ? 'N/A' : qr.ssrf_check_passed ? 'Passed' : 'Blocked'}
              </span>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <span className="text-slate-500 block">External Integration</span>
              <span className="font-semibold text-navy-900">{qr.external_api_status || 'N/A'}</span>
            </div>
          </div>
          {qr.verification_url && (
            <p className="text-xs font-mono text-slate-600 break-all bg-slate-50 p-2 rounded-lg border border-slate-200">
              URL: {qr.verification_url}
            </p>
          )}
          {qr.warnings && qr.warnings.length > 0 && (
            <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-800 space-y-1">
              {qr.warnings.map((w, i) => <p key={i}>• {w}</p>)}
            </div>
          )}
        </div>
      </div>

      {/* Forensics + Duplicates */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-navy-800" />
            <h2 className="text-sm font-semibold text-navy-900">Image Forensic Indicators (Preliminary Only)</h2>
          </div>
          <p className="text-xs text-slate-500">
            Visual forensics (ELA, noise, text-region checks, IsolationForest) are advisory signals, never definitive proof of forgery.
          </p>
          <div className="space-y-2">
            {detail.forensic_findings.map((ff) => (
              <div key={ff.id} className="p-3 rounded-xl border border-slate-200 bg-slate-50/70">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-navy-900">{ff.check_name}</span>
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-white border border-slate-200">
                    {ff.severity.toUpperCase()} · {ff.score.toFixed(2)}
                  </span>
                </div>
                <p className="text-xs text-slate-600 mt-1">{ff.summary}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Copy className="w-4 h-4 text-navy-800" />
            <h2 className="text-sm font-semibold text-navy-900">Duplicate &amp; Similarity Detection</h2>
          </div>
          {detail.duplicate_records.length === 0 ? (
            <div className="p-6 text-center rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-500">
              No exact SHA-256 or visually similar perceptual hash duplicates found in the repository.
            </div>
          ) : (
            <div className="space-y-2">
              {detail.duplicate_records.map((d) => (
                <div key={d.id} className="p-3 rounded-xl border border-amber-200 bg-amber-50/70 text-xs">
                  <div className="flex justify-between font-semibold text-amber-900">
                    <span>{d.match_type.toUpperCase()}</span>
                    <span>Similarity: {(d.similarity_score * 100).toFixed(1)}%</span>
                  </div>
                  <p className="text-amber-800 mt-1">{d.details}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
