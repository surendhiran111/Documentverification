import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  BarChart,
  Bar,
} from 'recharts'
import {
  CheckCircle2,
  AlertOctagon,
  HelpCircle,
  Clock,
  FileCheck,
  TrendingUp,
  Timer,
  ArrowUpRight,
} from 'lucide-react'
import { apiFetch } from '../api/client'
import { DecisionBadge, SkeletonCard } from '../components/StatusBadge'

interface DashboardData {
  kpis: {
    total_processed: number
    verified: number
    suspicious: number
    not_verified: number
    pending_manual_review: number
    verification_success_rate: number
    avg_processing_time_ms: number
    approved_institutions_count: number
  }
  monthly_trends: Array<{ month: string; total: number; verified: number; suspicious: number; not_verified: number }>
  institution_stats: Array<{ institution: string; total: number; verified: number; suspicious: number }>
  recent_activity: Array<{
    id: string
    reference_code: string
    filename: string
    candidate_name: string
    institution_name: string
    document_type: string
    status: string
    decision: string
    processing_time_ms?: number
    created_at: string
  }>
}

export function DashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    apiFetch<DashboardData>('/api/analytics/dashboard')
      .then(setData)
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => <SkeletonCard key={i} />)}
        </div>
      </div>
    )
  }

  const k = data?.kpis || {
    total_processed: 0,
    verified: 0,
    suspicious: 0,
    not_verified: 0,
    pending_manual_review: 0,
    verification_success_rate: 0,
    avg_processing_time_ms: 0,
    approved_institutions_count: 0,
  }

  const cards = [
    { label: 'Total Processed', value: k.total_processed, icon: FileCheck, color: 'text-navy-800 bg-slate-100' },
    { label: 'Verified Certificates', value: k.verified, icon: CheckCircle2, color: 'text-emerald-700 bg-emerald-50' },
    { label: 'Suspicious Flagged', value: k.suspicious, icon: AlertOctagon, color: 'text-rose-700 bg-rose-50' },
    { label: 'Not Verified', value: k.not_verified, icon: HelpCircle, color: 'text-amber-700 bg-amber-50' },
    { label: 'Pending Manual Review', value: k.pending_manual_review, icon: Clock, color: 'text-blue-700 bg-blue-50' },
    { label: 'Verification Success Rate', value: `${k.verification_success_rate}%`, icon: TrendingUp, color: 'text-emerald-700 bg-emerald-50' },
    { label: 'Avg Processing Time', value: `${Math.round(k.avg_processing_time_ms)} ms`, icon: Timer, color: 'text-indigo-700 bg-indigo-50' },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Verification Overview</h1>
          <p className="text-sm text-slate-500">Live institutional verification metrics, anomaly alerts, and processing throughput.</p>
        </div>
        <Link
          to="/upload"
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold shadow-sm"
        >
          Upload Certificate
          <ArrowUpRight className="w-4 h-4" />
        </Link>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((c) => {
          const Icon = c.icon
          return (
            <div key={c.label} className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">{c.label}</span>
                <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${c.color}`}>
                  <Icon className="w-4 h-4" />
                </div>
              </div>
              <div className="mt-3 text-2xl font-bold text-navy-900 tabular-nums">{c.value}</div>
            </div>
          )
        })}
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-navy-900 mb-4">Monthly Verification Trends</h2>
          {data && data.monthly_trends.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.monthly_trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Area type="monotone" dataKey="verified" stackId="1" stroke="#059669" fill="#10B981" fillOpacity={0.25} name="Verified" />
                  <Area type="monotone" dataKey="suspicious" stackId="1" stroke="#E11D48" fill="#F43F5E" fillOpacity={0.25} name="Suspicious" />
                  <Area type="monotone" dataKey="not_verified" stackId="1" stroke="#D97706" fill="#F59E0B" fillOpacity={0.2} name="Not Verified" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex items-center justify-center text-sm text-slate-400">
              Upload certificates to populate verification trends.
            </div>
          )}
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-navy-900 mb-4">Institution-Wise Breakdown</h2>
          {data && data.institution_stats.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.institution_stats} layout="vertical" margin={{ left: 16 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12 }} />
                  <YAxis dataKey="institution" type="category" width={140} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="verified" fill="#059669" radius={[0, 4, 4, 0]} name="Verified" />
                  <Bar dataKey="suspicious" fill="#E11D48" radius={[0, 4, 4, 0]} name="Suspicious" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex items-center justify-center text-sm text-slate-400">
              No institution statistics yet.
            </div>
          )}
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-navy-900">Recent Verification Activity</h2>
          <Link to="/history" className="text-xs font-semibold text-blue-600 hover:text-blue-700">
            View All History →
          </Link>
        </div>
        {data && data.recent_activity.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-slate-500 text-xs uppercase">
                <tr>
                  <th className="text-left px-5 py-3">Reference</th>
                  <th className="text-left px-5 py-3">Candidate</th>
                  <th className="text-left px-5 py-3">Institution</th>
                  <th className="text-left px-5 py-3">Type</th>
                  <th className="text-left px-5 py-3">Decision</th>
                  <th className="text-right px-5 py-3">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.recent_activity.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3.5 font-mono text-xs text-slate-700">{row.reference_code}</td>
                    <td className="px-5 py-3.5 font-medium text-slate-900">{row.candidate_name}</td>
                    <td className="px-5 py-3.5 text-slate-600">{row.institution_name}</td>
                    <td className="px-5 py-3.5 uppercase text-xs text-slate-500">{row.document_type}</td>
                    <td className="px-5 py-3.5"><DecisionBadge decision={row.decision} /></td>
                    <td className="px-5 py-3.5 text-right">
                      <Link to={`/results/${row.id}`} className="text-xs font-semibold text-blue-600 hover:underline">
                        Inspect
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="p-10 text-center text-sm text-slate-500">
            No verifications processed yet. Start by uploading a certificate.
          </div>
        )}
      </div>
    </div>
  )
}
