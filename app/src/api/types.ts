// Response shapes for the app server API (docs/SPEC.md section 5).

export type Tier = 'free' | 'pro' | 'plus' | 'vip';
export type Gender = 'male' | 'female';
export type MaritalStatus = 'single' | 'married' | 'divorced' | 'widowed';
export type PaymentMethod = 'vodafone_cash' | 'instapay' | 'fawaterk';
export type RequestKind = 'request' | 'complaint' | 'inquiry';
export type PendingModal = 'renewal' | 'expired';

export interface User {
  id: number;
  phone: string;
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
  governorate_id: number;
  area_id: number;
  address: string;
  health_consent_at?: string | null;
}

export interface ProfileInput extends Profile {
  health_consent: boolean;
}

export interface Subscription {
  id: number;
  tier: Tier;
  status: 'awaiting_payment' | 'active' | 'expired' | 'cancelled';
  payment_method?: PaymentMethod;
  payment_url?: string | null;
  starts_at?: string | null;
  ends_at?: string | null;
  created_at?: string;
}

export interface Me {
  user: User;
  profile: Profile | null;
  effective_tier: Tier;
  active_subscriptions: Subscription[];
  crm_linked: boolean;
  pending_modal: PendingModal | null;
}

export interface ProfileVersion {
  version: number;
  created_at: string;
  source?: 'app' | 'crm';
  changed_fields: string[] | Record<string, unknown>;
}

export interface Lookup {
  id: number;
  name: string;
}

export interface WeightLog {
  id?: number;
  weight_kg: number;
  source?: 'manual' | 'health' | 'followup';
  logged_at: string;
}

export interface TrackingSummary {
  water_ml: number;
  steps: number;
  last_weight_kg: number | null;
  weekly_weights: { day: string; weight_kg: number }[];
  bmi: number | null;
}

export interface BmiResult {
  bmi: number;
  category?: string;
  caution_note?: string | null;
}

export interface IdealWeightResult {
  min_kg: number;
  max_kg: number;
  devine_kg?: number | null;
  caution_note?: string | null;
}

export interface DailyCaloriesResult {
  bmr?: number;
  daily_need: number;
  target: number;
  caution_note?: string | null;
}

export interface Nutrition {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number;
}

export interface FoodCaloriesResult extends Nutrition {
  caution_note?: string | null;
}

export interface Food extends Nutrition {
  id: number;
  name_ar: string;
  category: string;
  serving_desc: string;
  serving_grams: number;
}

export interface MealAlternative {
  id: number;
  group_name_ar: string;
  item_name_ar: string;
  portion_desc: string;
  calories: number;
}

export interface TierInfo {
  tier: Tier;
  price: number;
  features: string[];
  name?: string;
}

export interface PlanItem {
  item_key: string;
  product_name: string;
  instructions?: string | null;
  dose?: string | null;
  time_slots: string[];
  checked?: boolean;
}

export interface Plan {
  items: PlanItem[];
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

export interface Followup extends FollowupInput {
  id: number;
  created_at: string;
}

export interface CycleProfile {
  last_period_start: string;
  cycle_length_days: number;
  period_length_days: number;
}

export interface CycleInsight {
  phase?: string;
  text: string;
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
