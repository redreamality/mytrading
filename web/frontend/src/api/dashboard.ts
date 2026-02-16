import type { DashboardOverviewResponse } from '../types/dashboard'

export async function fetchDashboardOverview(): Promise<DashboardOverviewResponse> {
  const response = await fetch('/api/dashboard/overview')
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`)
  }
  return response.json()
}
