import { CheckCircle2, AlertOctagon, HelpCircle, Clock } from 'lucide-react'
import type { DecisionType } from '../types'

export function DecisionBadge({ decision }: { decision?: DecisionType | string | null }) {
  const val = decision || 'PENDING'
  const styles: Record<string, { bg: string; text: string; border: string; icon: JSX.Element; label: string }> = {
    VERIFIED: {
      bg: 'bg-emerald-50',
      text: 'text-emerald-700',
      border: 'border-emerald-200',
      icon: <CheckCircle2 className="w-3.5 h-3.5" />,
      label: 'Verified',
    },
    SUSPICIOUS: {
      bg: 'bg-rose-50',
      text: 'text-rose-700',
      border: 'border-rose-200',
      icon: <AlertOctagon className="w-3.5 h-3.5" />,
      label: 'Suspicious',
    },
    NOT_VERIFIED: {
      bg: 'bg-amber-50',
      text: 'text-amber-700',
      border: 'border-amber-200',
      icon: <HelpCircle className="w-3.5 h-3.5" />,
      label: 'Not Verified',
    },
    MANUAL_REVIEW_REQUIRED: {
      bg: 'bg-blue-50',
      text: 'text-blue-700',
      border: 'border-blue-200',
      icon: <Clock className="w-3.5 h-3.5" />,
      label: 'Manual Review Required',
    },
  }
  const s = styles[val] || {
    bg: 'bg-slate-100',
    text: 'text-slate-700',
    border: 'border-slate-200',
    icon: <Clock className="w-3.5 h-3.5" />,
    label: val,
  }
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border ${s.bg} ${s.text} ${s.border}`}>
      {s.icon}
      {s.label}
    </span>
  )
}

export function SkeletonCard() {
  return (
    <div className="bg-white border border-slate-200 rounded-xl p-5 animate-pulse">
      <div className="h-3 w-24 bg-slate-200 rounded mb-3" />
      <div className="h-7 w-16 bg-slate-200 rounded mb-2" />
      <div className="h-3 w-32 bg-slate-100 rounded" />
    </div>
  )
}
