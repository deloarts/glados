/**
 * OpenVue's InputNumber in the language of the app. Without a `locale`,
 * OpenVue formats and reads numbers in the browser's language and drops the
 * other decimal sign without a word, so "2.5" became 25 for somebody who
 * works in English on a German browser.
 *
 * Every field takes the app's language here. In a field with a fraction the
 * decimal key of the number pad always writes the decimal sign, whatever the
 * keyboard layout sends, the other sign typed on the main keys is refused
 * with a message that names the right one, and a pasted number is read in
 * either language. The component resolver in vite.config.ts hands this
 * component out wherever a template writes `<InputNumber>`.
 */
import { defineComponent, getCurrentInstance, h } from 'vue'
import OpenVueInputNumber from 'openvue/inputnumber'

import { TOAST_LIFE_LONG } from '@/core/composables/useAppToast'
import { i18n } from '@/core/i18n'
import { localeTag } from '@/core/utils/dates'
import { decimalSign, readPastedNumber } from '@/core/utils/numberEntry'

/** Whether the field with these attributes takes a fraction. */
function takesFraction(attrs: Record<string, unknown>): boolean {
  const digits = [
    attrs.maxFractionDigits ?? attrs['max-fraction-digits'],
    attrs.minFractionDigits ?? attrs['min-fraction-digits'],
  ]
  const known = digits.find((d) => d !== undefined)
  return known === undefined ? attrs.mode === 'currency' : digits.some((d) => Number(d) > 0)
}

const GladosInputNumber = defineComponent({
  name: 'GladosInputNumber',
  inheritAttrs: false,
  setup(_, { attrs, slots }) {
    const toast = getCurrentInstance()?.appContext.config.globalProperties.$toast

    function fieldSign(): ',' | '.' {
      return decimalSign((attrs.locale as string | undefined) ?? localeTag())
    }

    function refuse(event: Event): void {
      event.preventDefault()
      event.stopPropagation()
      const { t } = i18n.global
      toast?.add({
        severity: 'warn',
        summary: t('common.numberEntry.wrongSign'),
        detail: t(
          fieldSign() === ',' ? 'common.numberEntry.useComma' : 'common.numberEntry.usePoint',
        ),
        life: TOAST_LIFE_LONG,
      })
    }

    function onKeypress(event: KeyboardEvent): void {
      if (event.key !== ',' && event.key !== '.') return
      const sign = fieldSign()
      if (event.key === sign || !takesFraction(attrs)) return
      if (event.code !== 'NumpadDecimal') {
        refuse(event)
        return
      }
      event.preventDefault()
      event.stopPropagation()
      event.target?.dispatchEvent(
        new KeyboardEvent('keypress', {
          key: sign,
          code: event.code,
          bubbles: true,
          cancelable: true,
        }),
      )
    }

    function onPaste(event: ClipboardEvent): void {
      const text = event.clipboardData?.getData('Text')
      if (!text || !takesFraction(attrs)) return
      const read = readPastedNumber(text, fieldSign())
      if (read === text) return
      if (read === null) {
        refuse(event)
        return
      }
      event.preventDefault()
      event.stopPropagation()
      const again = new Event('paste', { bubbles: true, cancelable: true })
      Object.defineProperty(again, 'clipboardData', { value: { getData: () => read } })
      event.target?.dispatchEvent(again)
    }

    return () =>
      h(
        OpenVueInputNumber,
        {
          locale: localeTag(),
          ...attrs,
          onKeypressCapture: onKeypress,
          onPasteCapture: onPaste,
        },
        slots,
      )
  },
})

// Typed as OpenVue's InputNumber so templates keep its full prop checking;
// the wrapper passes every prop and listener through unchanged.
export default GladosInputNumber as unknown as typeof OpenVueInputNumber
