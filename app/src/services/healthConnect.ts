import { dayString } from '../utils/format';
import type { HealthService } from './health.types';

type HealthConnect = typeof import('react-native-health-connect');

// Loaded lazily: importing the package throws where the native module is not built in.
function load(): HealthConnect | null {
  try {
    return require('react-native-health-connect') as HealthConnect;
  } catch {
    return null;
  }
}

export const healthConnect: HealthService = {
  async isAvailable() {
    const hc = load();
    if (!hc) return false;
    try {
      return (await hc.getSdkStatus()) === hc.SdkAvailabilityStatus.SDK_AVAILABLE;
    } catch {
      return false;
    }
  },

  async requestPermissions() {
    const hc = load();
    if (!hc) return false;
    try {
      await hc.initialize();
      const granted = await hc.requestPermission([
        { accessType: 'read', recordType: 'Steps' },
        { accessType: 'read', recordType: 'Weight' },
      ]);
      return granted.length > 0;
    } catch {
      return false;
    }
  },

  async read(days) {
    const hc = load();
    if (!hc) return { days: [], latestWeight: null };
    await hc.initialize();

    const totals: { day: string; steps: number }[] = [];
    for (let i = days - 1; i >= 0; i--) {
      const start = new Date();
      start.setHours(0, 0, 0, 0);
      start.setDate(start.getDate() - i);
      const end = new Date(start);
      end.setDate(end.getDate() + 1);
      try {
        const result = await hc.aggregateRecord({
          recordType: 'Steps',
          timeRangeFilter: { operator: 'between', startTime: start.toISOString(), endTime: end.toISOString() },
        });
        if (result.COUNT_TOTAL > 0) totals.push({ day: dayString(start), steps: result.COUNT_TOTAL });
      } catch {
        break; // steps permission not granted
      }
    }

    let latestWeight = null;
    try {
      const since = new Date();
      since.setDate(since.getDate() - 30);
      const { records } = await hc.readRecords('Weight', {
        timeRangeFilter: { operator: 'between', startTime: since.toISOString(), endTime: new Date().toISOString() },
        ascendingOrder: false,
        pageSize: 1,
      });
      const newest = records[0];
      if (newest) {
        latestWeight = {
          weight_kg: Math.round(newest.weight.inKilograms * 10) / 10,
          logged_at: new Date(newest.time).toISOString(),
        };
      }
    } catch {
      // weight permission not granted
    }

    return { days: totals, latestWeight };
  },
};
