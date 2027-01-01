<script setup lang="ts">
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue';
import type { Restaurant } from '../../types';
import { getErrorMessage } from '../../types/errors';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import { normalizeText, formatCoord, toNullableNumber } from '../../utils/text';
import PageHeader from '../common/PageHeader.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import ImageUploadInput from '../common/ImageUploadInput.vue';
import ServiceLicensePicker from './ServiceLicensePicker.vue';
import L from 'leaflet';
import {
  Plus,
  Search,
  UtensilsCrossed,
  Trash2,
  MapPin,
  Compass,
  Navigation,
  Layers,
  Save,
  RotateCcw,
  RefreshCw,
  Store,
  Settings,
} from 'lucide-vue-next';

const props = defineProps<{
  restaurants: Restaurant[];
  loading: boolean;
}>();

const emit = defineEmits<{
  (e: 'selectRestaurantMenu', restaurantId: number): void;
  (e: 'restaurantCreated', restaurant: Restaurant): void;
  (e: 'restaurantUpdated', restaurant: Restaurant): void;
  (e: 'restaurantDeleted', restaurantId: number): void;
  (e: 'refresh'): void;
}>();

const { showToast } = useToast();

const failedImageMap = ref<Record<number, boolean>>({});

// --- MASTER LIST STATE (SEARCH, FILTER & PAGINATION) ---
const PAGE_SIZE = 20;
const searchQuery = ref('');
const statusFilter = ref<'all' | 'on' | 'off'>('all');
const selectedRestaurantId = ref<number | null>(null);
const serviceLicensePickerRef = ref<InstanceType<typeof ServiceLicensePicker> | null>(null);
const page = ref(1);
const pendingRevealId = ref<number | null>(null);

// Filtered restaurants
const filteredRestaurants = computed(() => {
  const q = normalizeText(searchQuery.value);
  return props.restaurants.filter((r) => {
    if (statusFilter.value === 'on' && !r.is_active) return false;
    if (statusFilter.value === 'off' && r.is_active) return false;
    if (!q) return true;
    const textTarget = normalizeText(`${r.name} ${r.phone || ''} ${r.address || ''}`);
    return textTarget.includes(q);
  });
});

const pageCount = computed(() => Math.max(1, Math.ceil(filteredRestaurants.value.length / PAGE_SIZE)));

const pagedRestaurants = computed(() => {
  const start = (page.value - 1) * PAGE_SIZE;
  return filteredRestaurants.value.slice(start, start + PAGE_SIZE);
});

watch([searchQuery, statusFilter], () => {
  page.value = 1;
});

watch(pageCount, (nextCount) => {
  if (page.value > nextCount) {
    page.value = nextCount;
  }
});

function revealInList(id: number) {
  const idx = filteredRestaurants.value.findIndex((r) => r.id === id);
  if (idx !== -1) {
    page.value = Math.floor(idx / PAGE_SIZE) + 1;
    pendingRevealId.value = null;
  } else {
    pendingRevealId.value = id;
  }
}

watch(filteredRestaurants, () => {
  if (pendingRevealId.value != null) {
    const target = pendingRevealId.value;
    const idx = filteredRestaurants.value.findIndex((r) => r.id === target);
    if (idx !== -1) {
      page.value = Math.floor(idx / PAGE_SIZE) + 1;
      pendingRevealId.value = null;
    }
  }
});

const currentSelectedRestaurant = computed(() => {
  if (!selectedRestaurantId.value) return null;
  return props.restaurants.find((r) => r.id === selectedRestaurantId.value) || null;
});

// --- FORM STATE ---
type FormMode = 'edit' | 'create';
const mode = ref<FormMode>('edit');

const formName = ref('');
const formAddress = ref('');
const formPhone = ref('');
const formDesc = ref('');
const formImageUrl = ref('');
const pendingImageFile = ref<File | null>(null);
const formOpenTime = ref('08:00');
const formCloseTime = ref('22:00');
const formLat = ref(21.0055);
const formLon = ref(105.9325);
const formIsActive = ref(true);
const formIsSponsor = ref(false);
const formRating = ref<number | undefined>(undefined);
const formAdminRating = ref<number | undefined>(undefined);
const formLicenses = ref<string[]>([]);
const savedLicenses = ref<string[]>([]);
const formLicenseImages = ref<Record<string, string>>({});
const formLicenseExpiries = ref<Record<string, string>>({});
const pendingLicenseProofFiles = ref<Record<string, File>>({});
const formSaving = ref(false);
const formError = ref<string | null>(null);

// --- LEAFLET MAP STATE ---
const mapContainer = ref<HTMLElement | null>(null);
let mapInstance: L.Map | null = null;
let currentTileLayer: L.TileLayer | null = null;
let markerInstance: L.Marker | null = null;

const currentTileSource = ref<'google' | 'osm'>('google');

const HVNN_CENTER = { lat: 21.0055, lng: 105.9325 };

function createCustomPin(isSponsor = false) {
  return L.divIcon({
    className: 'custom-map-pin-container',
    html: `
      <div style="position: relative; width: 34px; height: 42px; transform: translate(-50%, -100%); filter: drop-shadow(0 3px 6px rgba(0,0,0,0.35));">
        <svg width="34" height="42" viewBox="0 0 34 42" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M17 0C7.611 0 0 7.611 0 17C0 27.5 17 42 17 42C17 42 34 27.5 34 17C34 7.611 26.389 0 17 0Z" fill="${isSponsor ? '#f59e0b' : '#ef4444'}"/>
          <circle cx="17" cy="16" r="6.5" fill="#ffffff"/>
          <circle cx="17" cy="16" r="3" fill="${isSponsor ? '#d97706' : '#b91c1c'}"/>
        </svg>
      </div>
    `,
    iconSize: [0, 0],
    iconAnchor: [0, 0],
    popupAnchor: [0, -42],
  });
}

function initMap() {
  if (!mapContainer.value || mapInstance) return;

  const initialLat = toNullableNumber(formLat.value) ?? HVNN_CENTER.lat;
  const initialLon = toNullableNumber(formLon.value) ?? HVNN_CENTER.lng;

  mapInstance = L.map(mapContainer.value, {
    center: [initialLat, initialLon],
    zoom: 16,
    zoomControl: true,
  });

  applyTileLayer();

  // Create draggable marker
  markerInstance = L.marker([initialLat, initialLon], {
    icon: createCustomPin(formIsSponsor.value),
    draggable: true,
  }).addTo(mapInstance);

  markerInstance.on('dragend', () => {
    if (!markerInstance) return;
    const pos = markerInstance.getLatLng();
    const lat = Number(pos.lat.toFixed(6));
    const lon = Number(pos.lng.toFixed(6));
    formLat.value = lat;
    formLon.value = lon;
    showToast(`Đã chọn toạ độ: (${lat}, ${lon})`);
  });

  // Click on map to set position
  mapInstance.on('click', (e: L.LeafletMouseEvent) => {
    const lat = Number(e.latlng.lat.toFixed(6));
    const lon = Number(e.latlng.lng.toFixed(6));
    formLat.value = lat;
    formLon.value = lon;
    updateMarkerPosition(lat, lon, false);
    showToast(`Đã chọn toạ độ: (${lat}, ${lon})`);
  });
}

