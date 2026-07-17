import { Component } from 'react'
import { AlertTriangle, RotateCcw } from 'lucide-react'

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { error: null }
  }

  static getDerivedStateFromError(error) {
    return { error }
  }

  componentDidCatch(error, info) {
    console.error('UI render error', error, info)
  }

  render() {
    if (!this.state.error) return this.props.children

    return (
      <div className="h-screen flex items-center justify-center p-6" style={{ background: 'var(--color-bg)' }}>
        <div className="card max-w-md w-full p-6 text-center">
          <div className="w-12 h-12 rounded-xl mx-auto mb-4 flex items-center justify-center" style={{ background: 'var(--color-danger-light)', color: 'var(--color-danger)' }}>
            <AlertTriangle size={22} />
          </div>
          <h1 className="text-lg font-bold mb-2" style={{ color: 'var(--color-text-primary)' }}>
            Something went wrong
          </h1>
          <p className="text-sm text-muted mb-4">
            The UI hit a render error. Refreshing usually restores the current session.
          </p>
          <button type="button" className="btn-primary mx-auto" onClick={() => window.location.reload()}>
            <RotateCcw size={14} />
            Refresh
          </button>
        </div>
      </div>
    )
  }
}
