export default function TypingIndicator() {
  return (
    <div className="typing-row">
      <div className="avatar avatar-bot">HR</div>
      <div className="typing-bubble">
        <span className="typing-label">Composing response</span>
        <div className="typing-dots">
          <div className="dot" />
          <div className="dot" />
          <div className="dot" />
        </div>
      </div>
    </div>
  )
}
