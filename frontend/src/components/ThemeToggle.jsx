import { useTheme } from '../context/ThemeContext'
import { SunIcon, MoonIcon } from './Icons'

export default function ThemeToggle({ compact = false }) {
  const { theme, setTheme } = useTheme()

  return (
    <div className={`theme-toggle ${compact ? 'compact' : ''}`} role="group" aria-label="Color theme">
      <button
        type="button"
        className={`theme-toggle-btn ${theme === 'light' ? 'active' : ''}`}
        onClick={() => setTheme('light')}
        aria-pressed={theme === 'light'}
        title="Light mode"
      >
        <SunIcon size={15} />
        {!compact && <span>Light</span>}
      </button>
      <button
        type="button"
        className={`theme-toggle-btn ${theme === 'dark' ? 'active' : ''}`}
        onClick={() => setTheme('dark')}
        aria-pressed={theme === 'dark'}
        title="Dark mode"
      >
        <MoonIcon size={15} />
        {!compact && <span>Dark</span>}
      </button>
    </div>
  )
}
