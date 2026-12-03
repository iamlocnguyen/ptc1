import { computed, ref } from 'vue';

export interface DirtyFieldEntry {
  label: string;
  value: unknown;
}

/**
 * Theo dõi thay đổi từng trường trong form chỉnh sửa:
 * - `capture(fields)`: lưu snapshot ban đầu khi mở form
 * - `dirtyMap`: `{ [key]: boolean }` để tô viền và gắn nhãn "Đã sửa"
 * - `changedLabels`: danh sách tên các trường đã thay đổi
 */
export function useDirtyFields(
  getFields: () => Record<string, DirtyFieldEntry>,
  isEnabled: () => boolean = () => true,
) {
  const initialMap = ref<Record<string, string>>({});
  const hasCaptured = ref(false);

  function serialize(val: unknown): string {
    return JSON.stringify(val ?? null);
  }

  function capture() {
    const fields = getFields();
    const snap: Record<string, string> = {};
    for (const [k, item] of Object.entries(fields)) {
      snap[k] = serialize(item.value);
    }
    initialMap.value = snap;
    hasCaptured.value = true;
  }

  function reset() {
    hasCaptured.value = false;
    initialMap.value = {};
  }

  const dirtyMap = computed<Record<string, boolean>>(() => {
    if (!hasCaptured.value || !isEnabled()) return {};
    const fields = getFields();
    const res: Record<string, boolean> = {};
    for (const [k, item] of Object.entries(fields)) {
      res[k] = serialize(item.value) !== initialMap.value[k];
    }
    return res;
  });

  const changedLabels = computed<string[]>(() => {
    if (!hasCaptured.value || !isEnabled()) return [];
    const fields = getFields();
    return Object.entries(fields)
      .filter(([k, item]) => serialize(item.value) !== initialMap.value[k])
      .map(([, item]) => item.label);
  });

  return { capture, reset, dirtyMap, changedLabels };
}