function applyTileLayer() {
  if (!mapInstance) return;
  if (currentTileLayer) {
    mapInstance.removeLayer(currentTileLayer);
  }

  if (currentTileSource.value === 'google') {
    // Google Street tile with clean POI filter (like Mobile Flutter)
    currentTileLayer = L.tileLayer(
      'https://mt{s}.google.com/vt/lyrs=m&hl=vi&scale=2&apistyle=s.t:2|p.v:off,s.t:4|p.v:off&x={x}&y={y}&z={z}',
      {
        subdomains: ['0', '1', '2', '3'],
        maxZoom: 20,
        attribution: 'Map &copy; Google Maps',
      }
    ).addTo(mapInstance);
  } else {
    // OpenStreetMap standard tile
    currentTileLayer = L.tileLayer(
      'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
      {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap contributors',
      }
    ).addTo(mapInstance);
  }
}

function toggleTileSource() {
  currentTileSource.value = currentTileSource.value === 'google' ? 'osm' : 'google';
  applyTileLayer();
  showToast(
    currentTileSource.value === 'google'
      ? 'Đã chuyển sang nền Google Maps (Việt hoá)'
      : 'Đã chuyển sang nền OpenStreetMap'
  );
}

function updateMarkerPosition(lat: number, lon: number, pan = true) {
  if (!markerInstance || !mapInstance) return;
  if (isNaN(lat) || isNaN(lon)) return;
  markerInstance.setLatLng([lat, lon]);
  markerInstance.setIcon(createCustomPin(formIsSponsor.value));
  if (pan) {
    const center = mapInstance.getCenter();
    const zoom = mapInstance.getZoom();
    const isSameSpot =
      Math.abs(center.lat - lat) < 0.00001 &&
      Math.abs(center.lng - lon) < 0.00001 &&
      zoom >= 16;
    if (!isSameSpot) {
      mapInstance.flyTo([lat, lon], Math.max(zoom, 16), {
        duration: 0.8,
      });
    }
  }
}

function centerToHvnn() {
  formLat.value = HVNN_CENTER.lat;
  formLon.value = HVNN_CENTER.lng;
  updateMarkerPosition(HVNN_CENTER.lat, HVNN_CENTER.lng, true);
  showToast('Đã định vị về Học viện Nông nghiệp (HVNN)');
}

function centerToCurrentRestaurant() {
  if (currentSelectedRestaurant.value) {
    const lat = currentSelectedRestaurant.value.latitude;
    const lon = currentSelectedRestaurant.value.longitude;
    formLat.value = lat;
    formLon.value = lon;
    updateMarkerPosition(lat, lon, true);
  }
}

// Watch coordinate input changes manually typed
watch([formLat, formLon], ([newLat, newLon]) => {
  const lat = toNullableNumber(newLat);
  const lon = toNullableNumber(newLon);
  if (lat !== null && lon !== null && lat >= -90 && lat <= 90 && lon >= -180 && lon <= 180) {
    if (markerInstance) {
      markerInstance.setLatLng([lat, lon]);
    }
  }
});

watch(formIsSponsor, (val) => {
  if (markerInstance) {
    markerInstance.setIcon(createCustomPin(val));
  }
});

const formSnapshot = ref('');
const initialFieldsMap = ref<Record<string, unknown>>({});
const showDiscardConfirm = ref(false);
let pendingDiscardAction: (() => void) | null = null;

function getFormFieldsSnapshot() {
  return {
    name: { label: 'Tên quán', value: formName.value },
    phone: { label: 'Số điện thoại', value: formPhone.value },
    address: { label: 'Địa chỉ', value: formAddress.value },
    lat: { label: 'Vĩ độ', value: toNullableNumber(formLat.value) },
    lon: { label: 'Kinh độ', value: toNullableNumber(formLon.value) },
    hours: { label: 'Giờ mở cửa', value: `${formOpenTime.value}-${formCloseTime.value}` },
    rating: { label: 'Đánh giá khách', value: formRating.value ?? null },
    adminRating: { label: 'Admin đánh giá', value: formAdminRating.value ?? null },
    licenses: {
      label: 'Nhãn chứng nhận',
      value: `${[...formLicenses.value].sort().join(',')}|exp:${[...formLicenses.value].sort().map((c) => `${c}=${formLicenseExpiries.value[c] || ''}`).join(',')}|pending:${Object.keys(pendingLicenseProofFiles.value).sort().join(',')}`,
    },
    isSponsor: { label: 'Tài trợ', value: formIsSponsor.value },
    isActive: { label: 'Trạng thái', value: formIsActive.value },
    image: { label: 'Ảnh cửa hàng', value: `${formImageUrl.value}|${Boolean(pendingImageFile.value)}` },
    desc: { label: 'Mô tả quán', value: formDesc.value },
  };
}

function captureFormSnapshot() {
  const fields = getFormFieldsSnapshot();
  const vals: Record<string, unknown> = {};
  for (const [k, item] of Object.entries(fields)) {
    vals[k] = item.value;
  }
  initialFieldsMap.value = vals;
  formSnapshot.value = currentFormState();
}

const dirtyFieldMap = computed<Record<string, boolean>>(() => {
  if (mode.value !== 'edit' || !formSnapshot.value) return {};
  const fields = getFormFieldsSnapshot();
  const map: Record<string, boolean> = {};
  for (const [k, item] of Object.entries(fields)) {
    map[k] = item.value !== initialFieldsMap.value[k];
  }
  return map;
});

const changedFieldLabels = computed<string[]>(() => {
  if (mode.value !== 'edit' || !formSnapshot.value) return [];
  const fields = getFormFieldsSnapshot();
  return Object.entries(fields)
    .filter(([k, item]) => item.value !== initialFieldsMap.value[k])
    .map(([, item]) => item.label);
});

function currentFormState(): string {
  const fields = getFormFieldsSnapshot();
  return JSON.stringify([
    mode.value,
    selectedRestaurantId.value,
    ...Object.values(fields).map((f) => f.value),
  ]);
}

const isFormDirty = computed(() => Boolean(formSnapshot.value) && currentFormState() !== formSnapshot.value);

function runWithDiscardConfirm(action: () => void) {
  if (isFormDirty.value) {
    pendingDiscardAction = action;
    showDiscardConfirm.value = true;
  } else {
    action();
  }
}

