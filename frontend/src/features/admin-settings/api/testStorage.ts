import { webApi } from '@/core/api/webRequest'

// Tests the active provider through the connection in the server environment.
export async function testStorage(): Promise<void> {
  await webApi.post('/admin/settings/storage/test')
}
