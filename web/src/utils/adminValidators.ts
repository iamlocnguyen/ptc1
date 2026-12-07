/**
 * Pure SRP validation, coordinate parsing, and deep-snapshot helpers for Web Admin forms (ADM-003/005/008).
 */

export interface CoordValidationResult {
  valid: boolean;
  lat: number | null;
  lon: number | null;
  error: string | null;
}

/**
 * Safely parse a coordinate input string/number without throwing on empty strings or "-".
 */
export function parseSafeCoordinate(raw: unknown): number | null {
  if (raw === null || raw === undefined || typeof raw === "boolean") {
    return null;
  }
  if (typeof raw === "number") {
    return Number.isFinite(raw) ? raw : null;
  }
  if (typeof raw === "string") {
    const trimmed = raw.trim();
    if (!trimmed || trimmed === "-" || trimmed === "+" || trimmed === ".") {
      return null;
    }
    const parsed = Number(trimmed);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
}

/**
 * Validate a latitude/longitude pair within WGS-84 bounds.
 */
export function validateLatLonPair(rawLat: unknown, rawLon: unknown): CoordValidationResult {
  const lat = parseSafeCoordinate(rawLat);
  const lon = parseSafeCoordinate(rawLon);
  if (lat === null || lon === null) {
    return { valid: false, lat: null, lon: null, error: "Tọa độ không hợp lệ." };
  }
  if (lat < -90 || lat > 90) {
    return { valid: false, lat: null, lon: null, error: "Vĩ độ phải nằm trong [-90, 90]." };
  }
  if (lon < -180 || lon > 180) {
    return { valid: false, lat: null, lon: null, error: "Kinh độ phải nằm trong [-180, 180]." };
  }
  return { valid: true, lat, lon, error: null };
}

/**
 * Convert cleared/whitespace-only string fields to `null` (preserving ADM-005 nullable semantics).
 */
export function normalizeOptionalString(val: unknown): string | null {
  if (val === null || val === undefined) {
    return null;
  }
  const trimmed = String(val).trim();
  return trimmed.length > 0 ? trimmed : null;
}

/**
 * Create an isolated deep snapshot for dirty-check comparison so mutations never corrupt baseline.
 */
export function createDeepSnapshot<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

/**
 * Compare current form state against its initial deep snapshot.
 */
export function isSnapshotDirty<T>(initialSnapshot: T, current: T): boolean {
  return JSON.stringify(initialSnapshot) !== JSON.stringify(current);
}
