/**
 * SRP async list loader with monotonic request-ID race-condition protection (S7).
 * Framework-agnostic core controller usable both inside Vue composables and pure Node tests.
 */

export interface AsyncListState<T> {
  items: T[];
  loading: boolean;
  error: string | null;
}

export class AsyncListController<T, P = void> {
  private _state: AsyncListState<T> = {
    items: [],
    loading: false,
    error: null,
  };
  private _latestRequestId = 0;
  private readonly _fetcher: (params: P) => Promise<T[]>;

  constructor(fetcher: (params: P) => Promise<T[]>) {
    this._fetcher = fetcher;
  }

  get state(): Readonly<AsyncListState<T>> {
    return this._state;
  }

  /**
   * Fetch list data; if a newer `load()` call is started before this one resolves,
   * the stale response is cleanly discarded without mutating state (S7).
   */
  async load(params: P): Promise<boolean> {
    const requestId = ++this._latestRequestId;
    this._state = {
      ...this._state,
      loading: true,
      error: null,
    };

    try {
      const data = await this._fetcher(params);
      if (requestId !== this._latestRequestId) {
        return false;
      }
      this._state = {
        items: Array.isArray(data) ? data : [],
        loading: false,
        error: null,
      };
      return true;
    } catch (err) {
      if (requestId !== this._latestRequestId) {
        return false;
      }
      this._state = {
        ...this._state,
        loading: false,
        error: err instanceof Error ? err.message : String(err),
      };
      return false;
    }
  }

  cancelPending(): void {
    this._latestRequestId += 1;
    this._state = {
      ...this._state,
      loading: false,
    };
  }
}