function confirmDiscardForm() {
  showDiscardConfirm.value = false;
  const act = pendingDiscardAction;
  pendingDiscardAction = null;
  if (act) act();
}

// --- SELECT / SWITCH LOGIC ---
function selectRestaurant(r: Restaurant, pan = true) {
  mode.value = 'edit';
  formError.value = null;
  selectedRestaurantId.value = r.id;
  pendingImageFile.value = null;
  formName.value = r.name;
  formAddress.value = r.address || '';
  formPhone.value = r.phone || '';
  formDesc.value = r.description || '';
  formImageUrl.value = r.image_url || '';
  formOpenTime.value = r.open_time || '08:00';
  formCloseTime.value = r.close_time || '22:00';
  formLat.value = r.latitude;
  formLon.value = r.longitude;
  formIsActive.value = r.is_active;
  formIsSponsor.value = Boolean(r.is_sponsor);
  formRating.value = r.rating !== null && r.rating !== undefined ? r.rating : undefined;
  formAdminRating.value = r.admin_rating !== null && r.admin_rating !== undefined ? r.admin_rating : undefined;
  const rawLicenses = Array.isArray(r.licenses) ? r.licenses : [];
  formLicenses.value = rawLicenses
    .map((l) => String(l.type || '').trim().toUpperCase())
    .filter((code) => code === 'ATTP' || code === 'PCCC' || code === 'GPKD');
  savedLicenses.value = [...formLicenses.value];
  const imgMap: Record<string, string> = {};
  const expMap: Record<string, string> = {};
  for (const item of rawLicenses) {
    const code = String(item.type || '').toUpperCase();
    if (!code) continue;
    if (item.image_url) imgMap[code] = String(item.image_url);
    if (item.expires_at) expMap[code] = String(item.expires_at).slice(0, 10);
  }
  formLicenseImages.value = imgMap;
  formLicenseExpiries.value = expMap;
  pendingLicenseProofFiles.value = {};
  captureFormSnapshot();

  updateMarkerPosition(r.latitude, r.longitude, pan);
  nextTick(() => mapInstance?.invalidateSize({ animate: false }));
}

function requestSelectRestaurant(r: Restaurant) {
  if (mode.value === 'edit' && selectedRestaurantId.value === r.id) return;
  runWithDiscardConfirm(() => selectRestaurant(r));
}

function switchToCreateMode() {
  mode.value = 'create';
  formError.value = null;
  selectedRestaurantId.value = null;
  pendingImageFile.value = null;
  formName.value = '';
  formAddress.value = '';
  formPhone.value = '';
  formDesc.value = '';
  formImageUrl.value = '';
  formOpenTime.value = '08:00';
  formCloseTime.value = '22:00';
  formLat.value = HVNN_CENTER.lat;
  formLon.value = HVNN_CENTER.lng;
  formIsActive.value = true;
  formIsSponsor.value = false;
  formRating.value = undefined;
  formAdminRating.value = undefined;
  formLicenses.value = [];
  savedLicenses.value = [];
  formLicenseImages.value = {};
  formLicenseExpiries.value = {};
  pendingLicenseProofFiles.value = {};
  captureFormSnapshot();

  updateMarkerPosition(HVNN_CENTER.lat, HVNN_CENTER.lng, true);
  nextTick(() => mapInstance?.invalidateSize({ animate: false }));
  showToast('Đang ở chế độ Thêm quán mới. Hãy click bản đồ để chọn tọa độ!');
}

function requestSwitchToCreateMode() {
  if (mode.value === 'create') return;
  runWithDiscardConfirm(switchToCreateMode);
}

function cancelForm() {
  if (mode.value === 'create') {
    if (props.restaurants.length > 0) {
      selectRestaurant(props.restaurants[0]);
    } else {
      switchToCreateMode();
    }
  } else if (currentSelectedRestaurant.value) {
    selectRestaurant(currentSelectedRestaurant.value);
  }
}

// Initialize selection on load
watch(
  () => props.restaurants,
  (list) => {
    if (list && list.length > 0) {
      if (
        mode.value === 'edit' &&
        (!selectedRestaurantId.value || !list.some((r) => r.id === selectedRestaurantId.value))
      ) {
        selectRestaurant(list[0]);
      }
    }
  },
  { immediate: true }
);

let mountInvalidateTimer: ReturnType<typeof setTimeout> | null = null;

onMounted(() => {
  nextTick(() => {
    initMap();
    if (props.restaurants.length > 0 && selectedRestaurantId.value) {
      const found = props.restaurants.find((r) => r.id === selectedRestaurantId.value);
      if (found) selectRestaurant(found, false);
    }
    // Chờ hiệu ứng tab-fade-slide (220ms) kết thúc rồi mới invalidateSize không animate
    mountInvalidateTimer = setTimeout(() => {
      mapInstance?.invalidateSize({ animate: false });
    }, 260);
  });
});

onBeforeUnmount(() => {
  if (mountInvalidateTimer) {
    clearTimeout(mountInvalidateTimer);
    mountInvalidateTimer = null;
  }
  if (mapInstance) {
    mapInstance.remove();
    mapInstance = null;
  }
});

// --- SUBMIT SAVE (CREATE OR EDIT) ---
function handleUploadedRestaurant(updated: Restaurant) {
  delete failedImageMap.value[updated.id];
  formImageUrl.value = updated.image_url || '';
  emit('restaurantUpdated', updated);
}

