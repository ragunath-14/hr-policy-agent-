import { format } from 'date-fns'
import { deleteDocument } from '../lib/api'
import { FileIcon, TrashIcon } from './Icons'

function fileExt(filename) {
  return filename?.split('.').pop()?.toUpperCase() || 'FILE'
}

export default function DocumentList({ documents, adminToken, onDeleted, onToast }) {
  async function handleDelete(doc) {
    if (!window.confirm(`Delete "${doc.filename}"? This will remove it from the knowledge base.`)) return
    try {
      await deleteDocument(doc.id, adminToken)
      onToast(`"${doc.filename}" removed`, 'info')
      onDeleted(doc.id)
    } catch (err) {
      onToast(err.message, 'error')
    }
  }

  if (!documents.length) {
    return (
      <div className="empty-state">
        <div className="empty-icon-wrap">
          <FileIcon size={28} />
        </div>
        <div className="empty-title">No documents indexed</div>
        <div className="empty-sub">Upload your first HR policy document to get started.</div>
      </div>
    )
  }

  return (
    <div className="doc-list">
      {documents.map((doc) => (
        <div key={doc.id} className="doc-item">
          <div className="doc-icon-wrap">
            <FileIcon size={18} />
            <span className="doc-ext">{fileExt(doc.filename)}</span>
          </div>
          <div className="doc-info">
            <div className="doc-name" title={doc.filename} style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <span>{doc.filename}</span>
              {doc.group_name && (
                <span className="role-badge badge-admin" style={{ fontSize: '10px', padding: '2px 6px', background: 'rgba(99, 102, 241, 0.15)', color: '#818cf8', border: '1px solid rgba(99, 102, 241, 0.3)', borderRadius: '4px', textTransform: 'none' }}>
                  👥 Group: {doc.group_name}
                </span>
              )}
            </div>
            <div className="doc-meta">
              <span>{doc.chunks_count} chunks</span>
              <span className="doc-meta-sep">·</span>
              <span>{doc.file_size_kb?.toFixed(1)} KB</span>
              {doc.upload_date && (
                <>
                  <span className="doc-meta-sep">·</span>
                  <span>{format(new Date(doc.upload_date), 'MMM d, yyyy')}</span>
                </>
              )}
            </div>
          </div>
          <button
            type="button"
            className="icon-btn icon-btn-danger"
            onClick={() => handleDelete(doc)}
            title="Delete document"
          >
            <TrashIcon size={16} />
          </button>
        </div>
      ))}
    </div>
  )
}
