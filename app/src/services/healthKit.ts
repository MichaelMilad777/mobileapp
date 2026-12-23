import { Platform } from 'react-native';

import { dayString } from '../utils/format';
import type { HealthService } from './health.types';

type HealthKit = typeof import('@kingstinct/react-native-healthkit');

const STEPS = 'HKQuantityTypeIdentifierStepCount';
const WEIGHT = 'HKQuantityTypeIdentifierBodyMass';

// Loaded lazily: importing the package throws where the native module is not built in.
function load(): HealthKit | null {
  if (Platform.OS !== 'ios') return null;
  try {
    return require('@kingstinct/react-native-healthkit') as HealthKit;
  } catch {
    return null;
  }
}

export const healthKit: HealthService = {
  async isAvailable() {
    const hk = load();
    if (!hk) return false;
    try {
      return hk.isHealthDataAvailable();
    } catch {
      return false;
    }
  },

  async requestPermissions() {
    const hk = load();
    if (!hk) return false;
    try {
      return await hk.requestAuthorization({ toRead: [STEPS, WEIGHT] });
    } catch {
      return false;
    }
  },

  async read(days) {
    const hk = load();
    if (!hk) return { days: [], latestWeight: null };
    const start = new Date();
    start.setHours(0, 0, 0, 0);
    start.setDate(start.getDate() - (days - 1));

    const totals: { day: string; steps: number }[] = [];
    try {
      const buckets = await hk.queryStatisticsCollectionForQuantity(
        STEPS,
        ['cumulativeSum'],
        start, // anchor: buckets begin at local midnight
        { day: 1 },
        { filter: { date: { startDate: start, endDate: new Date() } }, unit: 'count' },
      );
      for (const bucket of buckets) {
        if (bucket.startDate && bucket.sumQuantity) {
          totals.push({ day: dayString(bucket.startDate), steps: Math.round(bucket.sumQuantity.quantity) });
        }
      }
    } catch {
      // steps could not be read
    }

    let latestWeight = null;
    try {
      const sample = await hk.getMostRecentQuantitySample(WEIGHT, 'kg');
      if (sample) {
        latestWeight = {
          weight_kg: Math.round(sample.quantity * 10) / 10,
          logged_at: sample.startDate.toISOString(),
        };
      }
    } catch {
      // weight could not be read
    }

    return { days: totals, latestWeight };
  },
};
