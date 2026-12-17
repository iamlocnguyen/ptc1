import type {
  Restaurant,
  GeocodePlace,
  NominatimRawPlace,
  AdminReviewsResponse,
  UserProfile,
  UserProfileUpdatePayload,
  RestaurantReportsAdminResponse,
  RestaurantReportsStats,
} from "../types";

import { defaultHttpClient, createHttpClient, extractApiErrorDetail } from "./api/http";
import type { HttpClient, HttpClientConfig } from "./api/http";
import {
  createAuthApi,
  createAdminStatsApi,
  createAdminUsersApi,
} from "./api/domains";
import type { AuthApiPort, AdminStatsApiPort, AdminUsersApiPort } from "./api/domains";

export { createHttpClient, defaultHttpClient, extractApiErrorDetail };
export { createAuthApi, createAdminStatsApi, createAdminUsersApi };
export type { HttpClient, HttpClientConfig, AuthApiPort, AdminStatsApiPort, AdminUsersApiPort };

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  return defaultHttpClient.request<T>(path, options);
}

const authApi = createAuthApi(defaultHttpClient);
const adminStatsApi = createAdminStatsApi(defaultHttpClient);
const adminUsersApi = createAdminUsersApi(defaultHttpClient);

export const api = {
  // --- AUTH ---

  loginAdmin: authApi.loginAdmin,
  logoutSession: authApi.logoutSession,
  getSessionMe: authApi.getSessionMe,
  // --- ADMIN OPERATIONS ---

  getAdminStats: adminStatsApi.getAdminStats,
  getBehaviorStats: adminStatsApi.getBehaviorStats,
  getAdminUsers: adminUsersApi.getAdminUsers,
  updateUserStatus: adminUsersApi.updateUserStatus,
  deleteUserAsAdmin: adminUsersApi.deleteUserAsAdmin,
  getAdminReviews: (params?: { skip?: number; limit?: number; search?: string; rating?: number }) => {
    const q = new URLSearchParams();
    if (params?.skip != null) q.append("skip", String(params.skip));
    if (params?.limit != null) q.append("limit", String(params.limit));
    if (params?.search) q.append("search", params.search);
    if (params?.rating != null) q.append("rating", String(params.rating));
    const qs = q.toString();
    return request<AdminReviewsResponse>(`/admin/reviews${qs ? `?${qs}` : ""}`);
  },
  deleteAdminReview: (reviewId: number) =>
    request<{ message: string; restaurant_id: number; average_rating?: number; reviews_count: number }>(
      `/admin/reviews/${reviewId}`,
      { method: "DELETE" },
    ),
  getUserProfile: (userId: number) =>
    request<UserProfile>(`/users/${userId}/profile`),
  updateUserProfile: (userId: number, data: UserProfileUpdatePayload) =>
    request<UserProfile>(`/users/${userId}/profile`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  createRestaurantAsAdmin: (data: Partial<Restaurant>) =>
    request<Restaurant>("/admin/restaurants", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateRestaurantAsAdmin: (restaurantId: number, data: Partial<Restaurant>) =>
    request<Restaurant>(`/admin/restaurants/${restaurantId}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  getAdminRestaurants: (skip = 0, limit?: number, activeOnly = false) => {
    const qs = limit ? `&limit=${limit}` : "";

    return request<Restaurant[]>(
      `/admin/restaurants?skip=${skip}${qs}&active_only=${activeOnly}`,
    );
  },
  deleteRestaurant: (restaurantId: number) =>
    request<{ message: string; restaurant_id?: number }>(
      `/admin/restaurants/${restaurantId}`,
      {
        method: "DELETE",
      },
    ),
  // --- MAP (OPENSTREETMAP NOMINATIM) ---

  searchMap: async (query: string, limit = 5, signal?: AbortSignal): Promise<GeocodePlace[]> => {
    const res = await request<{ places: NominatimRawPlace[] }>(
      `/map/search?q=${encodeURIComponent(query)}&limit=${limit}`,
      { signal },
    );

    return res.places.map((p): GeocodePlace => ({
      place_id: p.place_id || p.osm_id || Math.random(),
      display_name: p.display_name || p.address || query,
      latitude: Number(p.latitude ?? p.lat),
      longitude: Number(p.longitude ?? p.lon),
      type: p.type,
      importance: p.importance,
    }));
  },
  // --- CATEGORIES ---

  getAllCategories: (isActiveOnly = false) =>
    request<import("../types").Category[]>(
      `/categories?is_active_only=${isActiveOnly}`,
    ),
  getRestaurantCategories: (restaurantId: number, isActiveOnly = false) =>
    request<import("../types").Category[]>(
      `/restaurants/${restaurantId}/categories?is_active_only=${isActiveOnly}`,
    ),
  createGlobalCategory: (data: {
    name: string;
    description?: string;
    display_order?: number;
    is_active?: boolean;
  }) =>
    request<import("../types").Category>(`/categories`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateCategory: (
    categoryId: number,
    data: {
      name?: string;
      description?: string | null;
      display_order?: number;
      is_active?: boolean;
    },
  ) =>
    request<import("../types").Category>(`/categories/${categoryId}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  deleteCategory: (categoryId: number) =>
    request<{ message: string }>(`/categories/${categoryId}`, {
      method: "DELETE",
    }),
  // --- DISHES ---

  getRestaurantDishes: (
    restaurantId: number,
    params?: {
      category_id?: number;

      category?: string;

      meal_type?: string;

      spicy_level?: number;

      dietary_tag?: string;

      allergen?: string;

      ingredient?: string;

      available_only?: boolean;
    },
  ) => {
    const query = new URLSearchParams();

    query.append("available_only", String(params?.available_only ?? false));

    if (params?.category_id != null)
      query.append("category_id", String(params.category_id));

    if (params?.category) query.append("category", params.category);

    if (params?.meal_type) query.append("meal_type", params.meal_type);

    if (params?.spicy_level != null)
      query.append("spicy_level", String(params.spicy_level));

    if (params?.dietary_tag) query.append("dietary_tag", params.dietary_tag);

    if (params?.allergen) query.append("allergen", params.allergen);

    if (params?.ingredient) query.append("ingredient", params.ingredient);

    const qs = query.toString() ? `?${query.toString()}` : "";

    return request<import("../types").Dish[]>(
      `/restaurants/${restaurantId}/dishes${qs}`,
    );
  },
  createDish: (restaurantId: number, data: Partial<import("../types").Dish>) =>
    request<import("../types").Dish>(`/restaurants/${restaurantId}/dishes`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateDish: (dishId: number, data: Partial<import("../types").Dish>) =>
    request<import("../types").Dish>(`/dishes/${dishId}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  deleteDish: (dishId: number) =>
    request<{ message: string }>(`/dishes/${dishId}`, {
      method: "DELETE",
    }),
  getDishTags: () =>
    request<import("../types").DishTagsResponse>(`/dishes/tags`),

  uploadImage: async (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return request<{
      url: string;
      filename: string;
      size: number;
      storage: string;
      public_id?: string;
    }>("/admin/upload-image", {
      method: "POST",
      body: formData,
    });
  },
  uploadRestaurantImage: async (restaurantId: number, file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return request<import("../types").Restaurant>(
      `/admin/restaurants/${restaurantId}/image`,
      {
        method: "POST",
        body: formData,
      },
    );
  },
  // --- FAVOURITES ---

  getUserFavourites: (userId: number) =>
    request<import("../types").FavouriteDish[]>(`/users/${userId}/favourites`),
  getUserFavouriteRestaurants: (userId: number) =>
    request<import("../types").FavouriteRestaurant[]>(`/users/${userId}/favourite-restaurants`),
  // --- WEATHER & WEATHER-CATEGORY RULES ---

  getWeatherLabels: () =>
    request<import("../types").WeatherLabelSummary[]>("/weather/labels"),
  linkLabelCategory: (label: number, categoryId: number) =>
    request<number[]>(`/weather/labels/${label}/categories/${categoryId}`, {
      method: "POST",
    }),
  unlinkLabelCategory: (label: number, categoryId: number) =>
    request<number[]>(`/weather/labels/${label}/categories/${categoryId}`, {
      method: "DELETE",
    }),
  getWeathersPaged: (params?: {
    active_only?: boolean;
    season?: string;
    label?: number;
    hour?: number;
    search?: string;
    limit?: number;
    offset?: number;
  }) => {
    const query = new URLSearchParams();
    if (params?.active_only !== undefined) query.append("active_only", String(params.active_only));
    if (params?.season) query.append("season", params.season);
    if (params?.label !== undefined) query.append("label", String(params.label));
    if (params?.hour !== undefined) query.append("hour", String(params.hour));
    if (params?.search) query.append("search", params.search);
    if (params?.limit !== undefined) query.append("limit", String(params.limit));
    if (params?.offset !== undefined) query.append("offset", String(params.offset));
    return request<import("../types").WeatherPagedResponse>(`/weather/paged?${query.toString()}`);
  },
  updateWeather: (
    weatherId: number,
    data: Partial<import("../types").Weather>,
  ) =>
    request<import("../types").Weather>(`/weather/${weatherId}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  deleteWeather: (weatherId: number) =>
    request<{ message: string }>(`/weather/${weatherId}`, {
      method: "DELETE",
    }),

  // --- CONTEXT RULES (CARS) ---
  getContextRules: (activeOnly?: boolean) =>
    request<import("../types").ContextRule[]>(
      activeOnly !== undefined ? `/context-rules?active_only=${activeOnly}` : "/context-rules"
    ),
  createContextRule: (data: Partial<import("../types").ContextRule>) =>
    request<import("../types").ContextRule>("/context-rules", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateContextRule: (ruleId: number, data: Partial<import("../types").ContextRule>) =>
    request<import("../types").ContextRule>(`/context-rules/${ruleId}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  deleteContextRule: (ruleId: number) =>
    request<{ message: string }>(`/context-rules/${ruleId}`, {
      method: "DELETE",
    }),
  getMealTypes: (activeOnly: boolean = true) =>
    request<Array<{ id: number; code: string; name: string }>>(`/meal-types?active_only=${activeOnly}`),

  // --- ALGORITHM CONFIG (CARS WEIGHTS & THRESHOLDS) ---
  getAlgorithmConfig: () =>
    request<import("../types").AlgorithmConfig>("/admin/algorithm-config"),
  updateAlgorithmConfig: (
    data: Omit<
      import("../types").AlgorithmConfig,
      "config_key" | "updated_at" | "allergen_rules" | "tag_keyword_rules"
    > &
      Partial<
        Pick<
          import("../types").AlgorithmConfig,
          "allergen_rules" | "tag_keyword_rules"
        >
      >,
  ) =>
    request<import("../types").AlgorithmConfig>("/admin/algorithm-config", {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  resetAlgorithmConfig: () =>
    request<import("../types").AlgorithmConfig>("/admin/algorithm-config/reset", {
      method: "POST",
    }),
  // --- INGREDIENTS ---
  getIngredients: (params?: {
    skip?: number;
    limit?: number;
    search?: string;
    group_id?: number;
    allergen_group?: string;
    is_active_only?: boolean;
  }) => {
    const query = new URLSearchParams();
    if (params?.skip != null) query.append("skip", String(params.skip));
    if (params?.limit != null) query.append("limit", String(params.limit));
    if (params?.search) query.append("search", params.search);
    if (params?.group_id != null)
      query.append("group_id", String(params.group_id));
    if (params?.allergen_group)
      query.append("allergen_group", params.allergen_group);
    if (params?.is_active_only != null)
      query.append("is_active_only", String(params.is_active_only));
    return request<import("../types").IngredientListResponse>(
      `/ingredients?${query.toString()}`,
    );
  },
  getIngredientDetail: (id: number) =>
    request<import("../types").IngredientDetail>(`/ingredients/${id}`),
  getAllergenOptions: () => request<string[]>("/ingredients/allergens?canonical_only=true"),
  createIngredient: (data: {
    name: string;
    description?: string;
    group_id?: number | null;
    allergen_group?: string;
    weather_season_id?: number | null;
    is_active?: boolean;
  }) =>
    request<import("../types").Ingredient>("/ingredients", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateIngredient: (
    id: number,
    data: {
      name?: string;
      description?: string | null;
      group_id?: number | null;
      allergen_group?: string | null;
      weather_season_id?: number | null;
      is_active?: boolean;
    },
  ) =>
    request<import("../types").Ingredient>(`/ingredients/${id}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  deleteIngredient: (id: number, force: boolean = false) =>
    request<{ message: string }>(`/ingredients/${id}?force=${force}`, {
      method: "DELETE",
    }),
  // --- INGREDIENT GROUPS ---
  getIngredientGroups: (params?: { is_active_only?: boolean }) => {
    const query = new URLSearchParams();
    if (params?.is_active_only != null)
      query.append("is_active_only", String(params.is_active_only));
    return request<import("../types").IngredientGroup[]>(
      `/ingredient-groups?${query.toString()}`,
    );
  },
  createIngredientGroup: (data: {
    name: string;
    description?: string;
    display_order?: number;
    is_active?: boolean;
  }) =>
    request<import("../types").IngredientGroup>("/ingredient-groups", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateIngredientGroup: (
    id: number,
    data: {
      name?: string;
      description?: string | null;
      display_order?: number;
      is_active?: boolean;
    },
  ) =>
    request<import("../types").IngredientGroup>(`/ingredient-groups/${id}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  deleteIngredientGroup: (id: number, force: boolean = false) =>
    request<{ message: string }>(`/ingredient-groups/${id}?force=${force}`, {
      method: "DELETE",
    }),

  // --- RESTAURANT CLOSURE REPORTS ---
  getRestaurantReports: (
    status: string = "PENDING",
    highlightedOnly: boolean = false,
    skip: number = 0,
    limit: number = 50,
  ) => {
    const qs = new URLSearchParams();
    if (status) qs.set("status", status);
    if (highlightedOnly) qs.set("highlighted_only", "true");
    if (skip) qs.set("skip", skip.toString());
    if (limit) qs.set("limit", limit.toString());
    return request<RestaurantReportsAdminResponse>(
      `/admin/restaurant-reports?${qs.toString()}`,
    );
  },
  getRestaurantReportsStats: () =>
    request<RestaurantReportsStats>("/admin/restaurant-reports/stats"),
  resolveRestaurantReports: (
    restaurantId: number,
    action: "APPROVE" | "RESOLVE_KEEP" | "REJECT",
  ) =>
    request<{
      success: boolean;
      message: string;
      restaurant_id: number;
      is_active: boolean;
    }>(`/admin/restaurant-reports/${restaurantId}/resolve`, {
      method: "POST",
      body: JSON.stringify({ action }),
    }),
  deleteRestaurantReportHistory: (restaurantId?: number) => {
    const url = restaurantId
      ? `/admin/restaurant-reports/${restaurantId}/history`
      : `/admin/restaurant-reports/history`;
    return request<{
      success: boolean;
      message: string;
      deleted_count: number;
      restaurant_id?: number;
    }>(url, {
      method: "DELETE",
    });
  },

  // --- NOTIFICATIONS (GLOBAL) ---
  getNotifications: (isActiveOnly: boolean = false, skip: number = 0, limit: number = 100) =>
    request<import("../types").NotificationItem[]>(
      `/notifications?is_active_only=${isActiveOnly}&skip=${skip}&limit=${limit}`,
    ),
  createNotification: (data: { title: string; message: string; is_active?: boolean }) =>
    request<import("../types").NotificationItem>("/notifications", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateNotification: (
    notificationId: number,
    data: { title?: string; message?: string; is_active?: boolean },
  ) =>
    request<import("../types").NotificationItem>(`/notifications/${notificationId}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  deleteNotification: (notificationId: number) =>
    request<{ message: string; id: number }>(`/notifications/${notificationId}`, {
      method: "DELETE",
    }),

  // --- ADMIN TAGS (ĐỘNG) ---
  getAdminTags: () => request<import("../types").AdminTagItem[]>("/admin/tags"),
  createAdminTag: (data: { name: string; keywords: string[] }) =>
    request<import("../types").AdminTagItem>("/admin/tags", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateAdminTag: (data: { old_name: string; new_name: string; keywords: string[] }) =>
    request<import("../types").AdminTagActionResponse>("/admin/tags", {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  deleteAdminTag: (name: string) =>
    request<import("../types").AdminTagActionResponse>(
      `/admin/tags?name=${encodeURIComponent(name)}`,
      { method: "DELETE" },
    ),

  // --- DANH MỤC NHÃN CHỨNG NHẬN / GIẤY PHÉP QUÁN ĂN (ATTP, PCCC...) ---
  getServiceLicenses: (includeInactive = true) =>
    request<import("../types").ServiceLicenseType[]>(
      `/admin/service-licenses?include_inactive=${includeInactive ? "true" : "false"}`,
    ),
  createServiceLicense: (data: { label: string; sort_order?: number; image_url?: string | null }) =>
    request<import("../types").ServiceLicenseType>("/admin/service-licenses", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateServiceLicense: (
    licenseId: number,
    data: { label?: string; sort_order?: number; is_active?: boolean; image_url?: string | null },
  ) =>
    request<import("../types").ServiceLicenseType>(`/admin/service-licenses/${licenseId}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  uploadServiceLicenseImage: async (licenseId: number, file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return request<import("../types").ServiceLicenseType>(
      `/admin/service-licenses/${licenseId}/image`,
      {
        method: "POST",
        body: formData,
      },
    );
  },
  deleteServiceLicenseImage: (licenseId: number) =>
    request<import("../types").ServiceLicenseType>(`/admin/service-licenses/${licenseId}/image`, {
      method: "DELETE",
    }),
  deleteServiceLicense: (licenseId: number, hard = false) =>
    request<import("../types").ServiceLicenseDeleteResponse>(
      `/admin/service-licenses/${licenseId}?hard=${hard ? "true" : "false"}`,
      { method: "DELETE" },
    ),
  uploadRestaurantLicenseProof: async (restaurantId: number, licenseCode: string, file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return request<import("../types").Restaurant>(
      `/admin/restaurants/${restaurantId}/licenses/${encodeURIComponent(licenseCode)}/image`,
      {
        method: "POST",
        body: formData,
      },
    );
  },
  deleteRestaurantLicenseProof: (restaurantId: number, licenseCode: string) =>
    request<import("../types").Restaurant>(
      `/admin/restaurants/${restaurantId}/licenses/${encodeURIComponent(licenseCode)}/image`,
      { method: "DELETE" },
    ),
};
