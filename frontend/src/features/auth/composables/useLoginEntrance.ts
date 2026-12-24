import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { until } from '@vueuse/core'

import {
  introShowing,
  loginBackdrop,
  prefersReducedMotion,
  removeIntro,
  showLoginBackdrop,
  takeIntroWordmark,
} from '@/core/boot/introScreen'

/**
 * How the login card comes on screen.
 *
 * `appear` is the card's own short entrance, for a visit that is already
 * running. On a fresh page load the card starts as `intro`: laid out at its
 * full size so it can be measured, but nothing of it shows while the intro
 * screen's wordmark draws itself and the sign-in video downloads, with the
 * intro's loading bar running. Once the video is here, `seed` brings the
 * card's surface in as a small card around that wordmark while its loading bar
 * fades out. `grow` grows the surface to the full card while the wordmark
 * rides up with its top edge, and the form is uncovered below the line where
 * the divider will be as that line passes, so the wordmark never crosses
 * anything on show. `landed` swaps the intro's wordmark for the card's own on
 * the same pixels while the form finishes fading in and the divider comes in
 * last, and `done` leaves the card at rest.
 */
export type LoginEntrance = 'appear' | 'intro' | 'seed' | 'grow' | 'landed' | 'done'

/**
 * When the card's frosted surface shows on a fresh page load. With `grow` it
 * comes in as the small card around the wordmark and grows with it. With
 * `last` it stays invisible while it grows, so only the wordmark and the form
 * move, and comes in together with the sign-in backdrop the moment the card
 * has reached its full height. Either way the growing surface is what uncovers the form.
 */
export type SurfaceEntrance = 'grow' | 'last'

const SURFACE_ENTRANCE: SurfaceEntrance = 'last'

/** How long the small card takes to come in around the wordmark. */
const SEED_MS = 260
/** How long the card takes to grow to its full size. */
const GROW_MS = 760
/** How long the form and then the divider keep fading in after the card has
 * reached full size. */
const SETTLE_MS = 900
/** When the sign-in backdrop starts to come in, after the card has landed. With
 * the surface coming in last both come in the moment the card has landed. */
const BACKDROP_AFTER_MS = 120
/** The longest the card waits for the video, which then shows when it is in. */
const BACKDROP_TIMEOUT_MS = 12000

/** How far the edges that uncover the form fade, rather than cut. */
const SOFT_EDGE_PX = 24

export interface LoginEntranceElements {
  /** The wrapper, which carries the surface's insets as custom properties. */
  wrapper: () => HTMLElement | null
  /** The card, whose full-size box the surface grows to. */
  card: () => HTMLElement | null
  /** The card's own wordmark, where the intro's wordmark lands. */
  word: () => Element | null
  /** The card's divider, the line the form is uncovered below. */
  divider: () => Element | null
  /** The card's content below the divider, uncovered as the card grows. */
  body: () => HTMLElement | null
}

// Slow at both ends, so the card starts to grow without a jolt and settles
// without a bump.
function easeInOutCubic(p: number): number {
  return p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2
}

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms))
}

/** Calls `frame` with the eased progress on every animation frame for `ms`. */
function animate(ms: number, frame: (progress: number) => void): Promise<void> {
  return new Promise((resolve) => {
    let start: number | null = null
    function step(now: number) {
      start ??= now
      const linear = ms <= 0 ? 1 : Math.min(1, (now - start) / ms)
      frame(easeInOutCubic(linear))
      if (linear < 1) requestAnimationFrame(step)
      else resolve()
    }
    requestAnimationFrame(step)
  })
}

