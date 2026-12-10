// The most ids the list and bulk endpoints accept in one request.
export const MAX_IDS_PER_REQUEST = 200

/**
 * Splits ids into chunks the endpoints accept, dropping repeats, so a bulk
 * read of any size never earns a 422 for too many ids.
 */
export function chunkIds(ids: Iterable<number>, size: number = MAX_IDS_PER_REQUEST): number[][] {
  const unique = [...new Set(ids)]
  const chunks: number[][] = []
  for (let i = 0; i < unique.length; i += size) {
    chunks.push(unique.slice(i, i + size))
  }
  return chunks
}
