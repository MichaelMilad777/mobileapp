import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

import { trackingApi } from '../api/endpoints';
import { parseDate } from '../utils/format';
import type { HealthService } from './health.types';
import { healthConnect } from './healthConnect';
import { healthKit } from './healthKit';

export type { HealthData, HealthService } from './health.types';

const noop: HealthService = {
  isAvailable: async () => false,
  requestPermissions: async () => false,
  read: async () => ({ days: [], latestWeight: null }),
};

export const health: HealthService = Platform.select({ ios: healthKit, android: healthConnect }) ?? noop;

export const healthName = Platform.OS === 'ios' ? 'Apple Health' : 'Health Connect';

const CONNECTED_KEY = 'health_connected';

export const isHealthConnected = async (): Promise<boolean> =>
  (await SecureStore.getItemAsync(CONNECTED_KEY)) === '1';

export async function connectHealth(): Promise<boolean> {
  if (!(await health.isAvailable()) || !(await health.requestPermissions())) return false;
  await SecureStore.setItemAsync(CONNECTED_KEY, '1');
  return true;
}

export const disconnectHealth = () => SecureStore.deleteItemAsync(CONNECTED_KEY);

/** Uploads the last week of steps, and the newest weight if the server has nothing as recent. */
export async function syncHealth(): Promise<void> {
  if (!(await isHealthConnected()) || !(await health.isAvailable())) return;
  const data = await health.read(7);
  if (data.days.length) await trackingApi.syncSteps(data.days);
  if (data.latestWeight) {
    const sample = data.latestWeight;
    const logs = await trackingApi.weights();
    const newest = Math.max(0, ...logs.map((l) => parseDate(l.logged_at).getTime()));
    // Allow a second of rounding so the same sample is not uploaded twice.
    if (parseDate(sample.logged_at).getTime() > newest + 1000) {
      await trackingApi.addWeight(sample.weight_kg, { source: 'health', logged_at: sample.logged_at });
    }
  }
}