/** Runs the login card's entrance, see `LoginEntrance`. */
export function useLoginEntrance(elements: LoginEntranceElements) {
  const entrance = ref<LoginEntrance>(introShowing() ? 'intro' : 'appear')
  const timers: number[] = []

  function setInsets(wrapper: HTMLElement, insets: [number, number, number, number]) {
    const [top, right, bottom, left] = insets
    wrapper.style.setProperty('--inset-top', `${top}px`)
    wrapper.style.setProperty('--inset-right', `${right}px`)
    wrapper.style.setProperty('--inset-bottom', `${bottom}px`)
    wrapper.style.setProperty('--inset-left', `${left}px`)
  }

  function clearInsets(wrapper: HTMLElement) {
    for (const side of ['top', 'right', 'bottom', 'left']) {
      wrapper.style.removeProperty(`--inset-${side}`)
    }
  }

  onMounted(async () => {
    const intro = await takeIntroWordmark()
    const wrapper = elements.wrapper()
    const card = elements.card()
    const word = elements.word()
    const divider = elements.divider()
    const body = elements.body()
    if (!intro || !wrapper || !card || !word || !divider || !body) {
      removeIntro()
      showLoginBackdrop()
      if (entrance.value === 'intro') entrance.value = 'appear'
      return
    }
    await until(() => loginBackdrop.ready).toBe(true, { timeout: BACKDROP_TIMEOUT_MS })
    const reduced = prefersReducedMotion()
    const start = intro.rect

    // The small card: as wide as the full card, with the same room above and
    // below the wordmark as in the full card, so the card only ever grows in
    // height. It is fixed on screen, while the full card is measured again on
    // every frame, since it can still change its height, for example when a
    // maintenance notice or the passkey button comes in.
    const firstCard = card.getBoundingClientRect()
    const above = word.getBoundingClientRect().top - firstCard.top
    const seed = {
      top: start.top - above,
      bottom: start.bottom + above,
    }

    // Places the surface between the small card (0) and the full card (1) and
    // the intro's wordmark at the same distance below its top edge as the
    // card's own, and uncovers the content between the line where the divider
    // will be and the surface's bottom edge.
    function place(progress: number) {
      const box = card!.getBoundingClientRect()
      const slot = word!.getBoundingClientRect()
      const line = divider!.getBoundingClientRect()
      const content = body!.getBoundingClientRect()
      const rest = 1 - progress
      const insets: [number, number, number, number] = [
        (seed.top - box.top) * rest,
        0,
        (box.bottom - seed.bottom) * rest,
        0,
      ]
      setInsets(wrapper!, insets)

      const wordTop = box.top + insets[0] + (slot.top - box.top)
      const scale = 1 + (slot.width / start.width - 1) * progress
      intro!.place((slot.left - start.left) * progress, wordTop - start.top, scale)

      const lineTop = wordTop + (line.top - slot.top)

      // A soft edge rather than a cut, so nothing the edge crosses, such as
      // the avatar, shows as a sliced shape. Both edges fade over the space
      // the full card leaves around the content (the gap under the divider
      // and the card's padding), so the content is fully uncovered when the
      // card lands and taking the mask off then changes nothing.
      const top = lineTop + line.height - content.top
      const bottom = box.bottom - insets[2] - content.top
      body!.style.maskImage =
        `linear-gradient(to bottom, transparent ${top - SOFT_EDGE_PX}px, #000 ${top}px, ` +
        `#000 ${bottom - SOFT_EDGE_PX}px, transparent ${bottom}px)`
    }

    place(0)
    intro.clear()
    entrance.value = 'seed'
    await wait(reduced ? 0 : SEED_MS)

    entrance.value = 'grow'
    await animate(reduced ? 0 : GROW_MS, place)

    // The card's wordmark shows in the same frame the intro goes, on the same
    // pixels, so the swap cannot be seen.
    entrance.value = 'landed'
    await nextTick()
    removeIntro()
    clearInsets(wrapper)
    body.style.removeProperty('mask-image')
    timers.push(
      window.setTimeout(showLoginBackdrop, SURFACE_ENTRANCE === 'last' ? 0 : BACKDROP_AFTER_MS),
      window.setTimeout(() => (entrance.value = 'done'), SETTLE_MS),
    )
  })

  onBeforeUnmount(() => {
    timers.forEach((timer) => window.clearTimeout(timer))
    showLoginBackdrop()
  })

  return { entrance, surfaceEntrance: SURFACE_ENTRANCE }
}
