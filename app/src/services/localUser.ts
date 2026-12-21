import * as SecureStore from 'expo-secure-store';

import { disconnectHealth } from './health';

const OWNER_KEY = 'local_user_id';

/** Removes everything on the device that belongs to the signed-in person, apart from the auth tokens. */
export async function clearLocalUserData(): Promise<void> {
  await disconnectHealth().catch(() => {});
}

/** Call on every sign-in: a different account must not inherit the previous one's health opt-in. */
export async function claimDevice(userId: number): Promise<void> {
  const owner = await SecureStore.getItemAsync(OWNER_KEY).catch(() => null);
  if (owner === String(userId)) return;
  await clearLocalUserData();
  await SecureStore.setItemAsync(OWNER_KEY, String(userId));
}
