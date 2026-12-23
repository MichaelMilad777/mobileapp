// Response shapes of the app server API (backend/app/routers and backend/app/serializers.py).

export type Tier = 'free' | 'pro' | 'plus' | 'vip';
export type Gender = 'male' | 'female';
export type MaritalStatus = 'single' | 'married' | 'divorced' | 'widowed';
export type PaymentMethod = 'vodafone_cash' | 'instapay' | 'fawaterk';
export type SubscriptionSource = 'app' | 'crm';
export type RequestKind = 'request' | 'complaint' | 'inquiry';
export type PendingModal = 'renewal' | 'expired';

export interface User {
  id: number;
  phone: string;
  normalized_phone: string;
  created_at: string;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
}

export interface VerifyResponse extends TokenPair {
  user: User;
  is_new: boolean;
}

export interface Profile {
  age: number;
  gender: Gender;
  weight_kg: number;
  height_cm: number;
  marital_status: MaritalStatus;
  pregnant: boolean;
  pregnancy_month: number | null;
  breastfeeding: boolean;
  breastfeeding_months: number | null;
  diseases: string;
  daily_medications: string;
  governorate_id: number | null;
  area_id: number | null;
  address: string;
  health_consent_at?: string | null;
}

export interface ProfileInput extends Omit<Profile, 'health_consent_at'> {
  health_consent: boolean;
}

export interface Subscription {
  id: number;
  tier: Tier;
  status: 'awaiting_payment' | 'active' | 'expired' | 'cancelled';
  /** "crm": granted for orders bought from the company, not paid in the app. */
  payment_method: PaymentMethod | 'crm';
  source: SubscriptionSource;
  payment_url: string | null;
  order_code: string;
  starts_at: string | null;
  ends_at: string | null;
  created_at: string;
}

export interface Me {
  user: User;
  profile: Profile | null;
  tier: Tier;
  tier_source: SubscriptionSource | null;
  subscriptions: Subscription[];
  crm_linked: boolean;
  pending_modal: PendingModal | null;
}

export interface ProfileVersion {
  version: number;
  created_at: string;
  source: 'app' | 'crm';
  changed_fields: string[];
  changes: Record<string, { old: unknown; new: unknown }>;
  data: Profile;
}

export interface AppConfig {
  tiers: TierInfo[];
  privacy_policy_url: string | null;
  terms_url: string | null;
}

export interface DeleteConfirmation {
  delete_token: string;
  expires_in: number;
}

export interface Lookup {
  id: number;
  name: string;
}

export interface WeightLog {
  id: number;
  weight_kg: number;
  source: 'manual' | 'health' | 'followup';
  logged_at: string;
}

export interface TrackingSummary {
  water_today_ml: number;
  steps_today: number;
  last_weight: WeightLog | null;
  weekly_weights: { week_start: string; weight_kg: number }[];
  bmi: number | null;
  bmi_category: string | null;
}

export interface BmiResult {
  bmi: number;
  category: string;
  caution_note: string | null;
}

export interface IdealWeightResult {
  min_kg: number;
  max_kg: number;
  devine_kg: number;
  caution_note: string | null;
}

export interface DailyCaloriesResult {
  bmr: number;
  daily_need: number;
  weight_loss_target: number;
  caution_note: string | null;
}

export interface Nutrition {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number;
}

export interface FoodCaloriesResult {
  items: { food_id: number; name_ar: string; grams: number; calories: number }[];
  totals: Nutrition;
  caution_note: string | null;
}

export interface Food extends Nutrition {
  id: number;
  name_ar: string;
  category: string;
  serving_desc: string | null;
  /** Nutrition values are per this many grams, or per 100 g when null. */
  serving_grams: number | null;
}

export interface MealAlternative {
  id: number;
  group_name_ar: string;
  item_name_ar: string;
  portion_desc: string | null;
  calories: number | null;
  sort_order: number;
}

export interface TierInfo {
  tier: Tier;
  name: string;
  price_egp: number;
  duration_days: number;
  features: string[];
  added_features: string[];
}

export interface PlanItem {
  item_key: string;
  product_name: string;
  instructions?: string | null;
  dose?: string | null;
  time_slots: string[];
  checked: boolean;
  checked_at: string | null;
}

export interface Plan {
  /** The server's calendar day (Cairo): send it back when checking items. */
  day: string;
  items: PlanItem[];
  orders: { order_code: string; starts_at: string; ends_at: string }[];
}

export interface Measurements {
  waist_cm?: number;
  hips_cm?: number;
  chest_cm?: number;
  arm_cm?: number;
  thigh_cm?: number;
}

export interface FollowupInput {
  weight_kg: number;
  measurements_changed: boolean;
  measurements: Measurements | null;
  notes: string;
}

export interface Followup {
  id: number;
  weight_kg: number;
  measurements_changed: boolean;
  measurements: Measurements | null;
  notes: string | null;
  created_at: string;
}

export interface CycleProfile {
  last_period_start: string;
  cycle_length_days: number;
  period_length_days: number;
}

export interface CycleInsight {
  phase: 'menstrual' | 'follicular' | 'ovulation' | 'luteal' | 'premenstrual';
  cycle_day: number;
  water_retention: 'low' | 'medium' | 'high';
  text: string;
  days_to_next_period: number;
  caution_note: string | null;
}

export interface SupportRequest {
  id: number;
  kind: RequestKind;
  body: string;
  status: 'open' | 'answered' | 'closed';
  staff_reply?: string | null;
  replied_at?: string | null;
  created_at: string;
}

export interface ChatMessage {
  id: number;
  sender: 'customer' | 'staff';
  body: string;
  created_at: string;
}

export interface CheckoutResult {
  subscription_id: number;
  payment_url: string;
}
