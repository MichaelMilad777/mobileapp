import { NativeModules } from 'react-native';
import type { HealthValue } from 'react-native-health';

import { dayString } from '../utils/format';
import type { HealthService } from './health.types';

type Callback<T> = (error: unknown, result: T) => void;

interface AppleHealthKit {
  isAvailable(cb: Callback<boolean>): void;
  initHealthKit(options: { permissions: { read: string[]; write: string[] } }, cb: (error: unknown) => void): void;
  getDailyStepCountSamples(options: { startDate: string; endDate: string }, cb: Callback<HealthValue[]>): void;
  getLatestWeight(options: { unit: string }, cb: Callback<HealthValue | null>): void;
}

// Read the native module directly: the package's JS wrapper copies it with Object.assign,
// which drops the methods under React Native's interop layer.
const native = (): AppleHealthKit | undefined => {
  const mod = (NativeModules as { AppleHealthKit?: AppleHealthKit }).AppleHealthKit;
  return mod && typeof mod.initHealthKit === 'function' ? mod : undefined;
};

export const healthKit: HealthService = {
  isAvailable() {
    const kit = native();
    if (!kit) return Promise.resolve(false);
    return new Promise((resolve) => kit.isAvailable((error, ok) => resolve(!error && ok)));
  },

  requestPermissions() {
    const kit = native();
    if (!kit) return Promise.resolve(false);
    return new Promise((resolve) =>
      kit.initHealthKit({ permissions: { read: ['StepCount', 'Weight'], write: [] } }, (error) => resolve(!error)),
    );
  },

  async read(days) {
    const kit = native();
    if (!kit) return { days: [], latestWeight: null };
    const start = new Date();
    start.setHours(0, 0, 0, 0);
    start.setDate(start.getDate() - (days - 1));

    const samples = await new Promise<HealthValue[]>((resolve) =>
      kit.getDailyStepCountSamples(
        { startDate: start.toISOString(), endDate: new Date().toISOString() },
        (error, result) => resolve(error ? [] : result),
      ),
    );
    const totals = new Map<string, number>();
    for (const s of samples) {
      const day = dayString(new Date(s.startDate));
      totals.set(day, (totals.get(day) ?? 0) + s.value);
    }

    // HealthKit has no kilogram unit option here, so read grams and convert.
    const weight = await new Promise<HealthValue | null>((resolve) =>
      kit.getLatestWeight({ unit: 'gram' }, (error, result) => resolve(error ? null : result)),
    );

    return {
      days: [...totals].map(([day, steps]) => ({ day, steps: Math.round(steps) })),
      latestWeight: weight?.value
        ? { weight_kg: Math.round(weight.value / 100) / 10, logged_at: new Date(weight.startDate).toISOString() }
        : null,
    };
  },
};
