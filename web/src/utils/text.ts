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
