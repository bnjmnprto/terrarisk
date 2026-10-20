/* Pure presentation helpers are also tested with Node; no analysis is performed here. */
export const caseStart = Date.UTC(2020, 7, 1);
export const dayMs = 86400000;
export function dateAt(index) { return new Date(caseStart + Number(index) * dayMs).toISOString().slice(0, 10); }
export function dayIndex(date) { return Math.round((Date.parse(`${date}T00:00:00Z`) - caseStart) / dayMs); }
export function money(value) {
  if (!Number.isFinite(value)) return 'Unavailable';
  if (Math.abs(value) >= 1e9) return `$${(value / 1e9).toFixed(2)}B`;
  if (Math.abs(value) >= 1e6) return `$${(value / 1e6).toFixed(1)}M`;
  if (Math.abs(value) >= 1e3) return `$${(value / 1e3).toFixed(0)}K`;
  return `$${value.toFixed(0)}`;
}
export function overlapColor(fraction) {
  const p = Math.sqrt(Math.max(0, Math.min(1, fraction)));
  const low = [235, 242, 231], high = [25, 100, 112];
  return `rgb(${low.map((x, i) => Math.round(x + (high[i] - x) * p)).join(',')})`;
}
export function escapeText(value) {
  return String(value).replace(/[&<>"']/g, character => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[character]));
}
export function queryFor(date, days, radius, mode = 'reconstructed') {
  return new URLSearchParams({cutoff: `${date}T23:59:59Z`, lookback_days: days, buffer_m: radius, mode});
}
export function createProjection(features) {
  const coordinates = features.flatMap(f => f.geometry.type === 'Polygon' ? f.geometry.coordinates.flat() : f.geometry.coordinates.flat(2));
  const cosine = Math.cos(38.5 * Math.PI / 180);
  const x = coordinates.map(p => p[0] * cosine), y = coordinates.map(p => p[1]);
  const minX = Math.min(...x), maxX = Math.max(...x), minY = Math.min(...y), maxY = Math.max(...y);
  const scale = Math.min(650 / (maxX - minX), 420 / (maxY - minY));
  const midX = (minX + maxX) / 2, midY = (minY + maxY) / 2;
  return p => [425 + (p[0] * cosine - midX) * scale, 245 - (p[1] - midY) * scale];
}
export function geometryPath(geometry, project) {
  const polygons = geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates;
  return polygons.map(polygon => polygon.map(ring => ring.map((point, i) => {
    const [x, y] = project(point); return `${i ? 'L' : 'M'}${x.toFixed(2)},${y.toFixed(2)}`;
  }).join(' ') + ' Z').join(' ')).join(' ');
}
