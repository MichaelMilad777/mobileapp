import { api } from './client';
import { pendingModalStore } from './pendingModal';
import type {
  BmiResult,
  ChatMessage,
  CheckoutResult,
  CycleInsight,
  CycleProfile,
  DailyCaloriesResult,
  Followup,
  FollowupInput,
  Food,
  FoodCaloriesResult,
  IdealWeightResult,
  Lookup,
  Me,
  MealAlternative,
  Nutrition,
  PaymentMethod,
  Plan,
  Profile,
  ProfileInput,
  ProfileVersion,
  RequestKind,
  Subscription,
  SupportRequest,
  Tier,
  TierInfo,
  TrackingSummary,
  VerifyResponse,
  WeightLog,
} from './types';

/** Accepts both a bare array and `{items|tiers|...: []}`. */
function list<T>(data: unknown): T[] {
  if (Array.isArray(data)) return data as T[];
  if (data && typeof data === 'object') {
    const found = Object.values(data).find(Array.isArray);
    if (found) return found as T[];
  }
  return [];
}

const getList = async <T>(path: string): Promise<T[]> => list<T>(await api<unknown>(path));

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
  logout: (refresh_token: string) => api<void>('/auth/logout', { method: 'POST', body: { refresh_token } }),
};

type RawMe = Omit<Me, 'profile' | 'active_subscriptions'> & {
  profile?: Profile | { data: Profile } | null;
  current_profile?: Profile | { data: Profile } | null;
  active_subscriptions?: Subscription[];
  subscriptions?: Subscription[];
  tier?: Tier;
};

export async function getMe(): Promise<Me> {
  const raw = await api<RawMe>('/me');
  const profile = raw.profile ?? raw.current_profile ?? null;
  if (raw.pending_modal) pendingModalStore.set(raw.pending_modal);
  return {
    user: raw.user,
    profile: profile && 'data' in profile ? profile.data : profile,
    effective_tier: raw.effective_tier ?? raw.tier ?? 'free',
    active_subscriptions: raw.active_subscriptions ?? raw.subscriptions ?? [],
    crm_linked: Boolean(raw.crm_linked),
    pending_modal: raw.pending_modal ?? null,
  };
}

export const profileApi = {
  save: (profile: ProfileInput) => api<unknown>('/me/profile', { method: 'PUT', body: profile }),
  history: () => getList<ProfileVersion>('/me/profile/history'),
  governorates: () => getList<Lookup>('/lookups/governorates'),
  areas: (governorateId: number) => getList<Lookup>(`/lookups/areas${query({ governorate_id: governorateId })}`),
};

export const trackingApi = {
  summary: async (): Promise<TrackingSummary> => {
    const raw = await api<Record<string, unknown>>('/tracking/summary');
    // Field names are read defensively: today's values may be flat or nested.
    const num = (v: unknown): number | null => (typeof v === 'number' ? v : null);
    const nested = (v: unknown, key: string): unknown =>
      v && typeof v === 'object' ? (v as Record<string, unknown>)[key] : v;
    const series = list<{ day?: string; date?: string; week?: string; logged_at?: string; weight_kg: number }>(
      raw.weekly_weights ?? raw.weekly_weight_series ?? raw.weight_series ?? [],
    );
    return {
      water_ml: num(raw.water_ml) ?? num(nested(raw.water, 'ml')) ?? 0,
      steps: num(raw.steps) ?? num(nested(raw.steps, 'steps')) ?? 0,
      last_weight_kg: num(raw.last_weight_kg) ?? num(nested(raw.last_weight, 'weight_kg')),
      weekly_weights: series.map((p) => ({ day: p.day ?? p.date ?? p.week ?? p.logged_at ?? '', weight_kg: p.weight_kg })),
      bmi: num(raw.bmi),
    };
  },
  weights: () => getList<WeightLog>('/tracking/weight'),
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
  foodCalories: async (items: { food_id: number; grams: number }[]): Promise<FoodCaloriesResult> => {
    const raw = await api<FoodCaloriesResult & { totals?: Nutrition }>('/calc/food-calories', {
      method: 'POST',
      body: { items },
    });
    return raw.totals ? { ...raw.totals, caution_note: raw.caution_note } : raw;
  },
};

export const contentApi = {
  foods: (q?: string, category?: string) => getList<Food>(`/foods${query({ q, category })}`),
  mealAlternatives: () => getList<MealAlternative>('/meal-alternatives'),
};

export const planApi = {
  today: async (): Promise<Plan> => {
    const raw = await api<Plan & { checked?: string[]; checks?: (string | { item_key: string })[] }>('/plan/today');
    const checked = new Set((raw.checks ?? raw.checked ?? []).map((c) => (typeof c === 'string' ? c : c.item_key)));
    return {
      items: (raw.items ?? []).map((i) => ({
        ...i,
        time_slots: i.time_slots ?? [],
        checked: i.checked ?? checked.has(i.item_key),
      })),
    };
  },
  check: (day: string, item_key: string, checked: boolean) =>
    api<unknown>('/plan/check', { method: 'POST', body: { day, item_key, checked } }),
};

export const followupApi = {
  list: () => getList<Followup>('/followups'),
  create: (body: FollowupInput) => api<unknown>('/followups', { method: 'POST', body }),
};

export const cycleApi = {
  get: async (): Promise<CycleProfile | null> => {
    try {
      const data = await api<CycleProfile | null>('/cycle');
      return data?.last_period_start ? data : null;
    } catch (e) {
      if ((e as { status?: number }).status === 404) return null;
      throw e;
    }
  },
  save: (body: CycleProfile) => api<unknown>('/cycle', { method: 'PUT', body }),
  insight: () => api<CycleInsight>('/cycle/insight'),
};

export const requestsApi = {
  list: () => getList<SupportRequest>('/requests'),
  create: (kind: RequestKind, body: string) => api<unknown>('/requests', { method: 'POST', body: { kind, body } }),
};

export const chatApi = {
  messages: (afterId?: number) => getList<ChatMessage>(`/chat/messages${query({ after_id: afterId })}`),
  send: (body: string) => api<unknown>('/chat/messages', { method: 'POST', body: { body } }),
};

export const subscriptionsApi = {
  tiers: () => getList<TierInfo>('/tiers'),
  list: () => getList<Subscription>('/subscriptions'),
  checkout: (tier: Tier, payment_method: PaymentMethod) =>
    api<CheckoutResult>('/subscriptions/checkout', { method: 'POST', body: { tier, payment_method } }),
};

export const pushApi = {
  register: (expo_token: string, platform: string) =>
    api<unknown>('/push/register', { method: 'POST', body: { expo_token, platform } }),
};
