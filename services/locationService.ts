import { Locations } from '@/types/index';
import { apiJson } from '@/lib/api';

// ─── Save the logged-in user's full locations list ───────────────────────────
// Sends the entire array; backend replaces the stored list.

export async function saveMyLocations(locations: Locations[]): Promise<void> {
	await apiJson('/dev/locations', { method: 'PUT', body: { locations } });
}
