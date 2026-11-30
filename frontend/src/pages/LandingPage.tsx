import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  ShieldCheck,
  ScanLine,
  Database,
  QrCode,
  FileSearch,
  FileCheck2,
  ArrowRight,
  Lock,
  Sparkles,
} from 'lucide-react'

export function LandingPage() {
  const pillars = [
    {
      icon: ScanLine,
      title: 'AI OCR + Coordinate Extraction',
      desc: 'PyMuPDF and EasyOCR extract 11 structured fields with bounding-box citations and editable review.',
    },
    {
      icon: Database,
      title: 'Authoritative Record Matching',
      desc: 'Cross-checks candidate name, ID, institution, course, and dates against approved institutional registries.',
    },
    {
      icon: FileSearch,
      title: 'Forensic Manipulation Indicators',
      desc: 'Error Level Analysis (ELA), noise consistency, text-region checks, metadata, and IsolationForest anomaly scoring.',
    },
    {
      icon: QrCode,
      title: 'SSRF-Safe QR & Duplicate Guards',
      desc: 'Validates QR domains against approved issuers without blindly fetching arbitrary URLs; detects SHA-256 & pHash duplicates.',
    },
  ]

  return (
    <div className="min-h-screen bg-white text-slate-900">
      <header className="border-b border-slate-200 bg-white/90 backdrop-blur sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-navy-800 flex items-center justify-center">
              <ShieldCheck className="w-5 h-5 text-blue-400" />
            </div>
            <span className="font-bold text-lg tracking-tight text-navy-900">CertiVerify AI</span>
          </div>
          <div className="flex items-center gap-3">
            <Link to="/auth" className="text-sm font-medium text-slate-600 hover:text-navy-900 px-3 py-2">
              Sign In
            </Link>
            <Link
              to="/auth?mode=register"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-navy-800 hover:bg-navy-700 text-white text-sm font-semibold transition-colors"
            >
              Get Started <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      </header>

      <section className="relative overflow-hidden bg-gradient-to-b from-navy-950 via-navy-900 to-navy-800 text-white py-20 px-6">
        <div className="max-w-6xl mx-auto grid lg:grid-cols-2 gap-12 items-center">
          <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45 }}>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/15 border border-blue-400/30 text-blue-300 text-xs font-semibold mb-6">
              <Sparkles className="w-3.5 h-3.5" />
              Evidence-First Academic & Credential Verification
            </div>
            <h1 className="text-4xl md:text-5xl font-bold tracking-tight leading-[1.12]">
              Verify Certificates with Institutional Proof &amp; Forensic Transparency
            </h1>
            <p className="mt-5 text-slate-300 text-lg leading-relaxed">
              CertiVerify AI combines OCR extraction, trusted institutional record matching, QR domain validation,
              perceptual duplicate detection, and image forensic indicators into one auditable workflow.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link
                to="/auth"
                className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold text-sm shadow-lg shadow-blue-600/25"
              >
                Launch Verification Console <ArrowRight className="w-4 h-4" />
              </Link>
              <a
                href="#architecture"
                className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-white/10 hover:bg-white/15 text-white font-semibold text-sm border border-white/15"
              >
                Explore 10-Step Workflow
              </a>
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.45, delay: 0.1 }}
            className="bg-slate-900/90 border border-slate-700/70 rounded-2xl p-6 shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-slate-800 pb-4 mb-4">
              <span className="text-xs font-mono text-slate-400">VERIFICATION DECISION ENGINE</span>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                VERIFIED
              </span>
            </div>
            <div className="space-y-3 text-sm">
              <div className="flex justify-between p-3 rounded-lg bg-slate-800/70">
                <span className="text-slate-400">OCR Extraction Confidence</span>
                <span className="font-mono font-semibold text-white">98.4% (Legibility only)</span>
              </div>
              <div className="flex justify-between p-3 rounded-lg bg-slate-800/70">
                <span className="text-slate-400">Authoritative Record Match</span>
                <span className="font-mono font-semibold text-emerald-400">100.0% (6/6 fields)</span>
              </div>
              <div className="flex justify-between p-3 rounded-lg bg-slate-800/70">
                <span className="text-slate-400">Visual Anomaly Indicator</span>
                <span className="font-mono font-semibold text-blue-300">0.08 (Advisory low)</span>
              </div>
              <div className="p-3 rounded-lg bg-blue-950/50 border border-blue-800/60 text-xs text-blue-200 flex gap-2">
                <Lock className="w-4 h-4 shrink-0 mt-0.5 text-blue-400" />
                <span>
                  CertiVerify AI never marks a certificate genuine from visual appearance alone and never flags unregistered documents as forged automatically.
                </span>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      <section id="architecture" className="max-w-6xl mx-auto py-16 px-6">
        <div className="text-center max-w-2xl mx-auto mb-12">
          <h2 className="text-3xl font-bold text-navy-900">Built for Universities, HR Teams &amp; Compliance</h2>
          <p className="mt-3 text-slate-600">
            Every decision separates OCR legibility, authoritative database matching, and preliminary forensic signals.
          </p>
        </div>
        <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6">
          {pillars.map((p) => {
            const Icon = p.icon
            return (
              <div key={p.title} className="bg-slate-50 border border-slate-200 rounded-2xl p-6 hover:border-blue-300 transition-colors">
                <div className="w-10 h-10 rounded-xl bg-navy-800 text-blue-400 flex items-center justify-center mb-4">
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="font-semibold text-navy-900 mb-2">{p.title}</h3>
                <p className="text-sm text-slate-600 leading-relaxed">{p.desc}</p>
              </div>
            )
          })}
        </div>

        <div className="mt-12 bg-navy-900 text-white rounded-2xl p-8 flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="flex items-start gap-4">
            <FileCheck2 className="w-8 h-8 text-emerald-400 shrink-0 mt-1" />
            <div>
              <h3 className="text-lg font-semibold">Tamper-Evident PDF Reports with QR Validation</h3>
              <p className="text-sm text-slate-300 mt-1">
                Download audit-ready PDF reports stamped with SHA-256 integrity hashes and authenticated validation QR codes.
              </p>
            </div>
          </div>
          <Link
            to="/auth"
            className="px-5 py-2.5 rounded-xl bg-white text-navy-900 font-semibold text-sm hover:bg-slate-100 shrink-0"
          >
            Sign In to Platform
          </Link>
        </div>
      </section>
    </div>
  )
}
