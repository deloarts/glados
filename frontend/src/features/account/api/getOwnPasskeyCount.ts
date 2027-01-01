import { webApi } from '@/core/api/webRequest'

/** How many passkeys the signed-in user has registered. */
export async function getOwnPasskeyCount(): Promise<number> {
  return (await webApi.get('/users/me/passkeys/')).length
}
