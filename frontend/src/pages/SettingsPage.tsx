import React, { useEffect, useState } from 'react'
import { Shield, Trash2, Save } from 'lucide-react'
import { apiFetch } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'

interface Policy {
  data_retention_days: number
  enable_ssrf_strict_mode: boolean
  enable_malware_scan: boolean
  auto_generate_pdf_report: boolean
  anomaly_alert_threshold: number
}

export function SettingsPage() {
  const { user } = useAuth()
  const { pushToast } = useToast()
  const isAdmin = user?.role === 'admin'

  const [policy, setPolicy] = useState<Policy>({
    data_retention_days: 365,
    enable_ssrf_strict_mode: true,
    enable_malware_scan: true,
    auto_generate_pdf_report: true,
    anomaly_alert_threshold: 0.58,
  })

  useEffect(() => {
    apiFetch<Policy>('/api/settings').then(setPolicy).catch(() => {})
  }, [])

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const updated = await apiFetch<Policy>('/api/settings', {
        method: 'PUT',
        body: JSON.stringify(policy),
      })
      setPolicy(updated)
      pushToast('success', 'Security & retention settings saved')
    } catch (err) {
      pushToast('error', 'Failed to update settings', err instanceof Error ? err.message : '')
    }
  }

  const handlePurge = async () => {
    try {
      const res = await apiFetch<{ purged_count: number; retention_days: number }>('/api/settings/retention-purge', {
        method: 'POST',
      })
      pushToast('info', 'Retention purge executed', `Removed ${res.purged_count} expired records (> ${res.retention_days} days).`)
    } catch (err) {
      pushToast('error', 'Purge failed', err instanceof Error ? err.message : '')
    }
  }

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Security &amp; Data Retention Settings</h1>
        <p className="text-sm text-slate-500">Configure SSRF guards, malware scanning integration, anomaly thresholds, and retention compliance.</p>
      </div>

      <form onSubmit={handleSave} className="bg-white border border-slate-200 rounded-2xl p-6 space-y-5">
        <div className="flex items-center gap-2 pb-3 border-b border-slate-200">
          <Shield className="w-5 h-5 text-blue-600" />
          <h2 className="text-sm font-semibold text-navy-900">Platform Security Policy</h2>
        </div>

        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">Data Retention Period (Days)</label>
            <input
              type="number"
              min={30}
              max={3650}
              disabled={!isAdmin}
              value={policy.data_retention_days}
              onChange={(e) => setPolicy({ ...policy, data_retention_days: Number(e.target.value) })}
              className="w-full px-3 py-2 border border-slate-300 rounded-xl text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">Visual Anomaly Alert Threshold (0.20 – 0.95)</label>
            <input
              type="number"
              step="0.01"
              min={0.2}
              max={0.95}
              disabled={!isAdmin}
              value={policy.anomaly_alert_threshold}
              onChange={(e) => setPolicy({ ...policy, anomaly_alert_threshold: Number(e.target.value) })}
              className="w-full px-3 py-2 border border-slate-300 rounded-xl text-sm"
            />
          </div>
        </div>

        <div className="space-y-3">
          {[
            {
              key: 'enable_ssrf_strict_mode',
              title: 'Strict SSRF URL Validation',
              desc: 'Blocks loopback, link-local, and private network verification URLs without fetching untrusted external links.',
            },
            {
              key: 'enable_malware_scan',
              title: 'Upload Malware & Active-PDF Script Scanner',
              desc: 'Rejects EICAR signatures and PDF files containing embedded JavaScript, Launch, or OpenAction triggers.',
            },
            {
              key: 'auto_generate_pdf_report',
              title: 'Automatic Tamper-Hashed PDF Report Generation',
              desc: 'Generates ReportLab verification PDF with validation QR code at completion of Step 10.',
            },
          ].map((item) => (
            <label key={item.key} className="flex items-start gap-3 p-3.5 rounded-xl bg-slate-50 border border-slate-200 cursor-pointer">
              <input
                type="checkbox"
                disabled={!isAdmin}
                checked={Boolean(policy[item.key as keyof Policy])}
                onChange={(e) => setPolicy({ ...policy, [item.key]: e.target.checked })}
                className="mt-1"
              />
              <div>
                <p className="text-sm font-semibold text-navy-900">{item.title}</p>
                <p className="text-xs text-slate-500">{item.desc}</p>
              </div>
            </label>
          ))}
        </div>

        {isAdmin ? (
          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <button
              type="button"
              onClick={handlePurge}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-rose-300 text-rose-700 hover:bg-rose-50 text-xs font-semibold"
            >
              <Trash2 className="w-3.5 h-3.5" /> Run Data Retention Purge Now
            </button>
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-navy-800 hover:bg-navy-700 text-white text-sm font-semibold"
            >
              <Save className="w-4 h-4" /> Save Policy
            </button>
          </div>
        ) : (
          <p className="text-xs text-slate-500">Only Administrators can modify platform-wide security policies.</p>
        )}
      </form>
    </div>
  )
}
