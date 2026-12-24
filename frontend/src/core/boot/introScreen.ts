import { reactive, readonly } from 'vue'

/**
 * Ends the intro screen index.html paints before any script has loaded: the
 * Glados wordmark drawing itself over a loading bar.
 *
 * On every page but the sign-in page the app fades it out as soon as its first
 * screen is mounted (`dismissIntro`). On the sign-in page the login card takes
 * the wordmark over instead (`takeIntroWordmark`): the card appears around the
 * wordmark and grows to its full size while the wordmark rides up with it,
 * and the sign-in backdrop comes in last.
 *
 * The intro picks its look before the first paint from what this module
 * remembers about the last visit (`rememberIntroLook`), so a sign-in page
 * opens on the dark sign-in look and the app opens in the user's theme.
 */

const INTRO_ID = 'glados-intro'
const LOOK_KEY = 'glados.intro.look'

/** How long the intro takes to fade out, as its CSS transition says. */
const FADE_MS = 200
/** The longest the hand-over waits for the letters to finish drawing. */
const DRAW_TIMEOUT_MS = 1500

export type IntroLook = 'login' | 'light' | 'dark'

function introElement(): HTMLElement | null {
  return document.getElementById(INTRO_ID)
}

function introVisible(el: HTMLElement | null): el is HTMLElement {
  return el !== null && document.documentElement.dataset.intro !== 'off'
}

const backdrop = reactive({ ready: false, shown: !introVisible(introElement()) })

/**
 * The sign-in backdrop (the video, or the waves without one). `ready` says
 * the video has downloaded in full, or failed and the waves stand in for it;
 * the sign-in layout sets it. `shown` says it may show: on a fresh page load
 * it waits until the login card has built itself, otherwise it shows as soon
 * as it is ready.
 */
export const loginBackdrop = readonly(backdrop)

/** Called by the sign-in layout as the video starts and ends downloading. */
export function setLoginBackdropReady(ready: boolean): void {
  backdrop.ready = ready
}

/** Lets the sign-in backdrop show, once the login card has built itself. */
export function showLoginBackdrop(): void {
  backdrop.shown = true
}

/** Whether the intro is on screen, waiting for the app to take over. */
export function introShowing(): boolean {
  return introVisible(introElement())
}

/**
 * Remembers which look the next page load should open the intro in. Without
 * an argument it is the theme the app is showing now.
 */
export function rememberIntroLook(look?: IntroLook): void {
  const value =
    look ?? (document.documentElement.classList.contains('p-dark') ? 'dark' : 'light')
  try {
    localStorage.setItem(LOOK_KEY, value)
  } catch {
    // A browser without storage opens the next intro in the system theme.
  }
}

/** Takes the intro off the page at once. */
export function removeIntro(): void {
  introElement()?.remove()
}

/** Fades the intro out, for every first screen but the sign-in page. */
export function dismissIntro(): void {
  backdrop.shown = true
  const el = introElement()
  if (!el) return
  rememberIntroLook()
  el.classList.add('gi-leaving')
  window.setTimeout(() => el.remove(), FADE_MS + 50)
}

/** Resolves once every letter has been drawn and filled. */
async function lettersDrawn(el: HTMLElement): Promise<void> {
  const word = el.querySelector<SVGElement>('.gi-word')
  if (!word || typeof word.getAnimations !== 'function') return
  const drawing = word
    .getAnimations({ subtree: true })
    .map((animation) => animation.finished.then(() => undefined, () => undefined))
  const timeout = new Promise<void>((resolve) => window.setTimeout(resolve, DRAW_TIMEOUT_MS))
  await Promise.race([Promise.all(drawing).then(() => undefined), timeout])
}

export interface IntroWordmark {
  /** Where the intro's wordmark sits on screen, without any transform. */
  rect: DOMRect
  /**
   * Clears the intro's backdrop to the sign-in backdrop underneath, which has
   * the same colour, turns the letters to the sign-in colours if they were not
   * already, and fades the loading bar out.
   */
  clear(): void
  /** Moves the wordmark by `dx` and `dy` pixels and scales it by `scale`. */
  place(dx: number, dy: number, scale: number): void
}

/**
 * Waits until the intro's letters have finished drawing and hands its
 * wordmark to the login card, which moves it into place and then calls
 * `removeIntro()`. Resolves `null` when there is no intro to hand over, as on
 * a bounce to the sign-in page during a visit; the sign-in backdrop then shows
 * as soon as it is ready.
 */
export async function takeIntroWordmark(): Promise<IntroWordmark | null> {
  rememberIntroLook('login')
  const el = introElement()
  const word = el?.querySelector<SVGElement>('.gi-word')
  const bar = el?.querySelector<HTMLElement>('.gi-bar')
  if (!introVisible(el) || !word || !bar) {
    backdrop.shown = true
    return null
  }

  await lettersDrawn(el)

  return {
    rect: word.getBoundingClientRect(),
    clear() {
      el.classList.add('gi-to-login', 'gi-handoff')
      const opacity = getComputedStyle(bar).opacity
      bar.getAnimations?.().forEach((animation) => animation.cancel())
      bar.style.opacity = '0'
      bar.animate?.([{ opacity }, { opacity: 0 }], { duration: 200, easing: 'ease-out' })
    },
    place(dx, dy, scale) {
      word.style.transform = `translate(${dx}px, ${dy}px) scale(${scale})`
    },
  }
}

/** Whether the user asked for less motion, which skips the moves. */
export function prefersReducedMotion(): boolean {
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
}
