import React from 'react';

interface ErrorBoundaryProps {
  children: React.ReactNode;
  scope?: 'app' | 'page';
  onReset?: () => void;
}

interface ErrorBoundaryState {
  hasError: boolean;
  errorMessage: string;
}

export class ErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, errorMessage: '' };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      errorMessage: error?.message || 'An unexpected display error occurred.',
    };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo): void {
    console.error(`[ErrorBoundary:${this.props.scope || 'app'}]`, error, info.componentStack);
  }

  private handleRecover = () => {
    this.setState({ hasError: false, errorMessage: '' });
    if (this.props.onReset) {
      this.props.onReset();
    }
  };

  render() {
    if (this.state.hasError) {
      const isApp = this.props.scope === 'app';
      return (
        <div
          className={`${
            isApp ? 'min-h-screen' : 'min-h-[360px] rounded-2xl'
          } flex items-center justify-center bg-slate-950/90 text-slate-100 p-6 border border-cyan-500/30`}
        >
          <div className="max-w-md w-full bg-slate-900/95 border border-slate-700 rounded-2xl p-6 shadow-2xl space-y-4">
            <h2 className="text-lg font-bold text-cyan-300">
              {isApp ? 'Application Recovery Mode' : 'This view encountered an unexpected error'}
            </h2>
            <p className="text-sm text-slate-300 leading-relaxed">
              The rest of the SMVITM Smart Inventory System is safe and running. You can recover
              this view without losing your session.
            </p>
            {this.state.errorMessage && (
              <div className="text-xs font-mono bg-slate-950 border border-slate-700 rounded-lg p-3 text-amber-300 break-words">
                {this.state.errorMessage}
              </div>
            )}
            <div className="flex flex-wrap gap-3 pt-1">
              <button
                type="button"
                onClick={this.handleRecover}
                className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-sm font-semibold transition-colors"
              >
                {isApp ? 'Try Again' : 'Return to Dashboard'}
              </button>
              <button
                type="button"
                onClick={() => window.location.reload()}
                className="px-4 py-2 rounded-lg bg-slate-700 hover:bg-slate-600 text-slate-100 text-sm font-semibold transition-colors"
              >
                Reload Page
              </button>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
