import { Component } from 'react';

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    console.warn(`[StocXView] "${this.props.name ?? 'Page'}" stopped rendering:`, error, info?.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div role="alert" className="rounded-xl border border-dashed border-line bg-paper p-6">
        <p className="text-lg font-semibold">{this.props.name ?? 'This section'} couldn't be shown.</p>
        <p className="mt-1 text-sm text-ink-soft">
          The rest of the page still works. Try drawing this part again. If that doesn't help, reload the page.
        </p>
        <button
          type="button"
          onClick={() => this.setState({ error: null })}
          className="mt-4 rounded-lg bg-ink px-4 py-2 text-sm font-medium text-chalk hover:bg-ink/85"
        >
          Try again
        </button>
      </div>
    );
  }
}
