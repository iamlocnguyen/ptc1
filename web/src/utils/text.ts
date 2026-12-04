/**
 * Chuẩn hóa chuỗi tiếng Việt về dạng không dấu, chữ thường để tìm kiếm/đối chiếu.
 */
export function normalizeText(str?: string | null): string {
  if (!str) return '';
  return str
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .trim();
}

/**
 * Tách chuỗi phân cách bởi dấu phẩy thành mảng chuỗi sạch, bỏ phần tử rỗng.
 */
export function splitCommaList(val?: string | null): string[] {
  if (!val) return [];
  return val
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
}

/**
 * Định dạng chuỗi thời gian ISO sang giờ địa phương `dd/MM/yyyy HH:mm`.
 */
export function formatLocalDateTime(dateStr?: string | null, fallback = '—'): string {
  if (!dateStr) return fallback;
  const d = new Date(dateStr);
  if (isNaN(d.getTime())) return dateStr;
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/**
 * Chuẩn hóa chuỗi tùy chọn: cắt khoảng trắng, trả về `null` nếu rỗng (để API xóa trắng trường).
 */
export function toNullableText(val?: string | null): string | null {
  if (val == null) return null;
  const trimmed = String(val).trim();
  return trimmed === '' ? null : trimmed;
}

/**
 * Chuẩn hóa số tùy chọn: giữ nguyên `0`, trả về `null` nếu rỗng hoặc không hợp lệ.
 */
export function toNullableNumber(val: unknown): number | null {
  if (val === null || val === undefined) return null;
  const raw = String(val).trim();
  if (raw === '') return null;
  const num = Number(raw);
  return Number.isFinite(num) ? num : null;
}

/**
 * Chuẩn hóa giá trị đếm biểu đồ sang số không âm hữu hạn (lỗi/âm/không hợp lệ -> `0`).
 */
export function normalizeChartCount(value: unknown): number {
  if (
    value === null ||
    value === undefined ||
    typeof value === 'boolean' ||
    typeof value === 'symbol' ||
    typeof value === 'object'
  ) {
    return 0;
  }
  if (typeof value === 'string' && value.trim() === '') return 0;
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return 0;
  return Math.max(0, parsed);
}

/**
 * Định dạng tọa độ (kinh độ / vĩ độ) thành chuỗi 5 chữ số thập phân,
 * trả về fallback ('—') nếu rỗng, null/undefined, hoặc không phải số hữu hạn.
 */
export function formatCoord(val: unknown, fallback = '—'): string {
  if (
    val === null ||
    val === undefined ||
    typeof val === 'boolean' ||
    typeof val === 'symbol' ||
    typeof val === 'object'
  ) {
    return fallback;
  }
  if (typeof val === 'string' && val.trim() === '') return fallback;
  const num = typeof val === 'number' ? val : Number(String(val).trim());
  if (!Number.isFinite(num)) return fallback;
  return (num === 0 ? 0 : num).toFixed(5);
}

export interface AllergenRuleLike {
  name?: string | null;
  aliases?: Array<string | null | undefined> | null;
  children?: Array<string | null | undefined> | null;
}

/**
 * Gom danh sách nhãn dị ứng chuẩn từ `allergen_rules` và danh sách gợi ý API,
 * loại bỏ các alias trùng lặp (không phân biệt hoa/thường), nhưng giữ `preserveValue`
 * nếu bản ghi đang lưu giá trị đó.
 */
export function dedupeAllergenOptions(
  rules: AllergenRuleLike[] = [],
  apiOptions: Array<string | null | undefined> = [],
  preserveValue?: string | null,
): string[] {
  const canonicalSet = new Set<string>();
  const aliasSet = new Set<string>();
  const seen = new Set<string>();
  const result: string[] = [];

  const pushUnique = (raw?: string | null) => {
    const clean = (raw || '').trim();
    if (!clean) return;
    const cf = clean.toLowerCase();
    if (!seen.has(cf)) {
      seen.add(cf);
      result.push(clean);
    }
  };

  for (const rule of rules || []) {
    const ruleName = (rule?.name || '').trim();
    if (ruleName) {
      canonicalSet.add(ruleName.toLowerCase());
      pushUnique(ruleName);
    }
    for (const child of rule?.children || []) {
      const cleanChild = (child || '').trim();
      if (cleanChild) {
        canonicalSet.add(cleanChild.toLowerCase());
        pushUnique(cleanChild);
      }
    }
    for (const alias of rule?.aliases || []) {
      const cleanAlias = (alias || '').trim();
      if (cleanAlias) {
        aliasSet.add(cleanAlias.toLowerCase());
      }
    }
  }

  for (const opt of apiOptions || []) {
    const clean = (opt || '').trim();
    if (!clean) continue;
    const cf = clean.toLowerCase();
    if (aliasSet.has(cf) && !canonicalSet.has(cf)) {
      continue;
    }
    pushUnique(clean);
  }

  const preserved = (preserveValue || '').trim();
  if (preserved) {
    pushUnique(preserved);
  }

  return result;
}
