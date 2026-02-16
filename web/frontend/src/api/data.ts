export interface SyncStatusResponse {
  is_syncing: boolean
  message: string
}

export async function fetchSyncStatus(): Promise<SyncStatusResponse> {
  const response = await fetch('/api/data/sync-status')
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`)
  }
  return response.json()
}
