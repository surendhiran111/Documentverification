import React, { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { FileText, Download, ShieldCheck, Search } from 'lucide-react'
import { apiFetch, authedAssetUrl } from '../api/client'
import { DecisionBadge } from '../components/StatusBadge'
import { useToast } from '../context/ToastContext'

interface ReportRow {
  id: string
  report_reference_id: string
  report_sha256: string
  validation_url: string
  generated_at: string
  verification_id: string
  reference_code: string
  filename: string
  decision: string
}

interface ValidationResult {
  report_reference_id: string
  report_sha256: string
  integrity_intact: boolean
  generated_at: string
  verification_id: string
  reference_code: string
  decision: string
  overall_confidence_score: number
  candidate_name?: string
  certificate_id?: string
  institution_name?: string
  course_name?: string
}

export function ReportsPage() {
  const { reportRef } = useParams<{ reportRef?: string }>()
  const { pushToast } = useToast()

  const [reports, setReports] = useState<ReportRow[]>([])
  const [lookupId, setLookupId] = useState(reportRef || '')
  const [validated, setValidated] = useState<ValidationResult | null>(null)

  useEffect(() => {
    apiFetch<ReportRow[]>('/api/reports').then(setReports).catch(() => {})
    if (reportRef) {
      validateRef(reportRef)
    }
  }, [reportRef])

  const validateRef = async (ref: string) => {
    if (!ref.trim()) return
    try {
      const res = await apiFetch<ValidationResult>(`/api/reports/validate/${encodeURIComponent(ref.trim())}`)
      setValidated(res)
    } catch (err) {
      setValidated(null)
      pushToast('error', 'Report validation failed', err instanceof Error ? err.message : '')
    }
  }

  const handleLookup = (e: React.FormEvent) => {
    e.preventDefault()
    validateRef(lookupId)
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Verification Reports &amp; Integrity Validation</h1>
        <p className="text-sm text-slate-500">
          Download PDF reports and verify report SHA-256 integrity via Report Reference ID or QR validation URL.
        </p>
      </div>

      {/* Report Validator Card */}
      <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
        <div className="flex items-center gap-2">
          <ShieldCheck className="w-5 h-5 text-blue-600" />
          <h2 className="text-sm font-semibold text-navy-900">Authenticate Verification Report</h2>
        </div>
        <form onSubmit={handleLookup} className="flex gap-2">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
            <input
              type="text"
              value={lookupId}
              onChange={(e) => setLookupId(e.target.value)}
              placeholder="Enter Report Reference ID (e.g. CVR-20261128-...)"
              className="w-full pl-9 pr-3 py-2.5 border border-slate-300 rounded-xl text-sm font-mono"
            />
          </div>
          <button type="submit" className="px-5 py-2.5 rounded-xl bg-navy-800 hover:bg-navy-700 text-white text-sm font-semibold">
            Verify Report
          </button>
        </form>

        {validated && (
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 grid sm:grid-cols-2 gap-3 text-xs">
            <div>
              <span className="text-slate-500 block">Report Reference</span>
              <span className="font-mono font-semibold text-navy-900">{validated.report_reference_id}</span>
            </div>
            <div>
              <span className="text-slate-500 block">PDF Integrity Status</span>
              <span className={`font-semibold ${validated.integrity_intact ? 'text-emerald-700' : 'text-rose-700'}`}>
                {validated.integrity_intact ? 'SHA-256 Verified Intact' : 'Integrity Mismatch'}
              </span>
            </div>
            <div>
              <span className="text-slate-500 block">Candidate / Certificate ID</span>
              <span className="font-medium text-slate-800">{validated.candidate_name || '—'} ({validated.certificate_id || '—'})</span>
            </div>
            <div>
              <span className="text-slate-500 block">Decision</span>
              <DecisionBadge decision={validated.decision} />
            </div>
            <div className="sm:col-span-2">
              <span className="text-slate-500 block">Report SHA-256</span>
              <span className="font-mono text-slate-700 break-all">{validated.report_sha256}</span>
            </div>
          </div>
        )}
      </div>

      {/* Reports Table */}
      <div className="bg-white border border-slate-200 rounded-2xl overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 flex items-center gap-2">
          <FileText className="w-4 h-4 text-navy-800" />
          <h2 className="text-sm font-semibold text-navy-900">Generated PDF Reports ({reports.length})</h2>
        </div>
        {reports.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-500">No verification reports generated yet.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase">
                <tr>
                  <th className="text-left px-5 py-3">Report Ref ID</th>
                  <th className="text-left px-5 py-3">Certificate File</th>
                  <th className="text-left px-5 py-3">Decision</th>
                  <th className="text-left px-5 py-3">Report SHA-256</th>
                  <th className="text-right px-5 py-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {reports.map((rep) => (
                  <tr key={rep.id}>
                    <td className="px-5 py-3 font-mono font-semibold text-navy-900">{rep.report_reference_id}</td>
                    <td className="px-5 py-3 text-slate-700">{rep.filename}</td>
                    <td className="px-5 py-3"><DecisionBadge decision={rep.decision} /></td>
                    <td className="px-5 py-3 font-mono text-slate-500">{rep.report_sha256.slice(0, 18)}...</td>
                    <td className="px-5 py-3 text-right space-x-3">
                      <button
                        onClick={() => {
                          setLookupId(rep.report_reference_id)
                          validateRef(rep.report_reference_id)
                        }}
                        className="text-blue-600 hover:underline font-semibold"
                      >
                        Validate
                      </button>
                      <a
                        href={authedAssetUrl(`/api/reports/${rep.verification_id}/download`)}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-navy-800 hover:underline font-semibold"
                      >
                        <Download className="w-3.5 h-3.5" /> PDF
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
