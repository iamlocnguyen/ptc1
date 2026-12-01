<script setup lang="ts">
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue';
import type { Restaurant } from '../../types';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import { normalizeText } from '../../utils/text';
import PageHeader from '../common/PageHeader.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import ImageUploadInput from '../common/ImageUploadInput.vue';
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
} from 'lucide-vue-next';

const props = withDefaults(
  defineProps<{
    restaurants: Restaurant[];
    loading: boolean;
    error?: string | null;
  }>(),
  {
    error: null,
  }
);

const emit = defineEmits<{
  (e: 'selectRestaurantMenu', restaurantId: number): void;
  (e: 'restaurantCreated', restaurant: Restaurant): void;
  (e: 'restaurantUpdated', restaurant: Restaurant): void;
  (e: 'restaurantDeleted', restaurantId: number): void;
  (e: 'refresh'): void;
}>();

const { showToast } = useToast();

const failedImageMap = ref<Record<number, boolean>>({});

// --- MASTER LIST STATE (SEARCH & FILTER) ---
const searchQuery = ref('');
const statusFilter = ref<'all' | 'on' | 'off'>('all');
const selectedRestaurantId = ref<number | null>(null);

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
const formLicenses = ref('');
const formSaving = ref(false);
const isGeocoding = ref(false);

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

  const initialLat = formLat.value || HVNN_CENTER.lat;
  const initialLon = formLon.value || HVNN_CENTER.lng;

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
  const lat = Number(newLat);
  const lon = Number(newLon);
  if (!isNaN(lat) && !isNaN(lon) && lat >= -90 && lat <= 90 && lon >= -180 && lon <= 180) {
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
const showDiscardConfirm = ref(false);
let pendingDiscardAction: (() => void) | null = null;

function currentFormState(): string {
  return JSON.stringify([
    mode.value,
    selectedRestaurantId.value,
    formName.value,
    formAddress.value,
    formPhone.value,
    formDesc.value,
    formImageUrl.value,
    Boolean(pendingImageFile.value),
    formOpenTime.value,
    formCloseTime.value,
    Number(formLat.value),
    Number(formLon.value),
    formIsActive.value,
    formIsSponsor.value,
    formRating.value ?? null,
    formAdminRating.value ?? null,
    formLicenses.value,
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
  formLicenses.value = (r.service_licenses || [])
    .map((l: any) => (typeof l === 'string' ? l : l.name || String(l)))
    .join(', ');
  formSnapshot.value = currentFormState();

  updateMarkerPosition(r.latitude, r.longitude, pan);
}

function requestSelectRestaurant(r: Restaurant) {
  if (mode.value === 'edit' && selectedRestaurantId.value === r.id) return;
  runWithDiscardConfirm(() => selectRestaurant(r));
}

function switchToCreateMode() {
  mode.value = 'create';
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
  formLicenses.value = '';
  formSnapshot.value = currentFormState();

  updateMarkerPosition(HVNN_CENTER.lat, HVNN_CENTER.lng, true);
  showToast('Đang ở chế độ Thêm quán mới. Hãy click bản đồ để chọn tọa độ!');
}

function requestSwitchToCreateMode() {
  if (mode.value === 'create') return;
  runWithDiscardConfirm(switchToCreateMode);
}

function cancelForm() {
  runWithDiscardConfirm(() => {
    if (mode.value === 'create') {
      if (props.restaurants.length > 0) {
        selectRestaurant(props.restaurants[0]);
      } else {
        switchToCreateMode();
      }
    } else if (currentSelectedRestaurant.value) {
      selectRestaurant(currentSelectedRestaurant.value);
    }
  });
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

// --- GEOCODE SEARCH ---
async function handleGeocodeAddress() {
  if (!formAddress.value.trim()) {
    showToast('Vui lòng nhập địa chỉ trước khi tìm tọa độ');
    return;
  }
  isGeocoding.value = true;
  try {
    const places = await api.searchMap(formAddress.value.trim(), 1);
    if (places && places.length > 0) {
      const lat = Number(places[0].latitude.toFixed(6));
      const lon = Number(places[0].longitude.toFixed(6));
      formLat.value = lat;
      formLon.value = lon;
      updateMarkerPosition(lat, lon, true);
      showToast(`Đã tìm thấy tọa độ: (${lat}, ${lon})`);
    } else {
      showToast('Không tìm thấy tọa độ cho địa chỉ này, bạn có thể click trực tiếp trên bản đồ');
    }
  } catch (err: any) {
    showToast(err.message || 'Lỗi khi tra cứu tọa độ từ bản đồ');
  } finally {
    isGeocoding.value = false;
  }
}

// --- SUBMIT SAVE (CREATE OR EDIT) ---
function handleUploadedRestaurant(updated: Restaurant) {
  delete failedImageMap.value[updated.id];
  formImageUrl.value = updated.image_url || '';
  emit('restaurantUpdated', updated);
}

async function handleSubmitForm() {
  if (!formName.value.trim() || !formAddress.value.trim()) {
    showToast('Vui lòng nhập tên quán và địa chỉ');
    return;
  }
  const cleanPhone = formPhone.value.trim();
  if (cleanPhone) {
    const rawDigits = cleanPhone.replace(/[-. ]/g, '');
    const phoneRegex = /^(0|\+84)[0-9]{9,10}$/;
    if (!phoneRegex.test(rawDigits)) {
      showToast('Số điện thoại không hợp lệ (phải từ 10-11 chữ số)');
      return;
    }
  }
  const latNum = Number(formLat.value);
  const lonNum = Number(formLon.value);
  if (isNaN(latNum) || latNum < -90 || latNum > 90 || isNaN(lonNum) || lonNum < -180 || lonNum > 180) {
    showToast('Toạ độ (vĩ độ / kinh độ) không hợp lệ');
    return;
  }

  if (formRating.value !== undefined && formRating.value !== null && String(formRating.value).trim() !== '') {
    const rNum = Number(formRating.value);
    if (isNaN(rNum) || rNum < 0 || rNum > 5) {
      showToast('Điểm đánh giá phải từ 0.0 đến 5.0 sao');
      return;
    }
  }

  if (formAdminRating.value !== undefined && formAdminRating.value !== null && String(formAdminRating.value).trim() !== '') {
    const arNum = Number(formAdminRating.value);
    if (isNaN(arNum) || arNum < 0 || arNum > 5) {
      showToast('Điểm Admin thẩm định phải từ 0.0 đến 5.0 sao');
      return;
    }
  }

  formSaving.value = true;
  try {
    const trimmedImageUrl = formImageUrl.value.trim();
    const effectiveImageUrl = trimmedImageUrl.startsWith('blob:') ? '' : trimmedImageUrl;
    const basePayload = {
      name: formName.value.trim(),
      address: formAddress.value.trim(),
      phone: formPhone.value.trim() || undefined,
      description: formDesc.value.trim() || undefined,
      open_time: formOpenTime.value || null,
      close_time: formCloseTime.value || null,
      latitude: latNum,
      longitude: lonNum,
      is_sponsor: formIsSponsor.value,
      rating:
        formRating.value !== undefined && formRating.value !== null && !isNaN(Number(formRating.value))
          ? Number(formRating.value)
          : undefined,
      admin_rating:
        formAdminRating.value !== undefined &&
        formAdminRating.value !== null &&
        !isNaN(Number(formAdminRating.value))
          ? Number(formAdminRating.value)
          : undefined,
      service_licenses: formLicenses.value
        .split(',')
        .map((s) => s.trim())
        .filter((s) => s.length > 0),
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
          showToast(`Đã thêm quán mới "${finalRestaurant.name}" và tải ảnh cửa hàng thành công!`);
        } catch (uploadErr: any) {
          showToast(
            `Đã tạo quán "${created.name}", nhưng chưa tải được ảnh: ${uploadErr?.message || 'Lỗi tải ảnh'}`
          );
        }
      } else {
        showToast(`Đã thêm quán mới "${created.name}" thành công!`);
      }
      delete failedImageMap.value[finalRestaurant.id];
      emit('restaurantCreated', finalRestaurant);
      selectRestaurant(finalRestaurant);
    } else {
      if (!selectedRestaurantId.value) return;
      const updated = await api.updateRestaurantAsAdmin(selectedRestaurantId.value, {
        ...basePayload,
        image_url: effectiveImageUrl || null,
        is_active: formIsActive.value,
      });
      delete failedImageMap.value[updated.id];
      emit('restaurantUpdated', updated);
      showToast(`Đã lưu thay đổi cho quán "${updated.name}"!`);
      selectRestaurant(updated);
    }
  } catch (err: any) {
    showToast(err.message || 'Lỗi khi lưu thông tin quán ăn');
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
    } else {
      switchToCreateMode();
    }
  } catch (err: any) {
    showToast(err.message || 'Không thể xóa cơ sở quán ăn');
  } finally {
    deleteLoading.value = false;
  }
}
</script>

<template>
  <div class="restaurants-management-view">
    <PageHeader
      title="Quản lý Cơ sở Quán ăn &amp; Toạ độ"
      subtitle="Chọn quán ở cột trái để sửa, hoặc bấm 'Thêm quán mới'. Click bản đồ để chọn vị trí chính xác."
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
          @click="requestSwitchToCreateMode"
        >
          <Plus class="btn-icon" />
          <span>Thêm quán mới</span>
        </button>
      </template>
    </PageHeader>

    <!-- MASTER - DETAIL LAYOUT -->
    <div class="master-detail-container">
      <!-- CỘT TRÁI: MASTER LIST QUÁN ĂN -->
      <aside class="master-column">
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

          <div class="filter-row">
            <select v-model="statusFilter" class="filter-select">
              <option value="all">Tất cả trạng thái ({{ props.restaurants.length }})</option>
              <option value="on">Đang hoạt động</option>
              <option value="off">Tạm dừng</option>
            </select>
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
            v-for="r in filteredRestaurants"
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
                <span v-if="r.rating" class="item-rating">★ {{ r.rating.toFixed(1) }}</span>
              </div>
            </div>
          </div>
        </div>
      </aside>

      <!-- CỘT PHẢI: DETAIL PANE (MAP Ở TRÊN, FORM Ở DƯỚI) -->
      <main class="detail-column">
        <!-- TOP: LEAFLET MAP PANEL -->
        <div class="map-panel">
          <div class="map-panel-header">
            <div class="map-title-wrap">
              <MapPin :size="15" class="text-primary" />
              <span class="map-title">Bản đồ toạ độ</span>
              <span class="coord-badge">
                {{ formLat.toFixed(5) }}, {{ formLon.toFixed(5) }}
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
                <span>{{ currentTileSource === 'google' ? 'Google Maps' : 'OSM' }}</span>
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
              <b>Hướng dẫn:</b> Nhập địa chỉ bên dưới rồi bấm <b>Tìm toạ độ</b> (hoặc click trực tiếp lên bản đồ), sau đó điền thông tin quán và lưu.
            </template>
            <template v-else>
              Click lên bản đồ hoặc kéo ghim để cập nhật toạ độ cho quán đang chọn.
            </template>
          </div>
        </div>

        <!-- BOTTOM: RESTAURANT FORM PANEL -->
        <div class="form-panel">
          <div class="form-panel-header">
            <div class="header-left" style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
              <h3 class="form-panel-title">
                {{ mode === 'create' ? 'Thêm quán mới' : `Chỉnh sửa: ${formName || 'Quán ăn'}` }}
              </h3>
              <span
                style="font-size: 11px; font-weight: 600; padding: 2px 8px; border-radius: 999px;"
                :style="mode === 'create' ? 'background: var(--pri-s); color: var(--pri);' : 'background: var(--bg); color: var(--mut); border: 1px solid var(--line);'"
              >
                {{ mode === 'create' ? 'Tạo mới' : 'Đang chỉnh sửa' }}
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

          <form class="restaurant-form" @submit.prevent="handleSubmitForm">
            <!-- Row 1: Tên quán -->
            <div class="form-row">
              <div class="form-group flex-2">
                <label class="form-label">Tên quán *</label>
                <input
                  v-model="formName"
                  type="text"
                  class="form-input"
                  placeholder="Ví dụ: Bún Bò Huế Ngự Uyển..."
                  required
                />
              </div>

              <div class="form-group flex-1">
                <label class="form-label">Số điện thoại</label>
                <input
                  v-model="formPhone"
                  type="tel"
                  class="form-input"
                  placeholder="0988776655"
                />
              </div>
            </div>

            <!-- Row 2: Địa chỉ + Button tra cứu tọa độ -->
            <div class="form-group">
              <label class="form-label">Địa chỉ *</label>
              <div class="input-with-button">
                <input
                  v-model="formAddress"
                  type="text"
                  class="form-input"
                  placeholder="Số nhà, tên đường, khu vực..."
                  required
                />
                <button
                  type="button"
                  class="btn btn-outline"
                  :disabled="isGeocoding"
                  @click="handleGeocodeAddress"
                >
                  <Search :size="14" />
                  <span>{{ isGeocoding ? 'Đang dò...' : 'Tìm toạ độ' }}</span>
                </button>
              </div>
            </div>

            <!-- Row 3: Kinh độ - Vĩ độ -->
            <div class="form-row">
              <div class="form-group flex-1">
                <label class="form-label">Vĩ độ *</label>
                <input
                  v-model.number="formLat"
                  type="number"
                  step="any"
                  class="form-input"
                  required
                />
              </div>

              <div class="form-group flex-1">
                <label class="form-label">Kinh độ *</label>
                <input
                  v-model.number="formLon"
                  type="number"
                  step="any"
                  class="form-input"
                  required
                />
              </div>

              <div class="form-group flex-1">
                <label class="form-label">Giờ mở cửa</label>
                <div class="time-range-group">
                  <input v-model="formOpenTime" type="time" class="form-input time-input" />
                  <span class="time-sep">–</span>
                  <input v-model="formCloseTime" type="time" class="form-input time-input" />
                </div>
              </div>
            </div>

            <!-- Row 4: Ảnh đại diện -->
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

            <!-- Row 5: Đánh giá & Giấy phép -->
            <div class="form-row">
              <div class="form-group flex-1">
                <label class="form-label">Đánh giá khách</label>
                <input
                  v-model.number="formRating"
                  type="number"
                  step="0.1"
                  min="0"
                  max="5"
                  class="form-input"
                  placeholder="4.5"
                />
              </div>

              <div class="form-group flex-1">
                <label class="form-label">Admin đánh giá</label>
                <input
                  v-model.number="formAdminRating"
                  type="number"
                  step="0.1"
                  min="0"
                  max="5"
                  class="form-input"
                  placeholder="5.0"
                />
              </div>

              <div class="form-group flex-2">
                <label class="form-label">Giấy phép kinh doanh</label>
                <input
                  v-model="formLicenses"
                  type="text"
                  class="form-input"
                  placeholder="ATTP, PCCC, GPKD..."
                />
              </div>
            </div>

            <!-- Row 6: Tùy chọn cờ Sponsor & Trạng thái -->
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

            <!-- Row 7: Mô tả -->
            <div class="form-group">
              <label class="form-label">Mô tả quán</label>
              <textarea
                v-model="formDesc"
                rows="2"
                class="form-input"
                placeholder="Món đặc sắc, không gian, ghi chú..."
              ></textarea>
            </div>

            <!-- Action buttons -->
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

/* MASTER - DETAIL LAYOUT */
.master-detail-container {
  display: grid;
  grid-template-columns: 290px minmax(0, 1fr);
  gap: 16px;
  flex: 1;
  min-height: 0;
  width: 100%;
  box-sizing: border-box;
  overflow: hidden;
  align-items: stretch;
}

@media (max-width: 1024px) {
  .restaurants-management-view {
    height: auto;
    max-height: none;
    overflow: visible;
  }
  .master-detail-container {
    grid-template-columns: 1fr;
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
    position: sticky;
    top: 10px;
    z-index: 20;
  }
  .form-panel {
    overflow: visible;
    height: auto;
  }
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
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: 100%;
  min-height: 0;
  overflow: hidden;
}

/* TOP: MAP PANEL (CỐ ĐỊNH Ở ĐỈNH CỘT PHẢI - KHÔNG BAO GIỜ TRÔI) */
.map-panel {
  flex-shrink: 0;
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
  height: 200px;
  background: #e2e8f0;
}

.map-hint {
  padding: 6px 12px;
  font-size: 11.5px;
  color: #475569;
  background: #f8fafc;
  border-top: 1px solid #f1f5f9;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* BOTTOM: FORM PANEL (CUỘN RIÊNG BÊN DƯỚI BẢN ĐỒ) */
.form-panel {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 16px 20px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
  min-width: 0;
  scrollbar-width: thin;
  scrollbar-color: #cbd5e1 transparent;
}

.form-panel::-webkit-scrollbar {
  width: 5px;
}

.form-panel::-webkit-scrollbar-track {
  background: transparent;
}

.form-panel::-webkit-scrollbar-thumb {
  background-color: #cbd5e1;
  border-radius: 999px;
}

.form-panel::-webkit-scrollbar-thumb:hover {
  background-color: #94a3b8;
}

.form-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 12px;
  border-bottom: 1px solid #f1f5f9;
  margin-bottom: 14px;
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

.restaurant-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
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
  padding-top: 16px;
  border-top: 1px solid #f1f5f9;
  margin-top: 6px;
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
</style>
