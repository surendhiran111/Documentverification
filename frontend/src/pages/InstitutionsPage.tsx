import React, { useEffect, useState } from 'react'
import { Building2, Plus, Upload, CheckCircle2, Trash2 } from 'lucide-react'
import { apiFetch, getApiBase, getStoredToken } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import type { Institution, TrustedRecord } from '../types'

export function InstitutionsPage() {
  const { user } = useAuth()
  const { pushToast } = useToast()
  const isAdmin = user?.role === 'admin'

  const [institutions, setInstitutions] = useState<Institution[]>([])
  const [records, setRecords] = useState<TrustedRecord[]>([])
  const [selectedInstId, setSelectedInstId] = useState('')

  const [instForm, setInstForm] = useState({ name: '', code: '', domain: '', country: 'India' })
  const [recForm, setRecForm] = useState({
    institution_id: '',
    certificate_number: '',
    candidate_name: '',
    course_name: '',
    issue_date: '2025-06-15',
    grade: '',
    status: 'active',
  })

  const loadData = async () => {
    const [insts, recs] = await Promise.all([
      apiFetch<Institution[]>('/api/institutions'),
      apiFetch<TrustedRecord[]>('/api/institutions/records'),
    ])
    setInstitutions(insts)
    setRecords(recs)
    if (!recForm.institution_id && insts.length > 0) {
      setRecForm((p) => ({ ...p, institution_id: insts[0].id }))
      setSelectedInstId(insts[0].id)
    }
  }

  useEffect(() => {
    loadData().catch(() => {})
  }, [])

  const handleAddInstitution = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch('/api/institutions', { method: 'POST', body: JSON.stringify(instForm) })
      setInstForm({ name: '', code: '', domain: '', country: 'India' })
      pushToast('success', 'Institution registered')
      loadData()
    } catch (err) {
      pushToast('error', 'Failed to add institution', err instanceof Error ? err.message : '')
    }
  }

  const handleToggleApproval = async (inst: Institution) => {
    try {
      await apiFetch(`/api/institutions/${inst.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_approved: !inst.is_approved }),
      })
      pushToast('success', `${inst.code} approval updated`)
      loadData()
    } catch (err) {
      pushToast('error', 'Update failed', err instanceof Error ? err.message : '')
    }
  }

  const handleAddRecord = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch('/api/institutions/records', { method: 'POST', body: JSON.stringify(recForm) })
      setRecForm((p) => ({ ...p, certificate_number: '', candidate_name: '', course_name: '', grade: '' }))
      pushToast('success', 'Trusted record added')
      loadData()
    } catch (err) {
      pushToast('error', 'Failed to add record', err instanceof Error ? err.message : '')
    }
  }

  const handleDeleteRecord = async (id: string) => {
    try {
      await apiFetch(`/api/institutions/records/${id}`, { method: 'DELETE' })
      pushToast('info', 'Trusted record deleted')
      loadData()
    } catch (err) {
      pushToast('error', 'Delete failed', err instanceof Error ? err.message : '')
    }
  }

  const handleBulkImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file || !selectedInstId) return
    const form = new FormData()
    form.append('file', file)
    try {
      const res = await fetch(`${getApiBase()}/api/institutions/${selectedInstId}/import`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${getStoredToken()}` },
        body: form,
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Import failed')
      pushToast('success', `Imported ${data.imported} records`, `${data.skipped} skipped`)
      loadData()
    } catch (err) {
      pushToast('error', 'Bulk import error', err instanceof Error ? err.message : '')
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Institutions &amp; Trusted Certificate Registry</h1>
        <p className="text-sm text-slate-500">Manage approved issuing authorities, trusted credential records, and CSV/Excel batch imports.</p>
      </div>

      {/* Institutions Grid */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-2xl overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200 flex items-center gap-2">
            <Building2 className="w-4 h-4 text-navy-800" />
            <h2 className="text-sm font-semibold text-navy-900">Issuing Institutions ({institutions.length})</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase">
                <tr>
                  <th className="text-left px-4 py-3">Institution</th>
                  <th className="text-left px-4 py-3">Domain</th>
                  <th className="text-left px-4 py-3">Mode</th>
                  <th className="text-left px-4 py-3">Status</th>
                  {isAdmin && <th className="text-right px-4 py-3">Action</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {institutions.map((inst) => (
                  <tr key={inst.id}>
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{inst.name}</p>
                      <p className="font-mono text-slate-500">{inst.code} · {inst.country}</p>
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-600">{inst.domain}</td>
                    <td className="px-4 py-3 text-slate-600">{inst.integration_mode}</td>
                    <td className="px-4 py-3">
                      <span className={`px-2 py-0.5 rounded-full font-semibold ${inst.is_approved ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-600'}`}>
                        {inst.is_approved ? 'Approved' : 'Unapproved'}
                      </span>
                    </td>
                    {isAdmin && (
                      <td className="px-4 py-3 text-right">
                        <button
                          onClick={() => handleToggleApproval(inst)}
                          className="text-blue-600 hover:underline font-semibold"
                        >
                          {inst.is_approved ? 'Suspend' : 'Approve'}
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {isAdmin && (
          <form onSubmit={handleAddInstitution} className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
            <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-1.5">
              <Plus className="w-4 h-4" /> Register Approved Institution
            </h2>
            <input
              required
              placeholder="Institution Full Name"
              value={instForm.name}
              onChange={(e) => setInstForm({ ...instForm, name: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-xl text-sm"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                required
                placeholder="Code (e.g. MIT)"
                value={instForm.code}
                onChange={(e) => setInstForm({ ...instForm, code: e.target.value.toUpperCase() })}
                className="px-3 py-2 border border-slate-300 rounded-xl text-sm"
              />
              <input
                required
                placeholder="Country"
                value={instForm.country}
                onChange={(e) => setInstForm({ ...instForm, country: e.target.value })}
                className="px-3 py-2 border border-slate-300 rounded-xl text-sm"
              />
            </div>
            <input
              required
              placeholder="Official Domain (e.g. university.edu)"
              value={instForm.domain}
              onChange={(e) => setInstForm({ ...instForm, domain: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-xl text-sm"
            />
            <button type="submit" className="w-full py-2 rounded-xl bg-navy-800 hover:bg-navy-700 text-white text-sm font-semibold">
              Add Institution
            </button>
          </form>
        )}
      </div>

      {/* Trusted Certificate Records */}
      <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600" /> Trusted Certificate Records ({records.length})
          </h2>
          {isAdmin && (
            <div className="flex items-center gap-2">
              <select
                value={selectedInstId}
                onChange={(e) => setSelectedInstId(e.target.value)}
                className="px-3 py-1.5 border border-slate-300 rounded-lg text-xs bg-white"
              >
                {institutions.map((i) => <option key={i.id} value={i.id}>{i.code}</option>)}
              </select>
              <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-navy-900 cursor-pointer">
                <Upload className="w-3.5 h-3.5" /> Import CSV / Excel
                <input type="file" accept=".csv,.xlsx" className="hidden" onChange={handleBulkImport} />
              </label>
            </div>
          )}
        </div>

        {isAdmin && (
          <form onSubmit={handleAddRecord} className="grid sm:grid-cols-6 gap-2.5 p-3.5 bg-slate-50 border border-slate-200 rounded-xl">
            <select
              value={recForm.institution_id}
              onChange={(e) => setRecForm({ ...recForm, institution_id: e.target.value })}
              className="px-2.5 py-2 border border-slate-300 rounded-lg text-xs bg-white"
            >
              {institutions.map((i) => <option key={i.id} value={i.id}>{i.code} - {i.name.slice(0, 18)}</option>)}
            </select>
            <input
              required
              placeholder="Certificate ID"
              value={recForm.certificate_number}
              onChange={(e) => setRecForm({ ...recForm, certificate_number: e.target.value })}
              className="px-2.5 py-2 border border-slate-300 rounded-lg text-xs bg-white"
            />
            <input
              required
              placeholder="Candidate Full Name"
              value={recForm.candidate_name}
              onChange={(e) => setRecForm({ ...recForm, candidate_name: e.target.value })}
              className="px-2.5 py-2 border border-slate-300 rounded-lg text-xs bg-white"
            />
            <input
              required
              placeholder="Course / Degree"
              value={recForm.course_name}
              onChange={(e) => setRecForm({ ...recForm, course_name: e.target.value })}
              className="px-2.5 py-2 border border-slate-300 rounded-lg text-xs bg-white"
            />
            <input
              required
              placeholder="Issue Date (YYYY-MM-DD)"
              value={recForm.issue_date}
              onChange={(e) => setRecForm({ ...recForm, issue_date: e.target.value })}
              className="px-2.5 py-2 border border-slate-300 rounded-lg text-xs bg-white"
            />
            <button type="submit" className="px-3 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold">
              Add Record
            </button>
          </form>
        )}

        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase">
              <tr>
                <th className="text-left px-4 py-2.5">Certificate ID</th>
                <th className="text-left px-4 py-2.5">Candidate</th>
                <th className="text-left px-4 py-2.5">Course / Degree</th>
                <th className="text-left px-4 py-2.5">Issue Date</th>
                <th className="text-left px-4 py-2.5">Status</th>
                {isAdmin && <th className="text-right px-4 py-2.5">Delete</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {records.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-2.5 font-mono font-semibold text-navy-900">{r.certificate_number}</td>
                  <td className="px-4 py-2.5 text-slate-800">{r.candidate_name}</td>
                  <td className="px-4 py-2.5 text-slate-600">{r.course_name}</td>
                  <td className="px-4 py-2.5 text-slate-500">{r.issue_date}</td>
                  <td className="px-4 py-2.5">
                    <span className={`px-2 py-0.5 rounded-full font-semibold ${r.status === 'active' ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'}`}>
                      {r.status}
                    </span>
                  </td>
                  {isAdmin && (
                    <td className="px-4 py-2.5 text-right">
                      <button onClick={() => handleDeleteRecord(r.id)} className="text-slate-400 hover:text-rose-600">
                        <Trash2 className="w-3.5 h-3.5 inline" />
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
