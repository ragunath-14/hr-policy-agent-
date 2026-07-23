import { useCallback, useState, useEffect } from 'react'
import { useDropzone } from 'react-dropzone'
import { uploadDocument, getUploadStatus } from '../lib/api'
import { UploadIcon } from './Icons'

// ── Duplicate File Modal ─────────────────────────────────────────
function DuplicateFileModal({ filename, onClose }) {
  return (
    <div className="dup-modal-overlay" onClick={onClose}>
      <div className="dup-modal" onClick={(e) => e.stopPropagation()}>
        <div className="dup-modal-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
            <polyline points="14 2 14 8 20 8"/>
            <line x1="12" y1="11" x2="12" y2="17"/>
            <line x1="9" y1="14" x2="15" y2="14"/>
          </svg>
        </div>
        <div className="dup-modal-badge">Duplicate Detected</div>
        <h2 className="dup-modal-title">PDF Already Found</h2>
        <p className="dup-modal-desc">
          A document named <span className="dup-modal-filename">"{filename}"</span> already
          exists in the knowledge base. Uploading the same file twice is not allowed to
          prevent duplicate entries.
        </p>
        <div className="dup-modal-hint">
          💡 If you want to update this document, please delete the existing one first,
          then re-upload the new version.
        </div>
        <button className="dup-modal-btn" onClick={onClose}>
          Got it, Dismiss
        </button>
      </div>
    </div>
  )
}

// ── Category options ─────────────────────────────────────────────
const CATEGORIES = [
  { value: 'Leave',      label: '🏖️  Leave',       desc: 'Annual leave, sick leave, maternity/paternity policies' },
  { value: 'Payroll',    label: '💰  Payroll',      desc: 'Salary, bonuses, deductions, payslip policies' },
  { value: 'IT',         label: '💻  IT',            desc: 'Device usage, software, cybersecurity, VPN policies' },
  { value: 'Onboarding', label: '🚀  Onboarding',   desc: 'New hire orientation, training, probation policies' },
  { value: 'General',    label: '📋  General',      desc: 'Code of conduct, company-wide or miscellaneous policies' },
]

const DEPARTMENTS = ['All', 'Engineering', 'Sales', 'HR', 'Finance', 'Operations', 'Marketing']

