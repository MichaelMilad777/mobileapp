import { useQuery } from '@tanstack/react-query';

import { appConfigApi, getMe } from './endpoints';
import type { Tier } from './types';

export const CRM_PACKAGE_LABEL = 'باقتك من طلبك من الشركة';

export const keys = {
  me: ['me'] as const,
  summary: ['summary'] as const,
  weights: ['weights'] as const,
  appConfig: ['appConfig'] as const,
  subscriptions: ['subscriptions'] as const,
  plan: ['plan'] as const,
  followups: ['followups'] as const,
  requests: ['requests'] as const,
  chat: ['chat'] as const,
  cycle: ['cycle'] as const,
  cycleInsight: ['cycle', 'insight'] as const,
  history: ['history'] as const,
};

export const useMe = () => useQuery({ queryKey: keys.me, queryFn: getMe });

export const useAppConfig = () =>
  useQuery({ queryKey: keys.appConfig, queryFn: appConfigApi.get, staleTime: 60 * 60 * 1000 });

export const useTiers = () =>
  useQuery({
    queryKey: keys.appConfig,
    queryFn: appConfigApi.get,
    staleTime: 60 * 60 * 1000,
    select: (config) => config.tiers,
  });

const RANK: Record<Tier, number> = { free: 0, pro: 1, plus: 2, vip: 3 };
export const hasTier = (current: Tier | undefined, needed: Tier): boolean => RANK[current ?? 'free'] >= RANK[needed];

export const TIER_NAMES: Record<Tier, string> = { free: 'المجانية', pro: 'برو', plus: 'بلس', vip: 'VIP' };
