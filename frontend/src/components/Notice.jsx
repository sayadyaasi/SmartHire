import { CheckCircle2, CircleAlert, X } from 'lucide-react'

export default function Notice({ notice, onClose }) {
  if (!notice) return null
  const Icon = notice.type === 'success' ? CheckCircle2 : CircleAlert
  return (
    <div className={`notice ${notice.type || 'error'}`} role="status">
      <Icon size={18} /><span>{notice.message}</span>
      {onClose && <button aria-label="Dismiss" onClick={onClose}><X size={16} /></button>}
    </div>
  )
}
