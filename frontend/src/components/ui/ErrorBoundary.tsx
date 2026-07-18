import { Component, ReactNode } from 'react';

interface Props {
  children: ReactNode;
}

interface State {
  error: Error | null;
}

/**
 * Top-level error boundary. Without this, an uncaught render error in ANY
 * child component (e.g. a chart indexing into empty data) unmounts the
 * entire React tree, leaving a blank screen with no indication of what
 * happened. This catches that, shows a recoverable message instead, and
 * logs the real error to the console for debugging.
 */
export default class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: { componentStack: string }) {
    // eslint-disable-next-line no-console
    console.error('Unhandled error caught by ErrorBoundary:', error, info.componentStack);
  }

  render() {
    if (this.state.error) {
      return (
        <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-void p-6 text-center">
          <p className="font-display text-lg font-semibold text-ink-primary">Something went wrong</p>
          <p className="max-w-md text-sm text-ink-muted">
            {this.state.error.message || 'An unexpected error occurred while rendering this page.'}
          </p>
          <button
            onClick={() => this.setState({ error: null })}
            className="rounded-lg border border-glass-border px-4 py-2 text-sm text-ink-primary hover:bg-white/5"
          >
            Try again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
