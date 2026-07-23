import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { format } from 'date-fns'
import { UserIcon, CopyIcon, CheckIcon } from './Icons'

function CopyButton({ text }) {
  const [copied, setCopied] = useState(false)

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch { /* fallback */ }
  }

  return (
    <button
      type="button"
      className="copy-btn"
      onClick={handleCopy}
      title="Copy to clipboard"
    >
      {copied ? <CheckIcon size={13} /> : <CopyIcon size={13} />}
      <span>{copied ? 'Copied' : 'Copy'}</span>
    </button>
  )
}

export default function MessageBubble({ message }) {
  const isBot = message.role === 'assistant'
  const isHRReply = isBot && message.content?.startsWith('**HR has answered your ticket')

  return (
    <div className={`message-row ${isBot ? 'bot' : 'user'}`}>
      <div className={`avatar ${isBot ? 'avatar-bot' : 'avatar-user'}`}>
        {isBot ? 'HR' : <UserIcon size={15} />}
      </div>

      <div className="bubble-wrap">
        {isHRReply ? (
          <div className="hr-reply-card">
            <div className="hr-reply-label">HR Response</div>
            <div className="bubble bubble-bot">
              <ReactMarkdown>{message.content}</ReactMarkdown>
            </div>
          </div>
        ) : (
          <div className={`bubble ${isBot ? 'bubble-bot' : 'bubble-user'}`}>
            {isBot ? (
              <ReactMarkdown>{message.content}</ReactMarkdown>
            ) : (
              message.content
            )}
          </div>
        )}

        <div className="meta-row">
          {message.timestamp && (
            <span>{format(new Date(message.timestamp), 'h:mm a')}</span>
          )}
          {isBot && <CopyButton text={message.content} />}
          {isBot && message.model && message.model !== 'system' && (
            <span className="meta-model">{message.model}</span>
          )}
          {isBot && message.fallback && (
            <span className="meta-fallback">Cloud fallback</span>
          )}
        </div>
      </div>
    </div>
  )
}
