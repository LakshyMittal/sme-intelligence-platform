import { useState } from 'react'
import api from '../utils/api'
import toast from 'react-hot-toast'
import { CreditCard, Loader2, Copy, CheckCircle, Clock, IndianRupee } from 'lucide-react'

const STATUS_CONFIG = {
  pending: { label: 'Pending', cls: 'bg-slate-100 text-slate-600' },
  paid: { label: 'Paid', cls: 'bg-green-100 text-green-700' },
  approved: { label: 'Approved', cls: 'bg-blue-100 text-blue-700' },
}

export default function MilestonePage() {
  const [form, setForm] = useState({
    project_name: '',
    contract_text: '',
    total_value: '',
    freelancer_email: '',
  })
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  const handleCreate = async () => {
    if (!form.contract_text.trim()) return toast.error('Contract text is required')
    if (!form.total_value || Number(form.total_value) <= 0) return toast.error('Enter a valid project value')

    setLoading(true)
    setResult(null)
    try {
      const res = await api.post('/milestone/create', {
        project_name: form.project_name || 'New Project',
        contract_text: form.contract_text,
        total_value: Number(form.total_value),
        freelancer_email: form.freelancer_email,
      })
      setResult(res.data.data)
      toast.success('Milestone plan created!')
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to create plan')
    } finally {
      setLoading(false)
    }
  }

  const copyLink = (link) => {
    navigator.clipboard.writeText(link)
    toast.success('Payment link copied!')
  }

  return (
    <div className="max-w-4xl">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-800">Milestone Payment Guard</h1>
        <p className="text-slate-500 mt-1">Paste your contract — AI splits it into payment milestones with Razorpay links</p>
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* Form */}
        <div className="space-y-4">
          <div className="card p-5 space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Project Name</label>
              <input className="input" placeholder="e.g. Website Redesign" value={form.project_name}
                onChange={(e) => setForm({ ...form, project_name: e.target.value })} />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Total Project Value (₹)</label>
              <input className="input font-mono" type="number" placeholder="50000" value={form.total_value}
                onChange={(e) => setForm({ ...form, total_value: e.target.value })} />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Freelancer Email (optional)</label>
              <input className="input" type="email" placeholder="freelancer@example.com" value={form.freelancer_email}
                onChange={(e) => setForm({ ...form, freelancer_email: e.target.value })} />
            </div>
          </div>

          <div className="card p-5">
            <label className="block text-sm font-medium text-slate-700 mb-1.5">Contract Text</label>
            <textarea
              className="input h-52 resize-none text-xs font-mono"
              placeholder="Paste your contract, work order, or agreement here...&#10;&#10;AI will automatically extract payment milestones.&#10;&#10;Example:&#10;Phase 1: Design mockups — 30% upfront&#10;Phase 2: Development — 40% on review&#10;Phase 3: Launch — 30% on delivery"
              value={form.contract_text}
              onChange={(e) => setForm({ ...form, contract_text: e.target.value })}
            />
          </div>

          <button
            onClick={handleCreate}
            disabled={loading}
            className="btn-primary w-full py-2.5 flex items-center justify-center gap-2"
          >
            {loading ? <><Loader2 size={16} className="animate-spin" /> Parsing contract...</> : <><CreditCard size={16} /> Generate Milestone Plan</>}
          </button>
        </div>

        {/* Results */}
        <div>
          {result ? (
            <div className="card p-5 space-y-4">
              <div>
                <h3 className="font-semibold text-slate-800">{result.project_name}</h3>
                <p className="text-sm text-slate-500 mt-0.5">
                  Total: <span className="font-mono font-semibold text-slate-700">₹{Number(result.total_value).toLocaleString('en-IN')}</span>
                </p>
              </div>

              <div className="space-y-3">
                {result.milestones?.map((m, i) => {
                  const status = STATUS_CONFIG[m.status] || STATUS_CONFIG.pending
                  return (
                    <div key={i} className="border border-slate-200 rounded-xl p-4 space-y-2">
                      <div className="flex items-start justify-between">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="w-5 h-5 rounded-full bg-primary-100 text-primary-700 text-xs font-bold flex items-center justify-center">
                              {i + 1}
                            </span>
                            <span className="font-semibold text-slate-800 text-sm">{m.name}</span>
                          </div>
                          <p className="text-xs text-slate-500 mt-1 ml-7">{m.description}</p>
                        </div>
                        <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${status.cls}`}>
                          {status.label}
                        </span>
                      </div>

                      <div className="flex items-center justify-between ml-7">
                        <div className="flex items-center gap-3 text-sm">
                          <span className="font-mono font-semibold">₹{Number(m.amount).toLocaleString('en-IN')}</span>
                          <span className="text-slate-400">({m.percentage}%)</span>
                          {m.due_days > 0 && (
                            <span className="flex items-center gap-1 text-slate-400 text-xs">
                              <Clock size={12} /> Day {m.due_days}
                            </span>
                          )}
                        </div>
                      </div>

                      {m.payment_link && (
                        <div className="ml-7 flex items-center gap-2">
                          <a
                            href={m.payment_link}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-xs text-primary-600 hover:underline truncate max-w-[200px]"
                          >
                            {m.payment_link}
                          </a>
                          <button
                            onClick={() => copyLink(m.payment_link)}
                            className="text-slate-400 hover:text-slate-600 flex-shrink-0"
                          >
                            <Copy size={13} />
                          </button>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>

              <div className="border-t pt-3 flex items-center justify-between">
                <span className="text-sm text-slate-500">{result.milestones?.length} milestones created</span>
                <CheckCircle size={16} className="text-green-500" />
              </div>
            </div>
          ) : (
            <div className="card p-12 h-full flex items-center justify-center text-center">
              <div>
                <CreditCard size={48} className="text-slate-200 mx-auto mb-3" />
                <p className="text-slate-400 text-sm">AI-generated milestones with payment links will appear here</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
