import { api } from './client';
import { pendingModalStore } from './pendingModal';
import type {
  AppConfig,
  BmiResult,
  ChatMessage,
  CheckoutResult,
  CycleInsight,
  CycleProfile,
  DailyCaloriesResult,
  DeleteConfirmation,
  Followup,
  FollowupInput,
  Food,
  FoodCaloriesResult,
  IdealWeightResult,
  Lookup,
  Me,
  MealAlternative,
  PaymentMethod,
  Plan,
  Profile,
  ProfileInput,
  ProfileVersion,
  RequestKind,
  Subscription,
  SupportRequest,
  Tier,
  TrackingSummary,
  VerifyResponse,
  WeightLog,
} from './types';

const query = (params: Record<string, string | number | undefined>): string => {
  const parts = Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== '')
    .map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`);
  return parts.length ? `?${parts.join('&')}` : '';
};

export const authApi = {
  requestOtp: (phone: string) => api<void>('/auth/otp/request', { method: 'POST', body: { phone }, auth: false }),
  verifyOtp: (phone: string, code: string) =>
    api<VerifyResponse>('/auth/otp/verify', { method: 'POST', body: { phone, code }, auth: false }),
  confirmDeletion: (phone: string, code: string) =>
    api<DeleteConfirmation>('/auth/otp/verify', {
      method: 'POST',
      body: { phone, code, purpose: 'delete_account' },
      auth: false,
    }),
  // No access token needed, and refreshing here would rotate the very token being revoked.
  logout: (refresh_token: string, expo_token: string | null) =>
    api<void>('/auth/logout', { method: 'POST', body: { refresh_token, expo_token }, auth: false }),
};

export const accountApi = {
  delete: (deleteToken: string) =>
    api<void>('/me', { method: 'DELETE', headers: { 'X-Delete-Token': deleteToken } }),
};

export const appConfigApi = {
  get: () => api<AppConfig>('/app-config', { auth: false }),
};

type RawMe = Omit<Me, 'profile'> & { profile: { data: Profile } | null };

export async function getMe(): Promise<Me> {
  const raw = await api<RawMe>('/me');
  if (raw.pending_modal) pendingModalStore.set(raw.pending_modal);
  return { ...raw, profile: raw.profile?.data ?? null };
}

export const profileApi = {
  save: (profile: ProfileInput) => api<unknown>('/me/profile', { method: 'PUT', body: profile }),
  history: () => api<ProfileVersion[]>('/me/profile/history'),
  governorates: () => api<Lookup[]>('/lookups/governorates'),
  areas: (governorateId: number) => api<Lookup[]>(`/lookups/areas${query({ governorate_id: governorateId })}`),
};

export const trackingApi = {
  summary: () => api<TrackingSummary>('/tracking/summary'),
  weights: () => api<WeightLog[]>('/tracking/weight'),
  addWeight: (weight_kg: number, extra: { source?: 'manual' | 'health'; logged_at?: string } = {}) =>
    api<unknown>('/tracking/weight', { method: 'POST', body: { weight_kg, ...extra } }),
  addWater: (ml: number) => api<unknown>('/tracking/water', { method: 'POST', body: { ml } }),
  syncSteps: (days: { day: string; steps: number }[]) =>
    api<unknown>('/tracking/steps/sync', { method: 'POST', body: { days, source: 'health' } }),
};

export interface CalcInput {
  weight_kg?: number;
  height_cm: number;
  age?: number;
  gender?: string;
  activity_factor?: number;
  pregnant?: boolean;
  breastfeeding?: boolean;
  diseases?: string;
  daily_medications?: string;
}

export const calcApi = {
  bmi: (body: CalcInput) => api<BmiResult>('/calc/bmi', { method: 'POST', body }),
  idealWeight: (body: CalcInput) => api<IdealWeightResult>('/calc/ideal-weight', { method: 'POST', body }),
  dailyCalories: (body: CalcInput) => api<DailyCaloriesResult>('/calc/daily-calories', { method: 'POST', body }),
  foodCalories: (items: { food_id: number; grams: number }[]) =>
    api<FoodCaloriesResult>('/calc/food-calories', { method: 'POST', body: { items } }),
};

export const contentApi = {
  foods: (q?: string, category?: string) => api<Food[]>(`/foods${query({ q, category })}`),
  mealAlternatives: () => api<MealAlternative[]>('/meal-alternatives'),
};

export const planApi = {
  today: () => api<Plan>('/plan/today'),
  check: (day: string, item_key: string, checked: boolean) =>
    api<unknown>('/plan/check', { method: 'POST', body: { day, item_key, checked } }),
};

export const followupApi = {
  list: () => api<Followup[]>('/followups'),
  create: (body: FollowupInput) => api<unknown>('/followups', { method: 'POST', body }),
};

export const cycleApi = {
  get: () => api<CycleProfile | null>('/cycle'),
  save: (body: CycleProfile) => api<unknown>('/cycle', { method: 'PUT', body }),
  insight: () => api<CycleInsight>('/cycle/insight'),
};

export const requestsApi = {
  list: () => api<SupportRequest[]>('/requests'),
  create: (kind: RequestKind, body: string) => api<unknown>('/requests', { method: 'POST', body: { kind, body } }),
};

export const chatApi = {
  messages: (afterId?: number) => api<ChatMessage[]>(`/chat/messages${query({ after_id: afterId })}`),
  send: (body: string) => api<unknown>('/chat/messages', { method: 'POST', body: { body } }),
};

export const subscriptionsApi = {
  list: () => api<Subscription[]>('/subscriptions'),
  checkout: (tier: Tier, payment_method: PaymentMethod) =>
    api<CheckoutResult>('/subscriptions/checkout', { method: 'POST', body: { tier, payment_method } }),
};

export const pushApi = {
  register: (expo_token: string, platform: string) =>
    api<unknown>('/push/register', { method: 'POST', body: { expo_token, platform } }),
};