export default function PolicyUpload({ adminToken, onUploadSuccess, onToast, groupId = null }) {
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [statusMessage, setStatusMessage] = useState('')
  const [category, setCategory] = useState('')
  const [department, setDepartment] = useState('All')
  const [description, setDescription] = useState('')
  const [docTitle, setDocTitle] = useState('')
  const [duplicateFile, setDuplicateFile] = useState(null)

  // Validation: category is required before allowing drop/upload
  const isReady = category.trim() !== ''

  const onDrop = useCallback(async (acceptedFiles) => {
    if (!acceptedFiles.length) return
    if (!isReady) {
      onToast('Please enter a category before uploading.', 'error')
      return
    }
    const file = acceptedFiles[0]
    setUploading(true)
    setProgress(10)
    setStatusMessage('Uploading document...')

    try {
      // Pass description with title prepended for better context
      const fullDescription = docTitle.trim()
        ? `Title: ${docTitle.trim()}. ${description.trim()}`
        : description.trim()

      const result = await uploadDocument(file, adminToken, category, department, fullDescription, groupId)
      const taskId = result.message

      let isDone = false
      while (!isDone) {
        await new Promise(r => setTimeout(r, 2000))
        const statusData = await getUploadStatus(taskId, adminToken)

        setProgress(statusData.progress_pct)
        setStatusMessage(statusData.message)

        if (statusData.status === 'done') {
          isDone = true
          onToast(`Indexed — ${statusData.chunks_count} chunks`, 'success')
          onUploadSuccess()
        } else if (statusData.status === 'error') {
          isDone = true
          throw new Error(statusData.error || 'Ingestion failed')
        }
      }
    } catch (err) {
      if (err.message.includes('already exists')) {
        setDuplicateFile(file.name)
      } else {
        onToast(err.message, 'error')
      }
    } finally {
      setTimeout(() => {
        setUploading(false)
        setProgress(0)
        setStatusMessage('')
      }, 1500)
    }
  }, [adminToken, category, department, description, docTitle, isReady, onUploadSuccess, onToast, groupId])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
      'application/msword': ['.doc'],
      'text/plain': ['.txt'],
    },
    multiple: false,
    disabled: uploading || !isReady,
  })

  return (
    <>
      {duplicateFile && (
        <DuplicateFileModal
          filename={duplicateFile}
          onClose={() => setDuplicateFile(null)}
        />
      )}

      {/* Step indicator */}
      <div className="upload-steps">
        <div className={`upload-step ${isReady ? 'done' : 'active'}`}>
          <div className="upload-step-num">1</div>
          <div className="upload-step-label">Fill in document details</div>
        </div>
        <div className="upload-step-line" />
        <div className={`upload-step ${isReady ? 'active' : ''}`}>
          <div className="upload-step-num">2</div>
          <div className="upload-step-label">Upload the file</div>
        </div>
      </div>

      {/* ── Document Title ── */}
      <div className="form-group" style={{ marginTop: 16 }}>
        <label className="form-label" htmlFor="upload-title">
          Document Title <span className="form-hint">(optional)</span>
        </label>
        <input
          id="upload-title"
          className="form-input"
          placeholder="e.g. Annual Leave Policy 2024"
          value={docTitle}
          onChange={(e) => setDocTitle(e.target.value)}
          disabled={uploading}
        />
      </div>

      {/* ── Category Input — REQUIRED ── */}
      <div className="form-group">
        <label className="form-label" htmlFor="upload-category">
          Category <span className="form-required">*</span>
          <span className="form-hint"> — type the category of this document (e.g. Leave, Payroll, IT, Project)</span>
        </label>
        <input
          id="upload-category"
          className="form-input"
          placeholder="e.g. Leave, Payroll, IT, Project Doc"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          disabled={uploading}
          required
        />
        {!category.trim() && (
          <div className="form-validation-hint">⬆ Type a category to enable file upload</div>
        )}
      </div>

      {/* ── Department ── */}
      <div className="form-group">
        <label className="form-label" htmlFor="upload-department">
          Applicable Department
        </label>
        <select
          id="upload-department"
          className="form-input"
          value={department}
          onChange={(e) => setDepartment(e.target.value)}
          disabled={uploading}
        >
          {DEPARTMENTS.map(d => (
            <option key={d} value={d}>{d === 'All' ? 'All Departments' : d}</option>
          ))}
        </select>
      </div>

      {/* ── Description ── */}
      <div className="form-group">
        <label className="form-label" htmlFor="upload-description">
          Description <span className="form-hint">(optional — helps the AI answer questions better)</span>
        </label>
        <textarea
          id="upload-description"
          className="form-input"
          rows={3}
          placeholder="e.g. This document outlines the annual leave entitlement and application process for all full-time employees."
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          disabled={uploading}
          style={{ resize: 'vertical', minHeight: '72px' }}
        />
      </div>

      {/* ── Drop zone ── */}
      <div
        {...getRootProps()}
        className={`dropzone ${isDragActive ? 'active' : ''} ${uploading ? 'uploading' : ''} ${!isReady ? 'disabled' : ''}`}
      >
        <input {...getInputProps()} />
        <div className="dropzone-icon">
          <UploadIcon size={28} />
        </div>
        <div className="dropzone-title">
          {uploading
            ? 'Processing document'
            : !isReady
            ? 'Select a category above first'
            : isDragActive
            ? 'Drop file to upload'
            : 'Upload policy document'}
        </div>
        <div className="dropzone-sub">
          {uploading
            ? 'Chunking and embedding your document…'
            : !isReady
            ? 'Complete step 1 before uploading'
            : 'Drag and drop or click to browse'}
        </div>
        <div className="dropzone-types">PDF · DOCX · DOC · TXT</div>
      </div>

      {uploading && (
        <div className="upload-progress-wrap">
          <div className="upload-progress">
            <div className="upload-progress-bar" style={{ width: `${progress}%` }} />
          </div>
          <p className="upload-status">{statusMessage}</p>
        </div>
      )}
    </>
  )
}
