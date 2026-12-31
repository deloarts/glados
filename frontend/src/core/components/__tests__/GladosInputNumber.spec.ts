import { afterEach, describe, expect, it } from 'vitest'
import { defineComponent, nextTick, ref } from 'vue'

import { i18n } from '@/core/i18n'
import { mountWithApp } from '@/test-utils/mountWithApp'
import type { AppLocale } from '@/core/i18n'

import GladosInputNumber from '../GladosInputNumber'

const before = i18n.global.locale.value

afterEach(() => {
  i18n.global.locale.value = before
  document.body.innerHTML = ''
})

function mountField(locale: AppLocale, attributes = ':max-fraction-digits="3"') {
  i18n.global.locale.value = locale
  const value = ref<number | null>(null)
  const messages: string[] = []
  const Host = defineComponent({
    components: { GladosInputNumber },
    setup: () => ({ value }),
    template: `<GladosInputNumber v-model="value" ${attributes} />`,
  })
  const wrapper = mountWithApp(Host, { attachTo: document.body })
  wrapper.vm.$.appContext.config.globalProperties.$toast.add = (m) =>
    messages.push(`${m.summary} ${m.detail}`)
  const input = wrapper.find('input').element

  function type(keys: string, code = '') {
    for (const key of keys) {
      input.dispatchEvent(
        new KeyboardEvent('keypress', {
          key,
          code: /[.,]/.test(key) ? code : '',
          bubbles: true,
          cancelable: true,
        }),
      )
    }
  }
  function paste(text: string) {
    const event = new Event('paste', { bubbles: true, cancelable: true })
    Object.defineProperty(event, 'clipboardData', { value: { getData: () => text } })
    input.dispatchEvent(event)
  }
  async function leave() {
    input.dispatchEvent(new FocusEvent('blur'))
    await nextTick()
    return value.value
  }
  return { wrapper, input, value, messages, type, paste, leave }
}

describe('GladosInputNumber', () => {
  it.each([
    ['enGB', '2.5'],
    ['deAT', '2,5'],
  ] as const)('reads the decimal sign of the app language %s', async (locale, typed) => {
    const field = mountField(locale)
    field.type(typed)
    expect(await field.leave()).toBe(2.5)
    expect(field.input.value).toBe(typed)
    expect(field.messages).toEqual([])
  })

  it.each([
    ['enGB', ','],
    ['deAT', '.'],
  ] as const)('takes the number pad key for the decimal sign in %s', async (locale, sent) => {
    const field = mountField(locale)
    field.type(`2${sent}5`, 'NumpadDecimal')
    expect(await field.leave()).toBe(2.5)
    expect(field.messages).toEqual([])
  })

  it('names the right sign instead of dropping the wrong one silently', () => {
    const english = mountField('enGB')
    english.type('2,')
    expect(english.messages).toEqual([
      'Decimal sign not taken over Use a point here, such as 2.5.',
    ])
    const german = mountField('deAT', 'mode="currency" currency="EUR"')
    german.type('2.')
    expect(german.messages).toEqual([
      'Dezimalzeichen nicht übernommen Verwende hier ein Komma, zum Beispiel 2,5.',
    ])
  })

  it('reads a pasted number of either language and refuses one it cannot read', async () => {
    const field = mountField('enGB')
    field.paste('2,5')
    expect(await field.leave()).toBe(2.5)
    const unclear = mountField('enGB')
    unclear.paste('1.234,5')
    expect(await unclear.leave()).toBeNull()
    expect(unclear.messages).toHaveLength(1)
  })

  it('leaves a field for whole numbers alone and keeps a locale of its own', async () => {
    const whole = mountField('enGB', '')
    whole.type('2,')
    expect(whole.messages).toEqual([])
    const own = mountField('enGB', 'locale="de-AT" :max-fraction-digits="2"')
    own.type('2,5')
    expect(await own.leave()).toBe(2.5)
  })
})
