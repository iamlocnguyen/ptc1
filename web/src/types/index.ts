export interface User {
  id: number;
  email: string;
  full_name?: string | null;
  phone?: string | null;
  avatar_url?: string | null;
  created_at?: string;
}

export interface LicenseBadge {
  code: string;
  label: string;
  image_url?: string | null;
  proof_image_url?: string | null;
}

export interface ServiceLicenseType {
  id: number;
  code: string;
  label: string;
  image_url?: string | null;
  sort_order: number;
  is_active: boolean;
  usage_count: number;
  created_at: string;
  updated_at: string;
}

export interface ServiceLicenseDeleteResponse {
  id: number;
  code: string;
  label: string;
  hard_deleted: boolean;
  affected_restaurants: number;
  message: string;
}

export interface Restaurant {
  id: number;
  name: string;
  address?: string | null;
  phone?: string | null;
  description?: string | null;
  image_url?: string | null;
  open_time?: string | null;
  close_time?: string | null;
  service_licenses?: string[];
  service_license_images?: Record<string, string>;
  license_badges?: LicenseBadge[];
  latitude: number;
  longitude: number;
  is_sponsor?: boolean;
  rating?: number | null;
  admin_rating?: number | null;
  maps_url?: string | null;
  coords_source?: string | null;
  reviews_count?: number;
  is_open?: boolean | null;
  open_status?: string | null;
  open_status_raw?: string | null;
  is_active: boolean;
  dish_count?: number;
  closure_reports_count?: number;
  is_closure_highlighted?: boolean;
  distance_meters?: number | null;
  distance_km?: number | null;
  created_at?: string;
}

export interface RestaurantReportItem {
  id: number;
  restaurant_id: number;
  user_id?: number | null;
  user_name?: string | null;
  user_email?: string | null;
  report_type: string;
  note?: string | null;
  status: string;
  created_at: string;
  client_ip?: string | null;
}

export interface RestaurantReportGroup {
  restaurant_id: number;
  restaurant_name: string;
  restaurant_address: string;
  is_active: boolean;
  pending_reports_count: number;
  is_highlighted: boolean;
  latest_report_at: string;
  reports: RestaurantReportItem[];
}

export interface RestaurantReportsAdminResponse {
  total_reports: number;
  total_flagged_restaurants: number;
  restaurants: RestaurantReportGroup[];
}

export interface RestaurantReportsStats {
  pending_reports_count: number;
  flagged_restaurants_count: number;
}

export interface GeocodePlace {
  place_id: number | string;
  display_name: string;
  latitude: number;
  longitude: number;
  type?: string;
  importance?: number;
}

/**
 * Dạng phản hồi thô từ API tìm kiếm địa chỉ bản đồ trước khi chuẩn hóa về `GeocodePlace`.
 */
export interface NominatimRawPlace {
  place_id?: number | string | null;
  osm_id?: number | null;
  display_name?: string | null;
  address?: string | null;
  latitude?: number | null;
  lat?: number | string | null;
  longitude?: number | null;
  lon?: number | string | null;
  type?: string;
  importance?: number;
}

export interface RoleLoginResponse {
  role: 'user' | 'admin';
  id: number;
  email: string;
  full_name?: string | null;
  session_id: string;
  access_token?: string;
  expires_at?: number;
}

export interface Category {
  id: number;
  restaurant_id?: number | null;
  name: string;
  description?: string | null;
  display_order: number;
  is_active: boolean;
  dish_count?: number;
  created_at?: string;
}

export type MealType = 'breakfast' | 'lunch' | 'dinner' | 'snack' | 'all_day';

export interface Weather {
  id: number;
  code: string;
  pattern_code?: string | null;
  hour?: number | null;
  hour_display?: string | null;
  name: string;
  description?: string | null;
  temperature?: number | null;
  humidity?: number | null;
  precipitation?: number | null;
  weather_code?: number | null;
  min_temp?: number | null;
  max_temp?: number | null;
  min_humidity?: number | null;
  max_humidity?: number | null;
  condition?: string | null;
  icon?: string | null;
  season_id?: number | null;
  season?: string | null;
  season_name?: string | null;
  label?: number | null;
  sort_order: number;
  is_active: boolean;
  created_at: string;
}

export interface WeatherLabelSummary {
  label: number;
  code: string;
  name_vi: string;
  criteria: string;
  sample_count: number;
  recommended_category_ids: number[];
}

export interface WeatherPagedResponse {
  items: Weather[];
  total: number;
  limit: number;
  offset: number;
}

