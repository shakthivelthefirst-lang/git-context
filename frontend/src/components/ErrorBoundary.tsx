import React from 'react'
import { ErrorState } from './UIPrimitives'

interface State {
  hasError: boolean
  message: string
}

export class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  State
> {
  constructor(props: { children: React.ReactNode }) {
    super(props)
    this.state = { hasError: false, message: '' }
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message || 'Unexpected rendering error.' }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="p-6">
          <ErrorState message={this.state.message} />
        </div>
      )
    }
    return this.props.children
  }
}