async function handleSubmitForm() {
  formError.value = null;
  if (!formName.value.trim() || !formAddress.value.trim()) {
    const msg = 'Vui lòng nhập tên quán và địa chỉ';
    formError.value = msg;
    showToast(msg);
    return;
  }
  const cleanPhone = formPhone.value.trim();
  if (cleanPhone) {
    const rawDigits = cleanPhone.replace(/[-. ]/g, '');
    const phoneRegex = /^(0|\+84)[0-9]{9,10}$/;
    if (!phoneRegex.test(rawDigits)) {
      const msg = 'Số điện thoại không hợp lệ (phải từ 10-11 chữ số)';
      formError.value = msg;
      showToast(msg);
      return;
    }
  }
  const latNum = toNullableNumber(formLat.value);
  const lonNum = toNullableNumber(formLon.value);
  if (
    latNum === null ||
    lonNum === null ||
    latNum < -90 ||
    latNum > 90 ||
    lonNum < -180 ||
    lonNum > 180
  ) {
    const msg = 'Toạ độ (vĩ độ / kinh độ) không hợp lệ';
    formError.value = msg;
    showToast(msg);
    return;
  }

  if (formRating.value !== undefined && formRating.value !== null && String(formRating.value).trim() !== '') {
    const rNum = Number(formRating.value);
    if (!Number.isFinite(rNum) || rNum < 0 || rNum > 5) {
      const msg = 'Điểm đánh giá phải từ 0.0 đến 5.0 sao';
      formError.value = msg;
      showToast(msg);
      return;
    }
  }

  if (formAdminRating.value !== undefined && formAdminRating.value !== null && String(formAdminRating.value).trim() !== '') {
    const arNum = Number(formAdminRating.value);
    if (!Number.isFinite(arNum) || arNum < 0 || arNum > 5) {
      const msg = 'Điểm Admin thẩm định phải từ 0.0 đến 5.0 sao';
      formError.value = msg;
      showToast(msg);
      return;
    }
  }

  formSaving.value = true;
  try {
    const trimmedImageUrl = formImageUrl.value.trim();
    const effectiveImageUrl = trimmedImageUrl.startsWith('blob:') ? '' : trimmedImageUrl;
    const parseOptionalNum = (val: unknown) => {
      if (val === undefined || val === null || String(val).trim() === '') return null;
      const num = Number(val);
      return isNaN(num) ? null : num;
    };
    const basePayload = {
      name: formName.value.trim(),
      address: formAddress.value.trim(),
      phone: formPhone.value.trim() || null,
      description: formDesc.value.trim() || null,
      open_time: formOpenTime.value || null,
      close_time: formCloseTime.value || null,
      latitude: latNum,
      longitude: lonNum,
      is_sponsor: formIsSponsor.value,
      rating: parseOptionalNum(formRating.value),
      admin_rating: parseOptionalNum(formAdminRating.value),
      licenses: formLicenses.value
        .filter((code): code is 'ATTP' | 'PCCC' | 'GPKD' => code === 'ATTP' || code === 'PCCC' || code === 'GPKD')
        .map((code) => ({
          type: code,
          image_url: formLicenseImages.value[code] || null,
          expires_at: formLicenseExpiries.value[code]?.trim() || null,
        })),
    };

    if (mode.value === 'create') {
      const created = await api.createRestaurantAsAdmin({
        ...basePayload,
        image_url: effectiveImageUrl || undefined,
      });
      let finalRestaurant = created;
      if (pendingImageFile.value) {
        try {
          finalRestaurant = await api.uploadRestaurantImage(created.id, pendingImageFile.value);
          pendingImageFile.value = null;
        } catch (uploadErr: unknown) {
          showToast(
            `Đã tạo quán "${created.name}", nhưng chưa tải được ảnh cửa hàng: ${getErrorMessage(uploadErr, 'Lỗi tải ảnh')}`
          );
        }
      }
      // Tải lần lượt các ảnh minh chứng giấy phép (ATTP, PCCC...) đã chọn khi tạo quán
      const failedProofs: string[] = [];
      for (const [code, file] of Object.entries(pendingLicenseProofFiles.value)) {
        if (!formLicenses.value.includes(code)) continue;
        try {
          finalRestaurant = await api.uploadRestaurantLicenseProof(finalRestaurant.id, code, file);
        } catch {
          failedProofs.push(code);
        }
      }
      pendingLicenseProofFiles.value = {};
      if (failedProofs.length > 0) {
        showToast(
          `Đã tạo quán "${finalRestaurant.name}", nhưng chưa tải được ảnh minh chứng: ${failedProofs.join(', ')}`
        );
      } else {
        showToast(`Đã thêm quán mới "${finalRestaurant.name}" thành công!`);
      }
      delete failedImageMap.value[finalRestaurant.id];
      emit('restaurantCreated', finalRestaurant);
      selectRestaurant(finalRestaurant);
      revealInList(finalRestaurant.id);
    } else {
      if (!selectedRestaurantId.value) return;
      let finalRestaurant = await api.updateRestaurantAsAdmin(selectedRestaurantId.value, {
        ...basePayload,
        image_url: effectiveImageUrl || null,
        is_active: formIsActive.value,
      });
      // Tải các ảnh minh chứng đang chờ cho những chứng chỉ mới tích chọn ở chế độ sửa
      const failedProofs: string[] = [];
      for (const [code, file] of Object.entries(pendingLicenseProofFiles.value)) {
        if (!formLicenses.value.includes(code)) continue;
        try {
          finalRestaurant = await api.uploadRestaurantLicenseProof(finalRestaurant.id, code, file);
        } catch {
          failedProofs.push(code);
        }
      }
      pendingLicenseProofFiles.value = {};
      delete failedImageMap.value[finalRestaurant.id];
      emit('restaurantUpdated', finalRestaurant);
      if (failedProofs.length > 0) {
        showToast(
          `Đã lưu quán "${finalRestaurant.name}", nhưng lỗi tải ảnh minh chứng: ${failedProofs.join(', ')}`
        );
      } else {
        showToast(`Đã lưu thay đổi cho quán "${finalRestaurant.name}"!`);
      }
      selectRestaurant(finalRestaurant);
    }
  } catch (err: unknown) {
    const msg = getErrorMessage(err, 'Lỗi khi lưu thông tin quán ăn');
    formError.value = msg;
    showToast(msg);
  } finally {
    formSaving.value = false;
  }
}

// --- DELETE DIALOG ---
const showDeleteConfirm = ref(false);
const deleteLoading = ref(false);

function confirmDeleteCurrent() {
  if (!currentSelectedRestaurant.value) return;
  showDeleteConfirm.value = true;
}

async function handleDeleteSubmit() {
  if (!currentSelectedRestaurant.value) return;
  deleteLoading.value = true;
  const targetId = currentSelectedRestaurant.value.id;
  const targetName = currentSelectedRestaurant.value.name;
  try {
    await api.deleteRestaurant(targetId);
    emit('restaurantDeleted', targetId);
    showToast(`Đã xóa quán "${targetName}" khỏi hệ thống.`);
    showDeleteConfirm.value = false;
    // Select next restaurant
    const remaining = props.restaurants.filter((r) => r.id !== targetId);
    if (remaining.length > 0) {
      selectRestaurant(remaining[0]);
      revealInList(remaining[0].id);
    } else {
      switchToCreateMode();
    }
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể xóa cơ sở quán ăn'));
  } finally {
    deleteLoading.value = false;
  }
}
</script>

