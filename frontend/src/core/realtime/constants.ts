const API_ROOT = import.meta.env.VITE_API_URL ?? ''

export const LIVE_STREAM_URL = `${API_ROOT}/api/v1/web/live/`

// Coalescing window for row-patch signals: several "updated" signals for
// the same table within this window collapse into one ids-refetch.
export const LIVE_COALESCE_MS = 250

// How long a view waits for its own live refetch before it starts the next.
export const LIVE_REFETCH_LIMIT_MS = 30_000

// Reconnect backoff ladder, seconds -> ms. After a deploy every client of
// every gunicorn worker reconnects at once, so this also gets +-20% jitter
// (see liveStore.ts) to avoid a synchronized retry storm.
export const LIVE_RECONNECT_DELAYS_MS = [1000, 2000, 4000, 8000, 16000, 30000]
export const LIVE_RECONNECT_JITTER_RATIO = 0.2

// How long a stream has to stay open before the backoff starts over. The
// server closes the oldest stream of a user with too many of them, and pages
// that reconnected after a second each time would push each other out forever.
export const LIVE_STABLE_AFTER_MS = 30_000
