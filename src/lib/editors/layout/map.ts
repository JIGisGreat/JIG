/* A Map's place as OpenStreetMap's embedded map (./MediaWidget.svelte), kept without runes or the
   page, so it's tested beside it (map.test.ts). */

export const MAP_HOST = 'https://www.openstreetmap.org';

const clamp = (n: number, least: number, most: number) => Math.max(least, Math.min(most, n));

/** OpenStreetMap's embedded map of a place at a zoom (1, the world, to 19, a street): the box
    around it about two and a half tiles wide, with a pin at the place when `marker`. */
export function mapEmbed(latitude: number, longitude: number, zoom: number, marker: boolean): string {
	const lat = clamp(Number.isFinite(latitude) ? latitude : 0, -85, 85);
	const lon = ((((Number.isFinite(longitude) ? longitude : 0) + 180) % 360) + 360) % 360 - 180;
	const tile = 360 / 2 ** clamp(Math.round(zoom) || 1, 1, 19);
	const across = 1.25 * tile;
	const down = 0.7 * tile * Math.cos((lat * Math.PI) / 180);
	const f = (n: number) => String(Number(n.toFixed(5)));
	const bbox = [f(lon - across), f(clamp(lat - down, -85, 85)), f(lon + across), f(clamp(lat + down, -85, 85))].join(',');
	const q = new URLSearchParams({ bbox, layer: 'mapnik' });
	if (marker) q.set('marker', `${f(lat)},${f(lon)}`);
	return `${MAP_HOST}/export/embed.html?${q}`;
}