<template>
  <div class="restaurants-management-view">
    <PageHeader
      title="Quản lý Cơ sở Quán ăn &amp; Toạ độ"
      subtitle="Quản lý thông tin quán ăn và vị trí trên bản đồ"
    >
      <template #actions>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="loading"
          @click="emit('refresh')"
        >
          <RefreshCw class="btn-icon" :class="{ 'spin-icon': loading }" />
          <span>Làm mới</span>
        </button>
        <button
          type="button"
          class="btn btn-primary"
          @click="serviceLicensePickerRef?.openManageModal()"
        >
          <Settings class="btn-icon" />
          <span>Nhãn chứng nhận</span>
        </button>
        <button
          type="button"
          class="btn btn-primary"
          @click="requestSwitchToCreateMode"
        >
          <Plus class="btn-icon" />
          <span>Thêm quán mới</span>
        </button>
      </template>
    </PageHeader>

    <!-- MASTER - DETAIL LAYOUT -->
    <div class="master-detail-container" :class="{ 'is-create-mode': mode === 'create' }">
      <!-- CỘT TRÁI: MASTER LIST QUÁN ĂN (ẨN KHI THÊM QUÁN MỚI) -->
      <aside v-if="mode !== 'create'" class="master-column">
        <div class="master-header">
          <div class="search-box">
            <Search :size="15" class="search-icon" />
            <input
              v-model="searchQuery"
              type="text"
              class="search-input"
              placeholder="Tìm quán, địa chỉ, SĐT..."
            />
          </div>
        </div>

        <div class="restaurant-scroll-list">
          <div
            v-if="filteredRestaurants.length === 0"
            class="list-empty-state"
          >
            <Store :size="32" class="empty-icon" />
            <p>Không tìm thấy quán nào</p>
          </div>

          <div
            v-for="r in pagedRestaurants"
            :key="r.id"
            class="restaurant-list-item"
            :class="{ active: mode === 'edit' && selectedRestaurantId === r.id }"
            @click="requestSelectRestaurant(r)"
          >
            <div class="item-avatar-wrap">
              <img
                v-if="r.image_url && !failedImageMap[r.id]"
                :src="r.image_url"
                :alt="r.name"
                class="item-avatar"
                loading="lazy"
                decoding="async"
                @error="failedImageMap[r.id] = true"
              />
              <div v-else class="item-avatar-placeholder">
                <Store :size="18" />
              </div>
            </div>

            <div class="item-info">
              <div class="item-title-row">
                <h4 class="item-name" :title="r.name">{{ r.name }}</h4>
              </div>
              <p class="item-address" :title="r.address || ''">
                <MapPin :size="12" />
                <span>{{ r.address }}</span>
              </p>
              <div class="item-footer">
                <span class="status-indicator" :class="r.is_active ? 'active' : 'inactive'">
                  {{ r.is_active ? 'Hoạt động' : 'Tạm dừng' }}
                </span>
                <span v-if="r.dish_count !== undefined" class="item-dishes" style="font-size: 11px; color: var(--mut); margin-left: 6px;">
                  · {{ r.dish_count }} món
                </span>
                <span v-if="r.rating != null && Number.isFinite(Number(r.rating))" class="item-rating">★ {{ Number(r.rating).toFixed(1) }}</span>
              </div>
            </div>
          </div>
        </div>

        <div v-if="filteredRestaurants.length > 0" class="master-pagination">
          <span class="pg-summary">{{ filteredRestaurants.length }} quán</span>
          <div v-if="pageCount > 1" class="pg-btns">
            <button
              type="button"
              class="pg-btn"
              :disabled="page <= 1"
              aria-label="Trang trước"
              @click="page--"
            >
              ‹
            </button>
            <span class="pg-text">{{ page }} / {{ pageCount }}</span>
            <button
              type="button"
              class="pg-btn"
              :disabled="page >= pageCount"
              aria-label="Trang tiếp theo"
              @click="page++"
            >
              ›
            </button>
          </div>
        </div>
      </aside>

      <!-- CỘT PHẢI: DETAIL PANE (FORM BÊN TRÁI, MAP BÊN PHẢI) -->
      <main class="detail-column">
        <!-- LEFT OF DETAIL: RESTAURANT FORM PANEL -->
        <div class="form-panel">
          <div class="form-panel-header">
            <div class="header-left" style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
              <h3 class="form-panel-title">
                {{ mode === 'create' ? 'Thêm quán mới' : `Chỉnh sửa: ${formName || 'Quán ăn'}` }}
              </h3>
              <span
                v-if="mode === 'create' || changedFieldLabels.length > 0"
                style="font-size: 11px; font-weight: 600; padding: 2px 8px; border-radius: 999px;"
                :style="
                  mode === 'create'
                    ? 'background: var(--pri-s); color: var(--pri);'
                    : 'background: #fef3c7; color: #b45309; border: 1px solid #fcd34d;'
                "
              >
                {{ mode === 'create' ? 'Tạo mới' : `Đã sửa ${changedFieldLabels.length} mục` }}
              </span>
            </div>

            <div v-if="mode === 'edit'" class="header-right">
              <button
                type="button"
                class="btn btn-outline btn-sm"
                @click="emit('selectRestaurantMenu', selectedRestaurantId!)"
              >
                <UtensilsCrossed :size="15" />
                <span>Xem thực đơn</span>
              </button>
            </div>
          </div>

          <form class="restaurant-form" novalidate @submit.prevent="handleSubmitForm">
            <div class="restaurant-form-body">
              <div v-if="formError" class="alert alert-error" role="alert" style="margin-bottom: 4px;">
                {{ formError }}
              </div>
              <!-- Row 1: Tên quán -->
              <div class="form-row">
                <div class="form-group flex-2">
                  <label class="form-label">
                    <span>Tên quán *</span>
                    
                  </label>
                  <input
                    v-model="formName"
                    type="text"
                    class="form-input"
                    :class="{ 'is-dirty-input': dirtyFieldMap.name }"
                    placeholder="Ví dụ: Bún Bò Huế Ngự Uyển..."
                    required
                  />
                </div>

                <div class="form-group flex-1">
                  <label class="form-label">
                    <span>Số điện thoại</span>
                    
                  </label>
                  <input
                    v-model="formPhone"
                    type="tel"
                    class="form-input"
                    :class="{ 'is-dirty-input': dirtyFieldMap.phone }"
                    placeholder="0988776655"
                  />
                </div>
              </div>

              <!-- Row 2: Địa chỉ -->
              <div class="form-group">
                <label class="form-label">
                  <span>Địa chỉ *</span>
                  
                </label>
                <input
                  v-model="formAddress"
                  type="text"
                  class="form-input"
                  :class="{ 'is-dirty-input': dirtyFieldMap.address }"
                  placeholder="Số nhà, tên đường, khu vực..."
                  required
                />
              </div>

              <!-- Row 3: Kinh độ - Vĩ độ - Giờ mở cửa -->
              <div class="form-row">
                <div class="form-group flex-1">
                  <label class="form-label">
                    <span>Vĩ độ *</span>
                    
                  </label>
                  <input
                    v-model.number="formLat"
                    type="number"
                    step="any"
                    class="form-input"
                    :class="{ 'is-dirty-input': dirtyFieldMap.lat }"
                    required
                  />
                </div>

                <div class="form-group flex-1">
                  <label class="form-label">
                    <span>Kinh độ *</span>
                    
                  </label>
                  <input
                    v-model.number="formLon"
                    type="number"
                    step="any"
                    class="form-input"
                    :class="{ 'is-dirty-input': dirtyFieldMap.lon }"
                    required
                  />
                </div>

                <div class="form-group flex-2">
                  <label class="form-label">
                    <span>Giờ mở cửa</span>
                    
                  </label>
                  <div class="time-range-group">
                    <input v-model="formOpenTime" type="time" class="form-input time-input" :class="{ 'is-dirty-input': dirtyFieldMap.hours }" />
                    <span class="time-sep">–</span>
                    <input v-model="formCloseTime" type="time" class="form-input time-input" :class="{ 'is-dirty-input': dirtyFieldMap.hours }" />
                  </div>
                </div>
              </div>

              <!-- Row 4: Đánh giá & Giấy phép -->
              <div class="form-row">
                <div class="form-group flex-1">
                  <label class="form-label">
                    <span>Đánh giá khách</span>
                    
                  </label>
                  <input
                    v-model.number="formRating"
                    type="number"
                    step="0.1"
                    min="0"
                    max="5"
                    class="form-input"
                    :class="{ 'is-dirty-input': dirtyFieldMap.rating }"
                    placeholder="4.5"
                  />
                </div>

                <div class="form-group flex-1">
                  <label class="form-label">
                    <span>Admin đánh giá</span>
                    
                  </label>
                  <input
                    v-model.number="formAdminRating"
                    type="number"
                    step="0.1"
                    min="0"
                    max="5"
                    class="form-input"
                    :class="{ 'is-dirty-input': dirtyFieldMap.adminRating }"
                    placeholder="5.0"
                  />
                </div>

                <div class="form-group flex-2 license-group">
                  <label class="form-label">
                    <span>Nhãn chứng nhận & Giấy phép (ATTP, PCCC...)</span>
                  </label>
                  <ServiceLicensePicker
                    ref="serviceLicensePickerRef"
                    v-model="formLicenses"
                    v-model:pending-proof-files="pendingLicenseProofFiles"
                    :dirty="Boolean(dirtyFieldMap.licenses)"
                    :restaurant-id="mode === 'edit' ? selectedRestaurantId : null"
                    :saved-licenses="savedLicenses"
                    :proof-images="formLicenseImages"
                    @proof-updated="(updated) => {
                      const imgMap: Record<string, string> = {};
                      for (const item of updated.licenses || []) {
                        if (item.type && item.image_url) imgMap[String(item.type).toUpperCase()] = String(item.image_url);
                      }
                      formLicenseImages = imgMap;
                      emit('restaurantUpdated', updated);
                    }"
                    @catalog-changed="emit('refresh')"
                  />
                  <div
                    v-if="formLicenses.length > 0"
                    style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 8px; margin-top: 8px;"
                  >
                    <label
                      v-for="code in formLicenses"
                      :key="`exp_${code}`"
                      style="display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--mut);"
                    >
                      <span>Hạn giấy phép {{ code }}</span>
                      <input
                        v-model="formLicenseExpiries[code]"
                        type="date"
                        class="form-input"
                        style="padding: 6px 8px; font-size: 12px;"
                      />
                    </label>
                  </div>
                </div>
              </div>

              <!-- Row 5: Tùy chọn cờ Sponsor & Trạng thái -->
              <div class="form-options-row">
                <label class="checkbox-label">
                  <input v-model="formIsSponsor" type="checkbox" />
                  <span>Ghim nổi bật (Tài trợ)</span>
                  
                </label>

                <label v-if="mode === 'edit'" class="checkbox-label">
                  <input v-model="formIsActive" type="checkbox" />
                  <span>Đang hoạt động</span>
                  
                </label>
              </div>

              <!-- Row 6: Ảnh đại diện -->
              <div class="form-group">
                <ImageUploadInput
                  v-model="formImageUrl"
                  label="Ảnh cửa hàng"
                  placeholder="https://... hoặc tải ảnh cửa hàng từ máy tính"
                  upload-mode="restaurant"
                  :restaurant-id="mode === 'edit' ? selectedRestaurantId : null"
                  :disabled="formSaving"
                  @pending-file-change="(f) => (pendingImageFile = f)"
                  @uploaded-restaurant="handleUploadedRestaurant"
                />
              </div>

              <!-- Row 7: Mô tả -->
              <div class="form-group">
                <div class="desc-label-row">
                  <label class="form-label">
                    <span>Mô tả quán</span>
                    
                  </label>
                  <span class="desc-char-count">{{ formDesc.length }} ký tự</span>
                </div>
                <textarea
                  v-model="formDesc"
                  rows="3"
                  class="form-input form-textarea"
                  :class="{ 'is-dirty-input': dirtyFieldMap.desc }"
                  placeholder="Giới thiệu ngắn gọn về món đặc sắc, không gian quán, chỗ để xe hoặc ghi chú nổi bật..."
                ></textarea>
              </div>
            </div>

            <!-- Thanh tóm tắt các mục đã chỉnh sửa (chỉ hiện khi có thay đổi) -->
            <div v-if="changedFieldLabels.length > 0" class="dirty-summary-bar">
              <span><b>Chưa lưu ({{ changedFieldLabels.length }}):</b> {{ changedFieldLabels.join(', ') }}</span>
            </div>

            <!-- Action buttons (pinned bottom) -->
            <div class="form-actions-bar">
              <div class="actions-left">
                <button
                  v-if="mode === 'edit'"
                  type="button"
                  class="btn btn-danger btn-outline"
                  :disabled="formSaving"
                  @click="confirmDeleteCurrent"
                >
                  <Trash2 :size="15" />
                  <span>Xóa quán</span>
                </button>
              </div>

              <div class="actions-right">
                <button
                  type="button"
                  class="btn btn-outline"
                  :disabled="formSaving"
                  @click="cancelForm"
                >
                  <RotateCcw :size="15" />
                  <span>Hủy</span>
                </button>

                <button
                  type="submit"
                  class="btn btn-primary"
                  :disabled="formSaving"
                >
                  <Save :size="15" />
                  <span>{{ formSaving ? 'Đang lưu...' : (mode === 'create' ? 'Tạo quán' : 'Lưu thay đổi') }}</span>
                </button>
              </div>
            </div>
          </form>
        </div>

        <!-- RIGHT OF DETAIL: LEAFLET MAP PANEL -->
        <div class="map-panel">
          <div class="map-panel-header">
            <div class="map-title-wrap">
              <MapPin :size="15" class="text-primary" />
              <span class="map-title">Bản đồ toạ độ</span>
              <span class="coord-badge">
                {{ formatCoord(formLat) }}, {{ formatCoord(formLon) }}
              </span>
            </div>

            <div class="map-actions">
              <button
                type="button"
                class="map-btn"
                title="Đổi nền Google Maps / OpenStreetMap"
                @click="toggleTileSource"
              >
                <Layers :size="13" />
                <span>{{ currentTileSource === 'google' ? 'Google' : 'OSM' }}</span>
              </button>
              <button
                type="button"
                class="map-btn"
                title="Định vị về Học viện Nông nghiệp"
                @click="centerToHvnn"
              >
                <Compass :size="13" />
                <span>HVNN</span>
              </button>
              <button
                v-if="mode === 'edit' && currentSelectedRestaurant"
                type="button"
                class="map-btn"
                title="Về toạ độ quán hiện tại"
                @click="centerToCurrentRestaurant"
              >
                <Navigation :size="13" />
                <span>Quán</span>
              </button>
            </div>
          </div>

          <!-- Leaflet Map Container -->
          <div ref="mapContainer" class="leaflet-map-box"></div>
          <div class="map-hint">
            <template v-if="mode === 'create'">
              <b>Hướng dẫn:</b> Click trực tiếp lên bản đồ hoặc kéo ghim để chọn toạ độ cho quán mới.
            </template>
            <template v-else>
              Click lên bản đồ hoặc kéo ghim để cập nhật toạ độ cho quán đang chọn.
            </template>
          </div>
        </div>
      </main>
    </div>

    <!-- CONFIRM DELETE DIALOG -->
    <ConfirmDialog
      v-model="showDeleteConfirm"
      title="Xác nhận xóa cơ sở quán ăn"
      :message="`Bạn có chắc chắn muốn xóa vĩnh viễn quán '${currentSelectedRestaurant?.name}'? Toàn bộ thực đơn và đánh giá liên quan sẽ bị xóa theo.`"
      confirm-text="Xóa vĩnh viễn"
      cancel-text="Giữ lại"
      confirm-button-class="btn-danger"
      :loading="deleteLoading"
      @confirm="handleDeleteSubmit"
    />

    <!-- CONFIRM DISCARD CHANGES DIALOG -->
    <ConfirmDialog
      v-model="showDiscardConfirm"
      title="Hủy bỏ thay đổi?"
      message="Bạn đang có thay đổi chưa được lưu ở thông tin quán. Nếu tiếp tục, các thay đổi vừa nhập sẽ bị hủy."
      confirm-text="Bỏ thay đổi"
      cancel-text="Tiếp tục sửa"
      :danger="true"
      @confirm="confirmDiscardForm"
      @cancel="pendingDiscardAction = null"
    />
  </div>