export interface ContextRule {
  id: number;
  rule_code: string;
  rule_name: string;
  weather_condition: string;
  min_temp: number;
  max_temp: number;
  meal_type_id?: number | null;
  meal_period: string;
  suggested_tags: string[];
  suggested_categories?: string | null;
  user_intent?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface ScoringWeights {
  time: number;
  nutrition: number;
  distance: number;
  personal: number;
  weather: number;
}

export interface BudgetCeilings {
  budget: number;
  moderate: number;
  premium: number;
}

export interface AlgorithmBonuses {
  best_seller: number;
  attp: number;
  sponsor: number;
  high_rating: number;
  low_rating_penalty: number;
  season_exact?: number;
  season_all_year?: number;
  season_category_fallback?: number;
}

export interface AllergenRule {
  name: string;
  aliases: string[];
  children: string[];
  name_keywords: string[];
  exclude_keywords: string[];
}

export interface AlgorithmConfig {
  config_key: string;
  weights_personalized: ScoringWeights;
  weights_cold_start: ScoringWeights;
  weather_blend_category_pct: number;
  budget_ceilings: BudgetCeilings;
  bonuses: AlgorithmBonuses;
  allergen_rules: AllergenRule[];
  tag_keyword_rules: Record<string, string[]>;
  updated_at?: string | null;
}

export interface Dish {
  id: number;
  restaurant_id: number;
  category_id?: number | null;
  category?: string | null;
  category_name?: string | null;
  meal_type_id?: number | null;
  meal_type_name?: string | null;
  name: string;
  price: number;
  calories?: number | null;
  description?: string | null;
  image_url?: string | null;
  spicy_level?: number;
  tags?: string[];
  dietary_tags?: string[];
  meal_types?: string[];
  allergens?: string[];
  meal_type?: MealType;
  ingredients?: string[];
  main_ingredients?: string[];
  sub_ingredients?: string[];
  is_available: boolean;
  best_seller?: boolean;
  created_at?: string;
}

export interface FavouriteDish {
  id: number;
  user_id: number;
  dish_id: number;
  created_at: string;
  dish?: Dish;
}

export interface FavouriteRestaurant {
  id: number;
  user_id: number;
  restaurant_id: number;
  created_at: string;
  restaurant?: Restaurant;
}

export interface DishTagsResponse {
  context_tags: string[];
  custom_tags: string[];
  all_tags: string[];
  dietary_tags?: string[];
}

export interface AdminTagItem {
  name: string;
  dish_count: number;
  rule_count: number;
  keywords: string[];
  in_config: boolean;
}

export interface AdminTagActionResponse {
  message: string;
  affected_dishes: number;
  affected_rules: number;
  tag?: AdminTagItem | null;
}

export interface SystemStats {
  total_restaurants: number;
  active_restaurants: number;
  inactive_restaurants: number;
  total_dishes: number;
  total_categories: number;
  total_users: number;
  pending_reports_count?: number;
  flagged_restaurants_count?: number;
  total_ingredients?: number;
  total_notifications?: number;
  total_reviews?: number;
  total_route_clicks?: number;
  average_rating?: number;
}

export interface TopRestaurantStatItem {
  restaurant_id: number;
  restaurant_name: string;
  count: number;
  rating?: number | null;
}

export interface InteractionDistributionItem {
  label: string;
  count: number;
}

export interface BehaviorStatistics {
  top_route_restaurants: TopRestaurantStatItem[];
  top_viewed_restaurants: TopRestaurantStatItem[];
  by_time_slot: InteractionDistributionItem[];
  by_weather: InteractionDistributionItem[];
}

export interface AdminUser {
  id: number;
  email: string;
  full_name?: string | null;
  phone?: string | null;
  avatar_url?: string | null;
  status?: 'active' | 'banned' | string;
  created_at: string;
  is_onboarded?: boolean;
  target_goal?: 'maintain' | 'lose_weight' | 'gain_muscle' | 'eat_healthy' | string | null;
  dietary_preferences?: string[];
  allergies?: string[];
  gender?: 'male' | 'female' | 'other' | string | null;
  height_cm?: number | null;
  weight_kg?: number | null;
  birth_year?: number | null;
  activity_level?: 'sedentary' | 'light' | 'moderate' | 'active' | 'very_active' | string | null;
  budget_range?: 'budget' | 'moderate' | 'premium' | string | null;
  spicy_tolerance?: 'none' | 'mild' | 'medium' | 'hot' | string | null;
  favorite_category_ids?: number[];
}

export interface AdminReviewItem {
  id: number;
  user_id: number;
  user_name: string;
  user_email?: string | null;
  restaurant_id: number;
  restaurant_name: string;
  rating: number;
  comment?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AdminReviewsResponse {
  total: number;
  reviews: AdminReviewItem[];
}

export type GenderCode = 'male' | 'female' | 'other';
export type ActivityLevelCode = 'sedentary' | 'light' | 'moderate' | 'active' | 'very_active';
export type TargetGoalCode = 'maintain' | 'lose_weight' | 'gain_muscle' | 'eat_healthy';
export type BudgetRangeCode = 'budget' | 'moderate' | 'premium';
export type SpicyToleranceCode = 'none' | 'mild' | 'medium' | 'hot';
export type AccountStatusCode = 'active' | 'banned';

const GENDER_CODES: ReadonlySet<string> = new Set(['male', 'female', 'other']);
const ACTIVITY_CODES: ReadonlySet<string> = new Set(['sedentary', 'light', 'moderate', 'active', 'very_active']);
const TARGET_GOAL_CODES: ReadonlySet<string> = new Set(['maintain', 'lose_weight', 'gain_muscle', 'eat_healthy']);
const BUDGET_CODES: ReadonlySet<string> = new Set(['budget', 'moderate', 'premium']);
const SPICY_CODES: ReadonlySet<string> = new Set(['none', 'mild', 'medium', 'hot']);

/** Chuẩn hóa chuỗi giới tính sang union `GenderCode` hoặc `null`. */
export function parseGenderCode(val?: string | null): GenderCode | null {
  return val && GENDER_CODES.has(val) ? (val as GenderCode) : null;
}

/** Chuẩn hóa mức vận động sang union `ActivityLevelCode` hoặc `null`. */
export function parseActivityLevelCode(val?: string | null): ActivityLevelCode | null {
  return val && ACTIVITY_CODES.has(val) ? (val as ActivityLevelCode) : null;
}

/** Chuẩn hóa mục tiêu dinh dưỡng sang union `TargetGoalCode` hoặc `null`. */
export function parseTargetGoalCode(val?: string | null): TargetGoalCode | null {
  return val && TARGET_GOAL_CODES.has(val) ? (val as TargetGoalCode) : null;
}

/** Chuẩn hóa dải ngân sách sang union `BudgetRangeCode` hoặc `null`. */
export function parseBudgetRangeCode(val?: string | null): BudgetRangeCode | null {
  return val && BUDGET_CODES.has(val) ? (val as BudgetRangeCode) : null;
}

/** Chuẩn hóa mức chịu cay sang union `SpicyToleranceCode` hoặc `null`. */
export function parseSpicyToleranceCode(val?: string | null): SpicyToleranceCode | null {
  return val && SPICY_CODES.has(val) ? (val as SpicyToleranceCode) : null;
}

export interface UserProfile {
  id: number;
  user_id: number;
  full_name?: string | null;
  phone?: string | null;
  avatar_url?: string | null;
  height_cm?: number | null;
  weight_kg?: number | null;
  gender?: GenderCode | null;
  birth_year?: number | null;
  activity_level?: ActivityLevelCode | null;
  target_goal?: TargetGoalCode | null;
  favorite_category_ids?: number[];
  dietary_preferences?: string[];
  spicy_tolerance?: SpicyToleranceCode | null;
  allergies?: string[];
  budget_range?: BudgetRangeCode | null;
  is_onboarded: boolean;
  onboarded_at?: string | null;
  bmi?: number | null;
  bmi_category?: 'underweight' | 'normal' | 'overweight' | 'obese' | null;
  created_at: string;
  updated_at: string;
}

/** Payload cập nhật hồ sơ người dùng gửi tới `PUT /users/{userId}/profile`. */
export interface UserProfileUpdatePayload {
  full_name?: string | null;
  phone?: string | null;
  avatar_url?: string | null;
  height_cm?: number | null;
  weight_kg?: number | null;
  gender?: GenderCode | null;
  birth_year?: number | null;
  activity_level?: ActivityLevelCode | null;
  target_goal?: TargetGoalCode | null;
  favorite_category_ids?: number[];
  dietary_preferences?: string[];
  spicy_tolerance?: SpicyToleranceCode | null;
  allergies?: string[];
  budget_range?: BudgetRangeCode | null;
  is_onboarded?: boolean;
}


export interface IngredientGroup {
  id: number;
  name: string;
  description?: string | null;
  display_order: number;
  is_active: boolean;
  ingredient_count: number;
  created_at: string;
}

export interface Ingredient {
  id: number;
  name: string;
  description?: string | null;
  group_id?: number | null;
  group_name?: string | null;
  weather_season_id?: number | null;
  allergen_group?: string | null;
  is_active: boolean;
  dish_count: number;
  created_at: string;
}

export interface IngredientListResponse {
  total: number;
  items: Ingredient[];
}

export interface IngredientDetail extends Ingredient {
  dishes: {
    id: number;
    name: string;
    restaurant_id: number;
    is_available: boolean;
  }[];
}

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  is_active: boolean;
  created_at: string;
}
