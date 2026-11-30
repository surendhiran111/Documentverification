import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Search, Download, Eye } from 'lucide-react'
import { apiFetch, authedAssetUrl } from '../api/client'
import { DecisionBadge } from '../components/StatusBadge'
import type { VerificationDetail } from '../types'

export function HistoryPage() {
  const [items, setItems] = useState<VerificationDetail[]>([])
  const [search, setSearch] = useState('')
  const [decision, setDecision] = useState('')
  const [loading, setLoading] = useState(true)

  const fetchItems = async () => {
    setLoading(true)
    try {
      const params = new URLSearchParams()
      if (search.trim()) params.set('search', search.trim())
      if (decision) params.set('decision', decision)
      const data = await apiFetch<VerificationDetail[]>(`/api/verifications?${params.toString()}`)
      setItems(data)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchItems()
  }, [decision])

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Verification History</h1>
          <p className="text-sm text-slate-500">Audit all processed certificate submissions, scores, and downloadable reports.</p>
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && fetchItems()}
              placeholder="Search reference, name, ID..."
              className="pl-9 pr-3 py-2 border border-slate-300 rounded-xl text-sm bg-white focus:ring-2 focus:ring-blue-500 outline-none"
            />
          </div>
          <select
            value={decision}
            onChange={(e) => setDecision(e.target.value)}
            className="px-3 py-2 border border-slate-300 rounded-xl text-sm bg-white"
          >
            <option value="">All Decisions</option>
            <option value="VERIFIED">Verified</option>
            <option value="SUSPICIOUS">Suspicious</option>
            <option value="NOT_VERIFIED">Not Verified</option>
            <option value="MANUAL_REVIEW_REQUIRED">Manual Review</option>
          </select>
          <button
            onClick={fetchItems}
            className="px-4 py-2 rounded-xl bg-navy-800 text-white text-sm font-semibold"
          >
            Filter
          </button>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-2xl overflow-hidden">
        {loading ? (
          <div className="p-10 text-center text-sm text-slate-500">Loading verification history...</div>
        ) : items.length === 0 ? (
          <div className="p-12 text-center text-sm text-slate-500">No verification records match your filters.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-slate-500 text-xs uppercase">
                <tr>
                  <th className="text-left px-5 py-3">Reference</th>
                  <th className="text-left px-5 py-3">File / Candidate</th>
                  <th className="text-left px-5 py-3">Type</th>
                  <th className="text-left px-5 py-3">OCR / Match / Anomaly</th>
                  <th className="text-left px-5 py-3">Decision</th>
                  <th className="text-right px-5 py-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((item) => {
                  const cand = item.extracted_fields.find((f) => f.field_name === 'candidate_name')
                  const candVal = cand?.corrected_value || cand?.extracted_value || '—'
                  return (
                    <tr key={item.id} className="hover:bg-slate-50/70">
                      <td className="px-5 py-3.5 font-mono text-xs text-slate-700">{item.reference_code}</td>
                      <td className="px-5 py-3.5">
                        <p className="font-medium text-slate-900">{candVal}</p>
                        <p className="text-xs text-slate-500">{item.certificate.original_filename}</p>
                      </td>
                      <td className="px-5 py-3.5 uppercase text-xs text-slate-500">{item.certificate.document_type}</td>
                      <td className="px-5 py-3.5 font-mono text-xs text-slate-600">
                        {item.result
                          ? `${(item.result.ocr_confidence_score * 100).toFixed(0)}% / ${(item.result.record_matching_score * 100).toFixed(0)}% / ${(item.result.visual_anomaly_score * 100).toFixed(0)}%`
                          : 'Processing'}
                      </td>
                      <td className="px-5 py-3.5">
                        <DecisionBadge decision={item.result?.decision || item.status} />
                      </td>
                      <td className="px-5 py-3.5 text-right space-x-2">
                        <Link
                          to={`/results/${item.id}`}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:underline"
                        >
                          <Eye className="w-3.5 h-3.5" /> View
                        </Link>
                        {item.report && (
                          <a
                            href={authedAssetUrl(`/api/reports/${item.id}/download`)}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-xs font-semibold text-navy-800 hover:underline"
                          >
                            <Download className="w-3.5 h-3.5" /> PDF
                          </a>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
