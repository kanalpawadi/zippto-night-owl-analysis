import headline from '../headline.json'
import { headlineHtml } from '../headlineHtml'

const HTML = { __html: headlineHtml(headline) }
const mb = (bytes: number) => (bytes / 1e6).toFixed(1)

export function LoadingScreen({ loaded, error }: { loaded: number; error: string | null }) {
  const pct = Math.min(100, Math.floor((100 * loaded) / headline.data_bytes))
  return (
    <div className="app">
      <div dangerouslySetInnerHTML={HTML} />
      {error ? (
        <div className="ls-progress" role="alert">
          <div className="ls-label">Could not load the interactive charts: {error}</div>
          <button className="btn-primary" onClick={() => location.reload()}>Try again</button>
        </div>
      ) : (
        <div className="ls-progress">
          <div className="ls-label">
            <span>{pct < 100 ? 'Loading the interactive charts…' : 'Preparing the charts…'}</span>
            <span>{mb(Math.min(loaded, headline.data_bytes))} of {mb(headline.data_bytes)} MB · {pct}%</span>
          </div>
          <div className="ls-track" role="progressbar" aria-label="Loading order data" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct}>
            <div className="ls-fill" style={{ width: `${pct}%` }} />
          </div>
        </div>
      )}
    </div>
  )
}
