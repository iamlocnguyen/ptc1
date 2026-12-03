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
