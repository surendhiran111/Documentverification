import React, { useState } from 'react'
import { useNavigate, useSearchParams, Link } from 'react-router-dom'
import { ShieldCheck, Lock, Mail, User as UserIcon, Building, ArrowRight } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'

export function AuthPage() {
  const [params] = useSearchParams()
  const [mode, setMode] = useState<'login' | 'register'>(params.get('mode') === 'register' ? 'register' : 'login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [role, setRole] = useState<'candidate' | 'recruiter'>('recruiter')
  const [organization, setOrganization] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const { login, register } = useAuth()
  const { pushToast } = useToast()
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      if (mode === 'login') {
        await login(email, password)
        pushToast('success', 'Signed in to CertiVerify AI')
      } else {
        await register({ email, password, full_name: fullName, role, organization: organization || undefined })
        pushToast('success', 'Account created successfully')
      }
      navigate('/dashboard')
    } catch (err) {
      pushToast('error', 'Authentication error', err instanceof Error ? err.message : 'Please check credentials')
    } finally {
      setSubmitting(false)
    }
  }

  const fillDemo = (demoEmail: string, demoPwd: string) => {
    setMode('login')
    setEmail(demoEmail)
    setPassword(demoPwd)
  }

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-slate-50">
      <div className="hidden lg:flex flex-col justify-between bg-navy-900 text-white p-12">
        <Link to="/" className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center">
            <ShieldCheck className="w-6 h-6 text-white" />
          </div>
          <div>
            <span className="font-bold text-xl block">CertiVerify AI</span>
            <span className="text-xs text-slate-400">Enterprise Credential Verification</span>
          </div>
        </Link>

        <div className="max-w-md space-y-5">
          <h1 className="text-3xl font-bold leading-snug">
            Role-Based Verification Built for High-Trust Hiring &amp; Admissions
          </h1>
          <p className="text-slate-300 text-sm leading-relaxed">
            Administrators manage trusted institutional registries, recruiters verify candidate credentials with full forensic transparency,
            and candidates track real-time verification progress.
          </p>
          <div className="bg-slate-800/70 border border-slate-700 rounded-xl p-4 space-y-2.5">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Quick Demo Accounts</p>
            <div className="grid grid-cols-1 gap-2">
              <button
                type="button"
                onClick={() => fillDemo('admin@certiverify.ai', 'Admin@12345')}
                className="text-left px-3 py-2 rounded-lg bg-slate-900/70 hover:bg-slate-800 border border-slate-700 text-xs flex justify-between"
              >
                <span className="font-semibold text-blue-300">Administrator</span>
                <span className="font-mono text-slate-400">admin@certiverify.ai</span>
              </button>
              <button
                type="button"
                onClick={() => fillDemo('recruiter@acme-hr.com', 'Recruiter@123')}
                className="text-left px-3 py-2 rounded-lg bg-slate-900/70 hover:bg-slate-800 border border-slate-700 text-xs flex justify-between"
              >
                <span className="font-semibold text-emerald-300">Recruiter / Verifier</span>
                <span className="font-mono text-slate-400">recruiter@acme-hr.com</span>
              </button>
              <button
                type="button"
                onClick={() => fillDemo('candidate@student.edu', 'Candidate@123')}
                className="text-left px-3 py-2 rounded-lg bg-slate-900/70 hover:bg-slate-800 border border-slate-700 text-xs flex justify-between"
              >
                <span className="font-semibold text-amber-300">Candidate / Student</span>
                <span className="font-mono text-slate-400">candidate@student.edu</span>
              </button>
            </div>
          </div>
        </div>

        <p className="text-xs text-slate-500">Argon2id Password Hashing · JWT RBAC · SSRF &amp; Malware Hardened</p>
      </div>

      <div className="flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md bg-white border border-slate-200 rounded-2xl shadow-sm p-8">
          <div className="flex gap-2 p-1 bg-slate-100 rounded-xl mb-6">
            <button
              type="button"
              onClick={() => setMode('login')}
              className={`flex-1 py-2 text-sm font-semibold rounded-lg transition-colors ${
                mode === 'login' ? 'bg-white text-navy-900 shadow-sm' : 'text-slate-600'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode('register')}
              className={`flex-1 py-2 text-sm font-semibold rounded-lg transition-colors ${
                mode === 'register' ? 'bg-white text-navy-900 shadow-sm' : 'text-slate-600'
              }`}
            >
              Create Account
            </button>
          </div>

          <h2 className="text-2xl font-bold text-navy-900">
            {mode === 'login' ? 'Welcome back' : 'Register for CertiVerify AI'}
          </h2>
          <p className="text-sm text-slate-500 mt-1 mb-6">
            {mode === 'login' ? 'Sign in to access your verification workspace.' : 'Create a Recruiter or Candidate account.'}
          </p>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">Full Name</label>
                  <div className="relative">
                    <UserIcon className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                    <input
                      type="text"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="Rohan Verma"
                      className="w-full pl-9 pr-3 py-2.5 border border-slate-300 rounded-xl text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">Account Role</label>
                    <select
                      value={role}
                      onChange={(e) => setRole(e.target.value as 'candidate' | 'recruiter')}
                      className="w-full px-3 py-2.5 border border-slate-300 rounded-xl text-sm bg-white focus:ring-2 focus:ring-blue-500 outline-none"
                    >
                      <option value="recruiter">Recruiter / Verifier</option>
                      <option value="candidate">Candidate / Student</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">Organization</label>
                    <div className="relative">
                      <Building className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                      <input
                        type="text"
                        value={organization}
                        onChange={(e) => setOrganization(e.target.value)}
                        placeholder="Optional"
                        className="w-full pl-9 pr-3 py-2.5 border border-slate-300 rounded-xl text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                      />
                    </div>
                  </div>
                </div>
              </>
            )}

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">Email Address</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@company.com"
                  className="w-full pl-9 pr-3 py-2.5 border border-slate-300 rounded-xl text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 8 characters"
                  className="w-full pl-9 pr-3 py-2.5 border border-slate-300 rounded-xl text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 px-4 rounded-xl bg-navy-800 hover:bg-navy-700 disabled:opacity-60 text-white font-semibold text-sm flex items-center justify-center gap-2 transition-colors"
            >
              {submitting ? 'Authenticating...' : mode === 'login' ? 'Sign In' : 'Create Account'}
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>
        </div>
      </div>
    </div>
  )
}
