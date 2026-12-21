import { ref, watch, type Ref } from 'vue'

/**
 * Follows `source`, except while `held` is set, when it keeps the value it
 * had. The login card keeps the step a sign-in was sent from on screen until
 * the next page has opened, but the auth store resets that step's state, such
 * as the enrolment secret, as soon as the request succeeds; the step shows the
 * held value instead, so nothing on it changes while it waits.
 */
export function useHeldWhile<T>(source: () => T, held: () => boolean): Ref<T> {
  const value = ref(source()) as Ref<T>
  watch(
    [source, held],
    ([next, isHeld]) => {
      if (!isHeld) value.value = next
    },
    { flush: 'sync' },
  )
  return value
}
