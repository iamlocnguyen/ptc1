import type {
  Restaurant,
  GeocodePlace,
  RoleLoginResponse,
  SystemStats,
  AdminUser,
  AdminReviewsResponse,
  UserProfile,
  RestaurantReportsAdminResponse,
  RestaurantReportsStats,
} from "../types";

const API_BASE = "http://localhost:8001/api/v1";

// Ham tien ich thuc hien goi API HTTP dung chung cho toan bo ung dung Web

/**
 * Gui HTTP Request toi backend FastAPI kem xu ly header JSON va bat loi tu dong.
 * @param path Duong dan tuong doi cua endpoint API (vi du: '/restaurants')
 * @param options Cau hinh RequestInit cua Fetch API
 * @returns Du lieu phan hoi da parse JSON kieu T
 */

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const url = `${API_BASE}${path}`;

  const headers = new Headers(options.headers || {});

  if (
    !headers.has("Content-Type") &&
    options.body &&
    typeof options.body === "string"
  ) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(url, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let errorDetail = `Lỗi mạng: ${response.status} ${response.statusText}`;

    try {
      const errJson = await response.json();

      const msg = errJson.detail ?? errJson.message;

      if (msg) {
        errorDetail = typeof msg === "string" ? msg : JSON.stringify(msg);
      }
    } catch {
      // ignore
    }

    throw new Error(errorDetail);
  }

  if (response.status === 204) {
    return {} as T;
  }

  return response.json();
}