</template>

<style scoped>
.restaurants-management-view {
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: calc(100vh - 44px);
  max-height: calc(100vh - 44px);
  width: 100%;
  box-sizing: border-box;
  overflow: hidden;
}

.restaurants-management-view :deep(.hd) {
  margin-bottom: 0;
  flex-shrink: 0;
}

/* MASTER - DETAIL LAYOUT */
.master-detail-container {
  display: grid;
  grid-template-columns: 290px minmax(0, 1fr);
  grid-template-rows: minmax(0, 1fr);
  gap: 16px;
  flex: 1;
  min-height: 0;
  width: 100%;
  box-sizing: border-box;
  overflow: hidden;
  align-items: stretch;
}

.master-detail-container.is-create-mode {
  grid-template-columns: minmax(0, 1fr);
}

/* MASTER COLUMN (LEFT) */
.master-column {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
}

.master-header {
  padding: 10px 12px;
  border-bottom: 1px solid #f1f5f9;
  display: flex;
  flex-direction: column;
  gap: 8px;
  background: #fafafa;
  flex-shrink: 0;
}

.search-box {
  position: relative;
  display: flex;
  align-items: center;
}

.search-icon {
  position: absolute;
  left: 10px;
  color: #94a3b8;
  pointer-events: none;
}

.search-input {
  width: 100%;
  padding: 7px 10px 7px 32px;
  font-size: 13px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  outline: none;
  background: #ffffff;
  transition: border-color 0.15s;
}

