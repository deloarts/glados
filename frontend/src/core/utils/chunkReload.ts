const STORAGE_KEY = 'glados.chunkReload'
const RELOAD_GUARD_MS = 60 * 1000

// What Chrome, Firefox and Safari say when an imported file is gone, and what
// Vite says about a stylesheet.
const CHUNK_ERROR =
  /dynamically imported module|Importing a module script failed|Unable to preload CSS/i

/**
 * Whether a page or tab could not be loaded because its file is missing. The
 * names of the built files change with every update, so a browser tab opened
 * before the update asks for files the server no longer has.
 */
export function isChunkLoadError(error: unknown): boolean {
  return error instanceof Error && CHUNK_ERROR.test(error.message)
}

/** Whether the server answers. Without a network a missing file looks the same as after an update. */
async function serverAnswers(): Promise<boolean> {
  try {
    return (await fetch('/', { method: 'HEAD', cache: 'no-store' })).ok
  } catch {
    return false
  }
}

/**
 * Loads the app again at `path` to get the current build, and says whether it
 * does. It reloads only when the server answers, since the browser would
 * otherwise replace the app by its own error page. It reloads at most once a
 * minute, and never when the browser blocks the storage that remembers the
 * last time, so a file that is really missing cannot start a loop. The guard
 * belongs to the browser tab, hence sessionStorage.
 */
export async function reloadOnceFor(path: string): Promise<boolean> {
  if (!(await serverAnswers())) return false
  try {
    const last = Number(window.sessionStorage.getItem(STORAGE_KEY) ?? 0)
    if (Date.now() - last < RELOAD_GUARD_MS) return false
    window.sessionStorage.setItem(STORAGE_KEY, String(Date.now()))
  } catch {
    return false
  }
  // Assigning the address of the open page only scrolls when it has a fragment.
  const target = new URL(path, window.location.href)
  const { pathname, search } = window.location
  if (target.pathname === pathname && target.search === search) window.location.reload()
  else window.location.assign(path)
  return true
}
