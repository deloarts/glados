/**
 * Counts sign-ins and sign-outs of this page. The response interceptor
 * (src/core/api/index.ts) compares the count of a request with the current
 * one, so a late "not signed in" to a request sent before the sign-in, or
 * under the user before, does not end the session that has begun since.
 */
let current = 0

export function currentSignIn(): number {
  return current
}

/** Called when a user signs in and when a session ends. */
export function markSignInChange(): void {
  current++
}
