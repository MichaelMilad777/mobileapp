import Constants from 'expo-constants';
import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';

import { pushApi } from '../api/endpoints';
import * as SecureStore from './storage';

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: false,
    shouldSetBadge: false,
  }),
});

const TOKEN_KEY = 'push_token';

/** The token last registered from this device, sent with logout so the server forgets it. */
export const getPushToken = (): Promise<string | null> => SecureStore.getItemAsync(TOKEN_KEY).catch(() => null);

/** Best effort: push is optional and must never block the app. */
export async function registerPush(): Promise<void> {
  try {
    // Expo push needs a real iOS / Android device.
    if (Platform.OS === 'web' || !Device.isDevice) return;
    if (Platform.OS === 'android') {
      await Notifications.setNotificationChannelAsync('default', {
        name: 'الإشعارات',
        importance: Notifications.AndroidImportance.DEFAULT,
      });
    }
    let { status } = await Notifications.getPermissionsAsync();
    if (status !== 'granted') ({ status } = await Notifications.requestPermissionsAsync());
    if (status !== 'granted') return;
    const projectId = Constants.expoConfig?.extra?.eas?.projectId ?? Constants.easConfig?.projectId;
    const token = await Notifications.getExpoPushTokenAsync(projectId ? { projectId } : undefined);
    // Stored first: if the response is lost, logout can still unregister it.
    await SecureStore.setItemAsync(TOKEN_KEY, token.data);
    await pushApi.register(token.data, Platform.OS);
  } catch (e) {
    if (__DEV__) console.warn('push registration failed', e);
  }
}
