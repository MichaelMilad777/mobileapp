import { I18nManager } from 'react-native';

/** Takes effect from the next launch in Expo Go; builds force it natively via expo-localization. */
export function forceRtl(): void {
  I18nManager.allowRTL(true);
  I18nManager.forceRTL(true);
}
