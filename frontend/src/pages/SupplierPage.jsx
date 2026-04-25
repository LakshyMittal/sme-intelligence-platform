import { useState } from 'react'
import api from '../utils/api'
import toast from 'react-hot-toast'
import { Shield, Search, Download, Loader2, CheckCircle, AlertTriangle, XCircle, HelpCircle } from 'lucide-react'

const RISK_CONFIG = {
  LOW_RISK: { label: 'Low Risk', icon: CheckCircle, cls: 'text-green-600', badge: 'badge-low', ring: 'stroke-green-500' },
  MEDIUM_RISK: { label: 'Medium Risk', icon: AlertTriangle, cls: 'text-amber-600', badge: 'badge-medium', ring: 'stroke-amber-500' },
  HIGH_RISK: { label: 'High Risk', icon: XCircle, cls: 'text-red-600', badge: 'badge-high', ring: 'stroke-red-500' },
  UNVERIFIED: { label: 'Unverified', icon: HelpCircle, cls: 'text-slate-500', badge: 'badge-unverified', ring: 'stroke-slate-400' },
}

function TrustGauge({ score }) {
  const r = 52
  const circ = 2 * Math.PI * r
  const filled = (score / 100) * circ

  return (
    <div className="flex items-center justify-center">
      <svg width="130" height="130" viewBox="0 0 130 130">
        <circle cx="65" cy="65" r={r} fill="none" stroke="#e2e8f0" strokeWidth="10" />
        <circle
          cx="65" cy="65" r={r} fill="none"
          stroke={score >= 70 ? '#22c55e' : score >= 40 ? '#f59e0b' : '#ef4444'}
          strokeWidth="10"
          strokeDasharray={`${filled} ${circ}`}
          strokeLinecap="round"
          transform="rotate(-90 65 65)"
          className="transition-all duration-700"
        />
        <text x="65" y="60" textAnchor="middle" fontSize="24" fontWeight="700" fill="#1e293b">{score}</text>
        <text x="65" y="76" textAnchor="middle" fontSize="11" fill="#94a3b8">/100</text>
      </svg>
    </div>
  )
}

