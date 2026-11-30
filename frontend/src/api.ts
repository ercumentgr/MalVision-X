export const base = '/api/v1';
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(base + path, init);
  if (!response.ok) {
    const body = await response.text();
    let detail: unknown;
    try { detail = JSON.parse(body).detail; } catch { detail = body; }
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail ?? response.status));
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
export const json = (data: unknown): RequestInit => ({
  method:'POST', headers:{'Content-Type':'application/json'},body:JSON.stringify(data),
});
export const src = (image: string) => 'data:image/png;base64,' + image;
export function coordinates(clientX: number, clientY: number, bounds: Pick<DOMRect,'left'|'top'|'width'|'height'>, width: number, height: number) {
  return { x:Math.min(width-1,Math.max(0,Math.floor((clientX-bounds.left)/bounds.width*width))),
    y:Math.min(height-1,Math.max(0,Math.floor((clientY-bounds.top)/bounds.height*height))) };
}