export const api = {
  // --- AUTH ---

  registerUser: async (data: {
    email: string;
    password: string;
    full_name?: string;
  }) => {
    const res = await request<any>("/auth/user/register", {
      method: "POST",
      body: JSON.stringify(data),
    });

    const sid = res.session_id || res.access_token || "";

    return {
      role: res.role || "user",
      ...(res.data || {}),
      session_id: sid,
      access_token: sid,
    } as RoleLoginResponse;
  },
  loginUser: async (data: { email: string; password: string }) => {
    const res = await request<any>("/auth/user/login", {
      method: "POST",
      body: JSON.stringify(data),
    });

    const sid = res.session_id || res.access_token || "";

    return {
      role: res.role || "user",
      ...(res.data || {}),
      session_id: sid,
      access_token: sid,
    } as RoleLoginResponse;
  },
  loginAdmin: async (data: { email: string; password: string }) => {
    const res = await request<any>("/auth/admin/login", {
      method: "POST",
      body: JSON.stringify(data),
    });

    const sid = res.session_id || res.access_token || "";

    return {
      role: res.role || "admin",
      ...(res.data || {}),
      session_id: sid,
      access_token: sid,
    } as RoleLoginResponse;
  },
  // --- ADMIN OPERATIONS ---

  getAdminStats: () => request<SystemStats>("/admin/stats"),
  getAdminUsers: () => request<AdminUser[]>("/admin/users"),
  updateUserStatus: (userId: number, status: 'active' | 'banned') =>
    request<AdminUser>(`/admin/users/${userId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  deleteUserAsAdmin: (userId: number) =>
    request<{ message: string; user_id: number }>(`/admin/users/${userId}`, {
      method: "DELETE",
    }),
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
  updateUserProfile: (userId: number, data: any) =>
    request<UserProfile>(`/users/${userId}/profile`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  toggleRestaurantStatus: (restaurantId: number, isActive: boolean) =>
    request<Restaurant>(`/admin/restaurants/${restaurantId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: isActive }),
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
  deleteRestaurantAsAdmin: (restaurantId: number) =>
    request<{ message: string; restaurant_id: number }>(
      `/admin/restaurants/${restaurantId}`,
      {
        method: "DELETE",
      },
    ),
  // --- RESTAURANTS (PUBLIC) ---

  getRestaurants: (skip = 0, limit?: number) => {
    const qs = limit ? `&limit=${limit}` : "";

    return request<Restaurant[]>(`/restaurants?skip=${skip}${qs}`);
  },
  getRestaurantDetail: (id: number) =>
    request<Restaurant>(`/restaurants/${id}`),
  getNearbyRestaurants: (
    lat: number,
    lon: number,
    radiusKm: number,
    signal?: AbortSignal,
  ) =>
    request<Restaurant[]>(
      `/restaurants/nearby?lat=${lat}&lon=${lon}&radius=${radiusKm}`,
      {
        signal,
      },
    ),
  getRestaurantDistance: (id: number, lat: number, lon: number) =>
    request<{
      restaurant_id: number;
      distance_meters: number;
      distance_km: number;
    }>(`/restaurants/${id}/distance?lat=${lat}&lon=${lon}`),
  createRestaurant: (data: {
    name: string;

    address?: string;

    phone?: string;

    description?: string;

    open_time?: string | null;

    close_time?: string | null;

    latitude: number;

    longitude: number;
  }) =>
    request<Restaurant>("/restaurants", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateRestaurant: (
    restaurantId: number,
    data: {
      name?: string;

      address?: string;

      phone?: string;

      description?: string;

      open_time?: string | null;

      close_time?: string | null;

      latitude?: number;

      longitude?: number;

      is_active?: boolean;
    },
  ) =>
    request<Restaurant>(`/restaurants/${restaurantId}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  deleteRestaurant: (restaurantId: number) =>
    request<void>(`/restaurants/${restaurantId}`, {
      method: "DELETE",
    }),
  // --- MAP (OPENSTREETMAP NOMINATIM) ---

  searchMap: async (query: string, limit = 5, signal?: AbortSignal) => {
    const res = await request<{ places: any[] }>(
      `/map/search?q=${encodeURIComponent(query)}&limit=${limit}`,
      { signal },
    );

    return res.places.map((p) => ({
      place_id: p.place_id || p.osm_id || Math.random(),
      display_name: p.display_name || p.address || query,
      latitude: Number(p.latitude ?? p.lat),
      longitude: Number(p.longitude ?? p.lon),
      type: p.type,
      importance: p.importance,
    })) as GeocodePlace[];
  },
  reverseMap: async (lat: number, lon: number) => {
    return request<{ address: string; latitude: number; longitude: number }>(
      `/map/reverse?lat=${lat}&lon=${lon}`,
    );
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
  createCategory: (
    restaurantId: number,
    data: {
      name: string;
      description?: string;
      display_order?: number;
      is_active?: boolean;
    },
  ) =>
    request<import("../types").Category>(
      `/restaurants/${restaurantId}/categories`,
      {
        method: "POST",
        body: JSON.stringify(data),
      },
    ),
  updateCategory: (
    categoryId: number,
    data: {
      name?: string;
      description?: string;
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
    },
  ) => {
    const query = new URLSearchParams();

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

  addFavouriteDish: (userId: number, dishId: number) =>
    request<import("../types").FavouriteDish>(
      `/users/${userId}/favourites/${dishId}`,
      {
        method: "POST",
      },
    ),
  removeFavouriteDish: (userId: number, dishId: number) =>
    request<{ message: string }>(`/users/${userId}/favourites/${dishId}`, {
      method: "DELETE",
    }),
  getUserFavourites: (userId: number) =>
    request<import("../types").FavouriteDish[]>(`/users/${userId}/favourites`),
  // --- USER OPINIONS (CATEGORY PREFERENCES & SCORES) ---

  getUserOptions: (userId: number, hide?: boolean) => {
    const qs = hide !== undefined ? `?hide=${hide}` : "";

    return request<import("../types").Opinion[]>(
      `/users/${userId}/opinions${qs}`,
    );
  },
  setUserCategoryOption: (userId: number, categoryId: number, hide: boolean) =>
    request<import("../types").Opinion>(`/users/${userId}/opinions`, {
      method: "POST",
      body: JSON.stringify({ category_id: categoryId, hide }),
    }),
  deleteUserCategoryOption: (userId: number, optionId: number) =>
    request<void>(`/users/${userId}/opinions/${optionId}`, {
      method: "DELETE",
    }),
  // --- WEATHER & WEATHER-CATEGORY RULES ---

  getAllWeathers: (activeOnly: boolean = false) =>
    request<import("../types").Weather[]>(`/weather?active_only=${activeOnly}`),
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
  createWeather: (data: Partial<import("../types").Weather>) =>
    request<import("../types").Weather>("/weather", {
      method: "POST",
      body: JSON.stringify(data),
    }),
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
  createIngredient: (data: {
    name: string;
    description?: string;
    group_id?: number | null;
    allergen_group?: string;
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
      description?: string;
      group_id?: number | null;
      allergen_group?: string;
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
      description?: string;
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
  submitRestaurantReport: (
    restaurantId: number,
    data: { report_type?: string; note?: string; device_id?: string },
  ) =>
    request<{
      success: boolean;
      message: string;
      restaurant_id: number;
      pending_reports_count: number;
      is_highlighted: boolean;
    }>(`/restaurants/${restaurantId}/reports`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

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
};