export default function SupplierPage() {
  const [gstin, setGstin] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  const handleVerify = async () => {
    const cleaned = gstin.trim().toUpperCase()
    if (cleaned.length !== 15) return toast.error('GSTIN must be 15 characters')

    setLoading(true)
    setResult(null)

    try {
      const res = await api.get(`/supplier/verify?gstin=${cleaned}`)
      setResult(res.data.data)
      toast.success(res.data.data._from_cache ? 'Loaded from cache' : 'Verification complete!')
    } catch (err) {
      toast.error(err.response?.data?.error || 'Verification failed')
    } finally {
      setLoading(false)
    }
  }

  const handleDownloadPDF = async () => {
    if (!result?.gstin) return
    try {
      const res = await api.get(`/supplier/${result.gstin}/pdf`, { responseType: 'blob' })
      const url = URL.createObjectURL(res.data)
      const a = document.createElement('a')
      a.href = url
      a.download = `supplier_${result.gstin}.pdf`
      a.click()
      URL.revokeObjectURL(url)
    } catch {
      toast.error('PDF download failed')
    }
  }

  const risk = result ? RISK_CONFIG[result.risk_class] || RISK_CONFIG.UNVERIFIED : null
  const gData = result?.gstin_data || {}

  return (
    <div className="max-w-4xl">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-800">Supplier Trust Score</h1>
        <p className="text-slate-500 mt-1">Enter a supplier's GSTIN to verify their legitimacy and get an AI-powered risk assessment</p>
      </div>

      {/* Search */}
      <div className="card p-6 mb-6">
        <label className="block text-sm font-medium text-slate-700 mb-2">Supplier GSTIN</label>
        <div className="flex gap-3">
          <input
            className="input flex-1 font-mono uppercase"
            placeholder="e.g. 27AAPFU0939F1ZV"
            value={gstin}
            onChange={(e) => setGstin(e.target.value.toUpperCase())}
            onKeyDown={(e) => e.key === 'Enter' && handleVerify()}
            maxLength={15}
          />
          <button
            onClick={handleVerify}
            disabled={loading || gstin.length !== 15}
            className="btn-primary px-6 flex items-center gap-2"
          >
            {loading ? <Loader2 size={16} className="animate-spin" /> : <Search size={16} />}
            {loading ? 'Verifying...' : 'Verify'}
          </button>
        </div>
        <p className="text-xs text-slate-400 mt-2">Results are cached for 24 hours to avoid repeated API calls</p>
      </div>

      {/* Loading steps */}
      {loading && (
        <div className="card p-6 mb-6">
          <p className="text-sm font-medium text-slate-700 mb-3">Verification in progress...</p>
          <div className="space-y-2">
            {['Validating GSTIN format', 'Fetching GST registration data', 'Checking MCA records', 'Computing trust score', 'Generating AI summary'].map((step, i) => (
              <div key={i} className="flex items-center gap-2 text-sm text-slate-500">
                <Loader2 size={14} className="animate-spin text-primary-500" />
                {step}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Results */}
      {result && risk && (
        <div className="grid grid-cols-3 gap-6">
          {/* Score card */}
          <div className="card p-6 text-center col-span-1">
            <TrustGauge score={result.trust_score} />
            <div className={`mt-3 font-semibold ${risk.cls}`}>{risk.label}</div>
            <span className={`mt-1 inline-block ${risk.badge}`}>
              {result.risk_class?.replace('_', ' ')}
            </span>
            {result._from_cache && (
              <p className="text-xs text-slate-400 mt-2">From cache</p>
            )}
          </div>

          {/* Details */}
          <div className="col-span-2 space-y-4">
            {/* Business Info */}
            <div className="card p-5">
              <h3 className="font-semibold text-slate-800 mb-3">Business Information</h3>
              <div className="grid grid-cols-2 gap-3">
                {[
                  ['GSTIN', result.gstin],
                  ['Legal Name', gData.legal_name],
                  ['Trade Name', gData.trade_name || '—'],
                  ['Status', gData.status],
                  ['Taxpayer Type', gData.taxpayer_type],
                  ['Registered', gData.registration_date],
                  ['Last Return', gData.last_return_filed],
                ].map(([label, val]) => val && (
                  <div key={label}>
                    <p className="text-xs text-slate-400 uppercase tracking-wide">{label}</p>
                    <p className="text-sm font-medium text-slate-800 font-mono">{val}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Risk Flags */}
            {result.risk_flags?.length > 0 && (
              <div className="card p-5">
                <h3 className="font-semibold text-slate-800 mb-3">Risk Flags</h3>
                <div className="space-y-2">
                  {result.risk_flags.map((flag, i) => (
                    <div key={i} className="flex items-center gap-2 text-sm text-amber-700 bg-amber-50 px-3 py-2 rounded-lg">
                      <AlertTriangle size={14} /> {flag}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* AI Summary */}
            {result.ai_summary && (
              <div className="card p-5">
                <h3 className="font-semibold text-slate-800 mb-2">AI Risk Assessment</h3>
                <p className="text-sm text-slate-600 leading-relaxed">{result.ai_summary}</p>
              </div>
            )}

            <button onClick={handleDownloadPDF} className="btn-secondary w-full flex items-center justify-center gap-2 text-sm">
              <Download size={15} /> Download Due Diligence PDF
            </button>
          </div>
        </div>
      )}

      {/* Empty state */}
      {!result && !loading && (
        <div className="card p-12 text-center">
          <Shield size={48} className="text-slate-200 mx-auto mb-3" />
          <p className="text-slate-400 text-sm">Enter a GSTIN above to verify a supplier</p>
        </div>
      )}
    </div>
  )
}
