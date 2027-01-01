/**
 * Returns a function that copies into `form` only the fields whose source
 * value changed since its last call, and every field on the first one.
 *
 * A settings form is filled from the store, and the store also changes when
 * something beside the form is saved, an uploaded logo for example. Text
 * typed but not saved yet then stays. Values are compared by identity, so
 * the form may hold only strings, numbers, booleans and null.
 */
export function createFormSeed<F extends object>(form: F): (next: F) => void {
  let last: F | null = null
  return (next) => {
    for (const key of Object.keys(next) as (keyof F)[]) {
      if (!last || !Object.is(last[key], next[key])) form[key] = next[key]
    }
    last = { ...next }
  }
}
