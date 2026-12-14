/**
 * Lỗi HTTP có cấu trúc trả về từ tầng transport của Web Admin API client.
 */
export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;

  /**
   * Khởi tạo `ApiError` kèm mã trạng thái HTTP, thông điệp thân thiện và payload lỗi gốc.
   */
  constructor(status: number, message: string, detail: unknown = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

/**
 * Kiểm tra lỗi có phải `ApiError` khớp đúng mã trạng thái HTTP `status` hay không.
 */
export function isApiStatus(err: unknown, status: number): err is ApiError {
  return err instanceof ApiError && err.status === status;
}

/**
 * Trích xuất thông điệp lỗi an toàn từ giá trị `unknown` trong khối `catch`.
 */
export function getErrorMessage(err: unknown, fallback: string): string {
  if (err instanceof Error && err.message.trim().length > 0) {
    return err.message;
  }
  if (typeof err === 'object' && err !== null && 'message' in err) {
    const msg = (err as { message?: unknown }).message;
    if (typeof msg === 'string' && msg.trim().length > 0) {
      return msg;
    }
  }
  return fallback;
}