.search-input:focus {
  border-color: var(--pri);
}

.filter-row {
  display: flex;
  gap: 8px;
}

.filter-select {
  width: 100%;
  padding: 6px 10px;
  font-size: 12px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  background: #ffffff;
  color: #334155;
  outline: none;
}

.restaurant-scroll-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  scrollbar-width: thin;
  scrollbar-color: #cbd5e1 transparent;
}

.restaurant-scroll-list::-webkit-scrollbar {
  width: 5px;
}

.restaurant-scroll-list::-webkit-scrollbar-track {
  background: transparent;
}

.restaurant-scroll-list::-webkit-scrollbar-thumb {
  background-color: #cbd5e1;
  border-radius: 999px;
}

.restaurant-scroll-list::-webkit-scrollbar-thumb:hover {
  background-color: #94a3b8;
}

.list-empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px 10px;
  color: #94a3b8;
  gap: 8px;
  font-size: 13px;
}

.restaurant-list-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid transparent;
  cursor: pointer;
  transition: all 0.15s ease;
  background: #ffffff;
}

.restaurant-list-item:hover {
  background: #f8fafc;
  border-color: #e2e8f0;
}

.restaurant-list-item.active {
  background: var(--pri-s);
  border-color: color-mix(in srgb, var(--pri) 25%, transparent);
  box-shadow: var(--sh);
}

.item-avatar-wrap {
  flex-shrink: 0;
  width: 42px;
  height: 42px;
  border-radius: 8px;
  overflow: hidden;
  background: #f1f5f9;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid #e2e8f0;
}

.item-avatar {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.item-avatar-placeholder {
  color: #64748b;
}

.item-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.item-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
}

.item-name {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: #0f172a;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sponsor-tag {
  font-size: 10px;
  font-weight: 700;
  color: #d97706;
  background: #fef3c7;
  padding: 1px 5px;
  border-radius: 4px;
}

.item-address {
  margin: 0;
  font-size: 11px;
  color: #64748b;
  display: flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.item-footer {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 2px;
}

.status-indicator {
  font-size: 10px;
  font-weight: 500;
  padding: 1px 6px;
  border-radius: 10px;
}

.status-indicator.active {
  background: #dcfce7;
  color: #166534;
}

.status-indicator.inactive {
  background: #fee2e2;
  color: #991b1b;
}

.item-rating {
  font-size: 11px;
  font-weight: 600;
  color: #f59e0b;
}

.item-quick-toggle {
  flex-shrink: 0;
}

/* DETAIL COLUMN (RIGHT) */
.detail-column {
  min-width: 0;
  max-width: 100%;
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(280px, 0.9fr);
  gap: 14px;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  align-items: stretch;
}

/* MAP PANEL (RIGHT SIDE OF DETAIL) */
.map-panel {
  position: relative;
  z-index: 1;
  isolation: isolate;
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
}

.map-panel-header {
  padding: 8px 12px;
  background: #f8fafc;
  border-bottom: 1px solid #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: nowrap;
}

.map-title-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  overflow: hidden;
}

