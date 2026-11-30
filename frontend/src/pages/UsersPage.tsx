import React, { useEffect, useState } from 'react'
import { Users, Shield, Plus } from 'lucide-react'
import { apiFetch } from '../api/client'
import { useToast } from '../context/ToastContext'
import type { User } from '../types'

interface AuditEntry {
  id: string
  user_id?: string
  action: string
  resource_type: string
  resource_id?: string
  ip_address?: string
  details: Record<string, unknown>
  created_at: string
}

export function UsersPage() {
  const { pushToast } = useToast()
  const [users, setUsers] = useState<User[]>([])
  const [logs, setLogs] = useState<AuditEntry[]>([])
  const [tab, setTab] = useState<'users' | 'audit'>('users')
  const [form, setForm] = useState({ email: '', full_name: '', password: '', role: 'recruiter', organization: '' })

  const load = async () => {
    const [u, l] = await Promise.all([
      apiFetch<User[]>('/api/users'),
      apiFetch<AuditEntry[]>('/api/users/audit-logs?limit=60'),
    ])
    setUsers(u)
    setLogs(l)
  }

  useEffect(() => {
    load().catch(() => {})
  }, [])

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch('/api/users', { method: 'POST', body: JSON.stringify(form) })
      setForm({ email: '', full_name: '', password: '', role: 'recruiter', organization: '' })
      pushToast('success', 'User created')
      load()
    } catch (err) {
      pushToast('error', 'Failed to create user', err instanceof Error ? err.message : '')
    }
  }

  const toggleActive = async (u: User) => {
    await apiFetch(`/api/users/${u.id}`, {
      method: 'PATCH',
      body: JSON.stringify({ is_active: !u.is_active }),
    })
    pushToast('info', `${u.email} ${u.is_active ? 'deactivated' : 'activated'}`)
    load()
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">User Management &amp; Security Audit Logs</h1>
          <p className="text-sm text-slate-500">Manage role-based access control and inspect immutable system audit events.</p>
        </div>
        <div className="flex gap-1 p-1 bg-slate-200/70 rounded-xl">
          <button
            onClick={() => setTab('users')}
            className={`px-4 py-1.5 rounded-lg text-xs font-semibold ${tab === 'users' ? 'bg-white text-navy-900 shadow-xs' : 'text-slate-600'}`}
          >
            Users ({users.length})
          </button>
          <button
            onClick={() => setTab('audit')}
            className={`px-4 py-1.5 rounded-lg text-xs font-semibold ${tab === 'audit' ? 'bg-white text-navy-900 shadow-xs' : 'text-slate-600'}`}
          >
            Audit Logs ({logs.length})
          </button>
        </div>
      </div>

      {tab === 'users' ? (
        <div className="grid lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 bg-white border border-slate-200 rounded-2xl overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-200 flex items-center gap-2">
              <Users className="w-4 h-4 text-navy-800" />
              <h2 className="text-sm font-semibold text-navy-900">Registered Accounts</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500 uppercase">
                  <tr>
                    <th className="text-left px-4 py-3">User</th>
                    <th className="text-left px-4 py-3">Role</th>
                    <th className="text-left px-4 py-3">Status</th>
                    <th className="text-right px-4 py-3">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {users.map((u) => (
                    <tr key={u.id}>
                      <td className="px-4 py-3">
                        <p className="font-semibold text-slate-900">{u.full_name}</p>
                        <p className="text-slate-500">{u.email}</p>
                      </td>
                      <td className="px-4 py-3 uppercase font-semibold text-blue-700">{u.role}</td>
                      <td className="px-4 py-3">
                        <span className={`px-2 py-0.5 rounded-full font-semibold ${u.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'}`}>
                          {u.is_active ? 'Active' : 'Suspended'}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button onClick={() => toggleActive(u)} className="text-blue-600 hover:underline font-semibold">
                          {u.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <form onSubmit={handleCreate} className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
            <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-1.5">
              <Plus className="w-4 h-4" /> Create User Account
            </h2>
            <input
              required
              placeholder="Full Name"
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-xl text-sm"
            />
            <input
              required
              type="email"
              placeholder="Email"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-xl text-sm"
            />
            <input
              required
              type="password"
              minLength={8}
              placeholder="Password (min 8 chars)"
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-xl text-sm"
            />
            <select
              value={form.role}
              onChange={(e) => setForm({ ...form, role: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-xl text-sm bg-white"
            >
              <option value="recruiter">Recruiter / Verifier</option>
              <option value="candidate">Candidate / Student</option>
              <option value="admin">Administrator</option>
            </select>
            <input
              placeholder="Organization"
              value={form.organization}
              onChange={(e) => setForm({ ...form, organization: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-xl text-sm"
            />
            <button type="submit" className="w-full py-2 rounded-xl bg-navy-800 hover:bg-navy-700 text-white text-sm font-semibold">
              Create Account
            </button>
          </form>
        </div>
      ) : (
        <div className="bg-white border border-slate-200 rounded-2xl overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200 flex items-center gap-2">
            <Shield className="w-4 h-4 text-navy-800" />
            <h2 className="text-sm font-semibold text-navy-900">Recent Audit Events</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase">
                <tr>
                  <th className="text-left px-4 py-3">Timestamp</th>
                  <th className="text-left px-4 py-3">Action</th>
                  <th className="text-left px-4 py-3">Resource</th>
                  <th className="text-left px-4 py-3">IP</th>
                  <th className="text-left px-4 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono">
                {logs.map((l) => (
                  <tr key={l.id}>
                    <td className="px-4 py-2.5 text-slate-500">{new Date(l.created_at).toLocaleString()}</td>
                    <td className="px-4 py-2.5 font-semibold text-navy-900">{l.action}</td>
                    <td className="px-4 py-2.5 text-slate-600">{l.resource_type}</td>
                    <td className="px-4 py-2.5 text-slate-500">{l.ip_address || '—'}</td>
                    <td className="px-4 py-2.5 text-slate-600 max-w-md truncate">{JSON.stringify(l.details)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
