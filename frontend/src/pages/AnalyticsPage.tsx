import { useEffect, useState } from 'react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  PieChart,
  Pie,
  Cell,
} from 'recharts'
import { apiFetch } from '../api/client'

interface EvaluationMetrics {
  available: boolean
  dataset_size?: number
  ocr_field_accuracy?: number
  duplicate_detection_accuracy?: number
  precision?: number
  recall?: number
  f1_score?: number
  false_positive_rate?: number
  false_negative_rate?: number
  confusion_matrix?: Record<string, Record<string, number>>
  limitations?: string[]
  message?: string
}

interface AnalyticsPayload {
  document_type_distribution: Array<{ type: string; count: number }>
  processing_time_analytics: Array<{ reference: string; processing_ms: number; decision: string }>
}

const PIE_COLORS = ['#0F172A', '#2563EB', '#059669', '#D97706', '#7C3AED', '#DC2626']

export function AnalyticsPage() {
  const [analytics, setAnalytics] = useState<AnalyticsPayload | null>(null)
  const [evaluation, setEvaluation] = useState<EvaluationMetrics | null>(null)

  useEffect(() => {
    Promise.all([
      apiFetch<AnalyticsPayload>('/api/analytics/dashboard'),
      apiFetch<EvaluationMetrics>('/api/analytics/evaluation'),
    ])
      .then(([a, e]) => {
        setAnalytics(a)
        setEvaluation(e)
      })
      .catch(() => {})
  }, [])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Analytics &amp; Benchmark Accuracy</h1>
        <p className="text-sm text-slate-500">
          Live processing latency, document distribution, and calculated confusion-matrix metrics from the labeled evaluation dataset.
        </p>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-2xl p-5">
          <h2 className="text-sm font-semibold text-navy-900 mb-4">Processing Latency per Verification (ms)</h2>
          {analytics && analytics.processing_time_analytics.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.processing_time_analytics}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="reference" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="processing_ms" fill="#2563EB" radius={[4, 4, 0, 0]} name="Processing Time (ms)" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex items-center justify-center text-sm text-slate-400">No timing telemetry yet.</div>
          )}
        </div>

        <div className="bg-white border border-slate-200 rounded-2xl p-5">
          <h2 className="text-sm font-semibold text-navy-900 mb-4">Certificate Document Type Distribution</h2>
          {analytics && analytics.document_type_distribution.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={analytics.document_type_distribution}
                    dataKey="count"
                    nameKey="type"
                    cx="50%"
                    cy="50%"
                    outerRadius={88}
                    label
                  >
                    {analytics.document_type_distribution.map((_, idx) => (
                      <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex items-center justify-center text-sm text-slate-400">No classified certificates yet.</div>
          )}
        </div>
      </div>

      {/* Measured Evaluation Metrics */}
      <div className="bg-white border border-slate-200 rounded-2xl p-6 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-navy-900">Labeled Benchmark Evaluation Metrics</h2>
            <p className="text-xs text-slate-500">Calculated directly on the labeled synthetic certificate dataset (never fabricated).</p>
          </div>
          {evaluation?.dataset_size && (
            <span className="px-3 py-1 rounded-full bg-slate-100 text-xs font-mono font-semibold text-navy-900">
              Dataset Size: {evaluation.dataset_size} labeled certificates
            </span>
          )}
        </div>

        {evaluation?.available ? (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
              {[
                { label: 'OCR Field Acc.', val: `${((evaluation.ocr_field_accuracy || 0) * 100).toFixed(1)}%` },
                { label: 'Precision', val: `${((evaluation.precision || 0) * 100).toFixed(1)}%` },
                { label: 'Recall', val: `${((evaluation.recall || 0) * 100).toFixed(1)}%` },
                { label: 'F1-Score', val: `${((evaluation.f1_score || 0) * 100).toFixed(1)}%` },
                { label: 'False Positive Rate', val: `${((evaluation.false_positive_rate || 0) * 100).toFixed(1)}%` },
                { label: 'False Negative Rate', val: `${((evaluation.false_negative_rate || 0) * 100).toFixed(1)}%` },
                { label: 'Duplicate Acc.', val: `${((evaluation.duplicate_detection_accuracy || 0) * 100).toFixed(1)}%` },
              ].map((m) => (
                <div key={m.label} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  <p className="text-[11px] text-slate-500 font-medium">{m.label}</p>
                  <p className="text-lg font-bold text-navy-900 mt-1 tabular-nums">{m.val}</p>
                </div>
              ))}
            </div>

            {evaluation.confusion_matrix && (
              <div className="overflow-x-auto">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">Confusion Matrix (Actual Rows × Predicted Columns)</h3>
                <table className="w-full text-xs border border-slate-200">
                  <thead className="bg-slate-50">
                    <tr>
                      <th className="p-2.5 text-left border-b border-slate-200">Actual \ Predicted</th>
                      {Object.keys(evaluation.confusion_matrix).map((col) => (
                        <th key={col} className="p-2.5 text-center border-b border-slate-200 font-mono">{col}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(evaluation.confusion_matrix).map(([actual, cols]) => (
                      <tr key={actual} className="border-b border-slate-100">
                        <td className="p-2.5 font-mono font-semibold text-navy-900 bg-slate-50">{actual}</td>
                        {Object.entries(cols).map(([pred, count]) => (
                          <td
                            key={pred}
                            className={`p-2.5 text-center font-mono ${actual === pred ? 'bg-emerald-50 font-bold text-emerald-800' : 'text-slate-600'}`}
                          >
                            {count}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {evaluation.limitations && evaluation.limitations.length > 0 && (
              <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1">
                <p className="font-semibold">Dataset Scope &amp; Limitations:</p>
                {evaluation.limitations.map((lim, i) => <p key={i}>• {lim}</p>)}
              </div>
            )}
          </>
        ) : (
          <div className="p-8 text-center text-sm text-slate-500 bg-slate-50 rounded-xl border border-slate-200">
            {evaluation?.message || 'Evaluation metrics not yet generated.'}
          </div>
        )}
      </div>
    </div>
  )
}