.text-primary {
  color: #ef4444;
  flex-shrink: 0;
}

.map-title {
  font-size: 13px;
  font-weight: 600;
  color: #1e293b;
  white-space: nowrap;
}

.coord-badge {
  font-size: 11px;
  font-family: monospace;
  background: #e2e8f0;
  color: #334155;
  padding: 2px 6px;
  border-radius: 4px;
  white-space: nowrap;
}

.map-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.map-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  font-size: 11.5px;
  font-weight: 500;
  border: 1px solid #cbd5e1;
  background: #ffffff;
  color: #334155;
  border-radius: 6px;
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.15s;
}

.map-btn:hover {
  background: #f1f5f9;
  border-color: #94a3b8;
}

.leaflet-map-box {
  width: 100%;
  flex: 1;
  min-height: 220px;
  background: #e2e8f0;
}

.map-hint {
  padding: 8px 12px;
  font-size: 11.5px;
  line-height: 1.4;
  color: #475569;
  background: #f8fafc;
  border-top: 1px solid #f1f5f9;
  flex-shrink: 0;
}

/* FORM PANEL (LEFT SIDE OF DETAIL - HEADER & SAVE BAR PINNED) */
.form-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
  min-width: 0;
}

.restaurant-form {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.restaurant-form-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 14px 18px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  scrollbar-width: thin;
  scrollbar-color: #cbd5e1 transparent;
}

.restaurant-form-body::-webkit-scrollbar {
  width: 5px;
}

.restaurant-form-body::-webkit-scrollbar-track {
  background: transparent;
}

.restaurant-form-body::-webkit-scrollbar-thumb {
  background-color: #cbd5e1;
  border-radius: 999px;
}

.restaurant-form-body::-webkit-scrollbar-thumb:hover {
  background-color: #94a3b8;
}

.form-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 18px;
  border-bottom: 1px solid #f1f5f9;
  flex-shrink: 0;
  background: #ffffff;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.form-panel-title {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: #0f172a;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.form-row {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.flex-1 {
  flex: 1 1 130px;
  min-width: 0;
}

.flex-2 {
  flex: 2 1 200px;
  min-width: 0;
}

.license-group {
  flex-basis: 100%;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-label {
  font-size: 13px;
  font-weight: 600;
  color: #334155;
  display: flex;
  align-items: center;
  gap: 6px;
}

.label-badge {
  font-size: 10px;
  font-weight: 600;
  background: #fef3c7;
  color: #b45309;
  padding: 1px 6px;
  border-radius: 4px;
}

.form-input {
  width: 100%;
  padding: 8px 12px;
  font-size: 13px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  outline: none;
  background: #ffffff;
  color: #0f172a;
  transition: border-color 0.15s;
}

.form-input:focus {
  border-color: var(--pri);
  box-shadow: 0 0 0 2px var(--pri-s);
}

.desc-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.desc-char-count {
  font-size: 11px;
  color: #94a3b8;
  font-variant-numeric: tabular-nums;
}

.form-textarea {
  font-family: inherit;
  min-height: 96px;
  padding: 10px 12px;
  line-height: 1.55;
  border-radius: 8px;
  background: #f8fafc;
  resize: none;
  box-sizing: border-box;
  transition: border-color 0.15s, background-color 0.15s, box-shadow 0.15s;
}

.form-textarea:focus {
  background: #ffffff;
}

.form-textarea::placeholder {
  color: #94a3b8;
}

.input-with-button {
  display: flex;
  gap: 8px;
}

.time-range-group {
  display: flex;
  align-items: center;
  gap: 6px;
}

.time-input {
  padding: 6px 8px;
}

.time-sep {
  color: #94a3b8;
  font-weight: bold;
}

.form-options-row {
  display: flex;
  gap: 24px;
  padding: 8px 0;
  flex-wrap: wrap;
}

.checkbox-label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 500;
  color: #334155;
  cursor: pointer;
}

.form-actions-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 18px;
  border-top: 1px solid #f1f5f9;
  background: #fafafa;
  flex-shrink: 0;
  gap: 12px;
  flex-wrap: wrap;
}

.actions-right {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-left: auto;
}

.btn-danger {
  background: #ef4444;
  color: #ffffff;
  border-color: #ef4444;
}

.btn-danger.btn-outline {
  background: transparent;
  color: #dc2626;
  border-color: #fca5a5;
}

.btn-danger.btn-outline:hover {
  background: #fef2f2;
}

.dirty-summary-bar {
  padding: 7px 18px;
  margin-top: 0;
  border-radius: 0;
  border-left: none;
  border-right: none;
  border-bottom: none;
  flex-shrink: 0;
}

.master-pagination {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 12px;
  border-top: 1px solid var(--line, #e2e8f0);
  background: var(--bg, #fafaf8);
  font-size: 12px;
  color: var(--mut, #64748b);
  flex-shrink: 0;
}

.pg-summary {
  font-variant-numeric: tabular-nums;
}

.pg-btns {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.pg-text {
  font-variant-numeric: tabular-nums;
  font-weight: 600;
  color: var(--ink, #111816);
}

.pg-btn {
  width: 26px;
  height: 26px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  border: 1px solid var(--line, #e2e8f0);
  background: var(--card, #ffffff);
  color: var(--ink, #111816);
  cursor: pointer;
  font-size: 14px;
  line-height: 1;
}

.pg-btn:hover:not(:disabled) {
  border-color: var(--pri);
}

.pg-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

@media (max-width: 1200px) {
  .detail-column {
    grid-template-columns: minmax(0, 1fr);
    height: auto;
    overflow: visible;
  }
  .map-panel {
    order: -1;
    height: 280px;
  }
  .form-panel {
    height: auto;
    overflow: visible;
  }
  .restaurant-form {
    height: auto;
    overflow: visible;
  }
  .restaurant-form-body {
    overflow: visible;
  }
}

@media (max-width: 1024px) {
  .restaurants-management-view {
    height: auto;
    max-height: none;
    overflow: visible;
  }
  .master-detail-container {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto;
    height: auto;
    overflow: visible;
  }
  .master-column {
    height: 360px;
  }
  .detail-column {
    height: auto;
    overflow: visible;
  }
  .map-panel {
    position: relative;
    z-index: 1;
  }
  .form-panel {
    overflow: visible;
    height: auto;
  }
}
</style>
