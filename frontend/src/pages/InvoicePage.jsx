import { useState, useCallback } from 'react'
import { useDropzone } from 'react-dropzone'
import api from '../utils/api'
import toast from 'react-hot-toast'
import { Upload, FileText, CheckCircle, AlertTriangle, Download, Loader2, X } from 'lucide-react'

function ConfidenceBadge({ confidence }) {
  const pct = Math.round((confidence || 0) * 100)
  const cls = pct >= 90 ? 'bg-green-100 text-green-700' : pct >= 70 ? 'bg-amber-100 text-amber-700' : 'bg-red-100 text-red-700'
  return <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${cls}`}>{pct}% confident</span>
}

function ExtractedField({ label, value }) {
  if (!value && value !== 0) return null
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-xs text-slate-400 font-medium uppercase tracking-wide">{label}</span>
      <span className="text-sm text-slate-800 font-medium">{value}</span>
    </div>
  )
}

export default function InvoicePage() {
  const [mode, setMode] = useState('upload') // 'upload' | 'text'
  const [text, setText] = useState('')
  const [file, setFile] = useState(null)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  const onDrop = useCallback((acceptedFiles) => {
    if (acceptedFiles[0]) setFile(acceptedFiles[0])
  }, [])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'image/jpeg': [], 'image/png': [] },
    maxFiles: 1,
    maxSize: 10 * 1024 * 1024,
  })

  const handleParse = async () => {
    if (mode === 'upload' && !file) return toast.error('Please select an invoice image')
    if (mode === 'text' && !text.trim()) return toast.error('Please enter invoice text')

    setLoading(true)
    setResult(null)

    try {
      let res
      if (mode === 'upload') {
        const formData = new FormData()
        formData.append('file', file)
        res = await api.post('/invoice/parse', formData, {
          headers: { 'Content-Type': 'multipart/form-data' },
        })
      } else {
        res = await api.post('/invoice/parse', { text })
      }
      setResult(res.data.data)
      toast.success('Invoice parsed successfully!')
    } catch (err) {
      toast.error(err.response?.data?.error || 'Parsing failed')
    } finally {
      setLoading(false)
    }
  }

  const handleDownloadPDF = async () => {
    if (!result?.invoice_id) return
    try {
      const res = await api.get(`/invoice/${result.invoice_id}/pdf`, { responseType: 'blob' })
      const url = URL.createObjectURL(res.data)
      const a = document.createElement('a')
      a.href = url
      a.download = `invoice_${result.invoice_id}.pdf`
      a.click()
      URL.revokeObjectURL(url)
    } catch {
      toast.error('PDF download failed')
    }
  }

  const ext = result?.extracted || {}

  return (
    <div className="max-w-4xl">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-800">AI Invoice Parser</h1>
        <p className="text-slate-500 mt-1">Upload an invoice image or paste text — AI extracts all fields automatically</p>
      </div>

      {/* Mode Tabs */}
      <div className="flex gap-1 bg-slate-100 p-1 rounded-lg w-fit mb-6">
        {[['upload', 'Upload Image'], ['text', 'Paste Text']].map(([m, label]) => (
          <button
            key={m}
            onClick={() => setMode(m)}
            className={`px-4 py-1.5 rounded-md text-sm font-medium transition-all ${
              mode === m ? 'bg-white text-slate-800 shadow-sm' : 'text-slate-500 hover:text-slate-700'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* Input Panel */}
        <div className="space-y-4">
          {mode === 'upload' ? (
            <div>
              <div
                {...getRootProps()}
                className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all ${
                  isDragActive ? 'border-primary-500 bg-primary-50' : 'border-slate-200 hover:border-primary-300 hover:bg-slate-50'
                }`}
              >
                <input {...getInputProps()} />
                <Upload size={32} className="text-slate-300 mx-auto mb-3" />
                <p className="text-sm font-medium text-slate-700">
                  {isDragActive ? 'Drop it here!' : 'Drag & drop invoice image'}
                </p>
                <p className="text-xs text-slate-400 mt-1">JPG, PNG up to 10MB</p>
              </div>

              {file && (
                <div className="flex items-center gap-3 p-3 bg-slate-50 rounded-lg border">
                  <FileText size={18} className="text-primary-600" />
                  <span className="text-sm text-slate-700 flex-1 truncate">{file.name}</span>
                  <button onClick={() => setFile(null)} className="text-slate-400 hover:text-slate-600">
                    <X size={16} />
                  </button>
                </div>
              )}
            </div>
          ) : (
            <textarea
              className="input h-48 resize-none font-mono text-xs"
              placeholder="Paste invoice text here...&#10;&#10;Example:&#10;Vendor: ABC Traders&#10;GSTIN: 27AAPFU0939F1ZV&#10;Date: 15/04/2026&#10;Item: Office Supplies x10 @ ₹500 = ₹5000&#10;GST @18%: ₹900&#10;Total: ₹5900"
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
          )}

          <button
            onClick={handleParse}
            disabled={loading}
            className="btn-primary w-full py-2.5 flex items-center justify-center gap-2"
          >
            {loading ? (
              <><Loader2 size={16} className="animate-spin" /> Extracting with AI...</>
            ) : (
              <><FileText size={16} /> Parse Invoice</>
            )}
          </button>

          {/* Step indicators */}
          {loading && (
            <div className="space-y-2">
              {['Uploading', 'Extracting fields', 'Validating totals', 'Saving'].map((step, i) => (
                <div key={i} className="flex items-center gap-2 text-sm text-slate-500">
                  <div className="w-4 h-4 rounded-full border-2 border-primary-500 border-t-transparent animate-spin" />
                  {step}...
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Results Panel */}
        <div>
          {result ? (
            <div className="card p-5 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <CheckCircle size={18} className="text-green-500" />
                  <span className="font-semibold text-slate-800">Extracted Data</span>
                </div>
                <ConfidenceBadge confidence={result.confidence} />
              </div>

              {result.is_duplicate && (
                <div className="flex items-center gap-2 p-3 bg-amber-50 border border-amber-200 rounded-lg text-sm text-amber-700">
                  <AlertTriangle size={16} />
                  Possible duplicate invoice detected
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">
                <ExtractedField label="Vendor" value={ext.vendor_name} />
                <ExtractedField label="GSTIN" value={ext.vendor_gstin} />
                <ExtractedField label="Invoice No." value={ext.invoice_number} />
                <ExtractedField label="Date" value={ext.invoice_date} />
                <ExtractedField label="Buyer" value={ext.buyer_name} />
                <ExtractedField label="Buyer GSTIN" value={ext.buyer_gstin} />
              </div>

              <div className="border-t pt-3 space-y-1.5">
                <div className="flex justify-between text-sm">
                  <span className="text-slate-500">Subtotal</span>
                  <span className="font-mono">₹{(ext.subtotal || 0).toLocaleString('en-IN')}</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-slate-500">CGST</span>
                  <span className="font-mono text-emerald-600">₹{(ext.cgst || 0).toLocaleString('en-IN')}</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-slate-500">SGST</span>
                  <span className="font-mono text-emerald-600">₹{(ext.sgst || 0).toLocaleString('en-IN')}</span>
                </div>
                {ext.igst > 0 && (
                  <div className="flex justify-between text-sm">
                    <span className="text-slate-500">IGST</span>
                    <span className="font-mono text-emerald-600">₹{(ext.igst || 0).toLocaleString('en-IN')}</span>
                  </div>
                )}
                <div className="flex justify-between font-semibold text-sm border-t pt-1.5">
                  <span>Grand Total</span>
                  <span className="font-mono">₹{(ext.grand_total || 0).toLocaleString('en-IN')}</span>
                </div>
              </div>

              <button
                onClick={handleDownloadPDF}
                className="btn-secondary w-full flex items-center justify-center gap-2 text-sm"
              >
                <Download size={15} /> Download PDF Report
              </button>
            </div>
          ) : (
            <div className="card p-8 h-full flex items-center justify-center text-center">
              <div>
                <FileText size={40} className="text-slate-200 mx-auto mb-3" />
                <p className="text-slate-400 text-sm">Extracted invoice data will appear here</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
