import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import api from '../utils/api'
import { FileText, Shield, CreditCard, TrendingUp, Plus, ArrowRight } from 'lucide-react'

function StatCard({ icon: Icon, label, value, color, loading }) {
  return (
    <div className="card p-6">
      <div className="flex items-center justify-between mb-4">
        <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${color}`}>
          <Icon size={20} className="text-white" />
        </div>
      </div>
      <p className="text-2xl font-bold text-slate-800">
        {loading ? '—' : value}
      </p>
      <p className="text-sm text-slate-500 mt-1">{label}</p>
    </div>
  )
}

export default function DashboardPage() {
  const { user } = useAuth()
  const [invoices, setInvoices] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get('/invoice/list?limit=5')
      .then((res) => setInvoices(res.data.data?.invoices || []))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  const totalGST = invoices.reduce((sum, inv) => {
    const cgst = inv.extracted?.cgst || 0
    const sgst = inv.extracted?.sgst || 0
    const igst = inv.extracted?.igst || 0
    return sum + cgst + sgst + igst
  }, 0)

  return (
    <div>
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-800">
          Good {new Date().getHours() < 12 ? 'morning' : 'afternoon'}, {user?.name?.split(' ')[0]} 👋
        </h1>
        <p className="text-slate-500 mt-1">Here's your business overview</p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-4 gap-4 mb-8">
        <StatCard icon={FileText} label="Invoices This Month" value={invoices.length} color="bg-blue-500" loading={loading} />
        <StatCard icon={TrendingUp} label="GST Collected (₹)" value={`₹${totalGST.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`} color="bg-emerald-500" loading={loading} />
        <StatCard icon={Shield} label="Suppliers Verified" value="—" color="bg-violet-500" loading={false} />
        <StatCard icon={CreditCard} label="Active Milestones" value="—" color="bg-amber-500" loading={false} />
      </div>

      {/* Quick Actions */}
      <div className="grid grid-cols-3 gap-4 mb-8">
        {[
          { to: '/invoice', icon: FileText, label: 'Parse Invoice', desc: 'Upload & extract GST data', color: 'text-blue-600 bg-blue-50' },
          { to: '/supplier', icon: Shield, label: 'Verify Supplier', desc: 'Check GSTIN & trust score', color: 'text-violet-600 bg-violet-50' },
          { to: '/milestone', icon: CreditCard, label: 'New Milestone Plan', desc: 'Create payment milestones', color: 'text-amber-600 bg-amber-50' },
        ].map(({ to, icon: Icon, label, desc, color }) => (
          <Link key={to} to={to} className="card p-5 hover:border-primary-300 hover:shadow-md transition-all group">
            <div className={`w-10 h-10 rounded-lg flex items-center justify-center mb-3 ${color}`}>
              <Icon size={20} />
            </div>
            <p className="font-semibold text-slate-800">{label}</p>
            <p className="text-sm text-slate-500 mt-0.5">{desc}</p>
            <div className="flex items-center gap-1 mt-3 text-primary-600 text-sm font-medium opacity-0 group-hover:opacity-100 transition-opacity">
              Get started <ArrowRight size={14} />
            </div>
          </Link>
        ))}
      </div>

      {/* Recent Invoices */}
      <div className="card">
        <div className="flex items-center justify-between p-5 border-b">
          <h2 className="font-semibold text-slate-800">Recent Invoices</h2>
          <Link to="/invoice" className="text-sm text-primary-600 hover:underline">View all</Link>
        </div>

        {loading ? (
          <div className="p-8 text-center text-slate-400 text-sm">Loading...</div>
        ) : invoices.length === 0 ? (
          <div className="p-8 text-center">
            <FileText size={32} className="text-slate-300 mx-auto mb-2" />
            <p className="text-slate-500 text-sm">No invoices yet.</p>
            <Link to="/invoice" className="text-primary-600 text-sm hover:underline mt-1 inline-block">
              Upload your first invoice →
            </Link>
          </div>
        ) : (
          <table className="w-full">
            <thead>
              <tr className="text-xs text-slate-500 border-b">
                <th className="text-left px-5 py-3 font-medium">Vendor</th>
                <th className="text-left px-5 py-3 font-medium">Date</th>
                <th className="text-right px-5 py-3 font-medium">Total</th>
                <th className="text-right px-5 py-3 font-medium">GST</th>
                <th className="text-right px-5 py-3 font-medium">Confidence</th>
              </tr>
            </thead>
            <tbody>
              {invoices.map((inv) => {
                const gst = (inv.extracted?.cgst || 0) + (inv.extracted?.sgst || 0) + (inv.extracted?.igst || 0)
                const conf = Math.round((inv.extraction_confidence || 0) * 100)
                return (
                  <tr key={inv._id} className="border-b last:border-0 hover:bg-slate-50 transition-colors">
                    <td className="px-5 py-3 text-sm font-medium text-slate-800">
                      {inv.extracted?.vendor_name || '—'}
                    </td>
                    <td className="px-5 py-3 text-sm text-slate-500">
                      {inv.extracted?.invoice_date || '—'}
                    </td>
                    <td className="px-5 py-3 text-sm text-right font-mono">
                      ₹{(inv.extracted?.grand_total || 0).toLocaleString('en-IN')}
                    </td>
                    <td className="px-5 py-3 text-sm text-right font-mono text-emerald-600">
                      ₹{gst.toLocaleString('en-IN')}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${
                        conf >= 90 ? 'bg-green-100 text-green-700' :
                        conf >= 70 ? 'bg-amber-100 text-amber-700' :
                        'bg-red-100 text-red-700'
                      }`}>
                        {conf}%
                      </span>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
