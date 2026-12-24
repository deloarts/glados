import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  dismissIntro,
  introShowing,
  loginBackdrop,
  rememberIntroLook,
  showLoginBackdrop,
  takeIntroWordmark,
} from '../introScreen'

// The intro as index.html paints it, reduced to what the module touches.
function paintIntro(look = 'login') {
  document.documentElement.dataset.intro = look
  document.body.insertAdjacentHTML(
    'afterbegin',
    '<div id="glados-intro"><div class="gi-stack"><svg class="gi-word"></svg><div class="gi-bar"></div></div></div>',
  )
}

describe('introScreen', () => {
  beforeEach(() => {
    localStorage.clear()
    document.documentElement.classList.remove('p-dark')
  })

  afterEach(() => {
    document.getElementById('glados-intro')?.remove()
    delete document.documentElement.dataset.intro
    showLoginBackdrop()
    vi.useRealTimers()
  })

  it('fades the intro out and remembers the theme for the next page load', () => {
    vi.useFakeTimers()
    paintIntro('light')
    document.documentElement.classList.add('p-dark')

    dismissIntro()

    expect(document.getElementById('glados-intro')?.classList.contains('gi-leaving')).toBe(true)
    expect(localStorage.getItem('glados.intro.look')).toBe('dark')
    vi.runAllTimers()
    expect(introShowing()).toBe(false)
  })

  it('counts an intro a wall display switched off as not showing', () => {
    paintIntro('off')

    expect(introShowing()).toBe(false)
  })

  it('has nothing to hand over during a visit, but remembers the sign-in look', async () => {
    const intro = await takeIntroWordmark()

    expect(intro).toBeNull()
    expect(loginBackdrop.shown).toBe(true)
    expect(localStorage.getItem('glados.intro.look')).toBe('login')
  })

  it('hands its wordmark over', async () => {
    paintIntro('light')

    const intro = await takeIntroWordmark()

    expect(intro).not.toBeNull()
    intro!.clear()
    intro!.place(4, -120, 1)
    const el = document.getElementById('glados-intro')
    expect(el?.classList.contains('gi-to-login')).toBe(true)
    expect(el?.classList.contains('gi-handoff')).toBe(true)
    expect(el?.querySelector<SVGElement>('.gi-word')?.style.transform).toBe(
      'translate(4px, -120px) scale(1)',
    )
  })

  it('remembers the look it is given', () => {
    rememberIntroLook('login')

    expect(localStorage.getItem('glados.intro.look')).toBe('login')
  })
})
