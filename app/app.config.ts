import type { ConfigContext, ExpoConfig } from 'expo/config';

// Name and bundle identifiers are placeholders until the owner picks the store values.
const APP_ID = process.env.APP_ID ?? 'com.v2project.customerapp';

const HEALTH_TEXT = 'بنقرأ الخطوات والوزن من تطبيق الصحة علشان تتابع تقدمك.';

export default ({ config }: ConfigContext): ExpoConfig => ({
  ...config,
  name: 'رحلتي',
  slug: 'customer-app',
  scheme: 'customerapp',
  version: '1.0.0',
  orientation: 'portrait',
  icon: './assets/icon.png',
  userInterfaceStyle: 'light',
  ios: {
    bundleIdentifier: APP_ID,
    supportsTablet: false,
  },
  android: {
    package: APP_ID,
    adaptiveIcon: {
      backgroundColor: '#E8F4EC',
      foregroundImage: './assets/android-icon-foreground.png',
      backgroundImage: './assets/android-icon-background.png',
      monochromeImage: './assets/android-icon-monochrome.png',
    },
    permissions: ['android.permission.health.READ_STEPS', 'android.permission.health.READ_WEIGHT'],
  },
  plugins: [
    'expo-router',
    'expo-secure-store',
    'expo-font',
    'expo-notifications',
    'expo-web-browser',
    ['expo-localization', { supportsRTL: true, forcesRTL: true }],
    // Health Connect requires Android 8 (API 26) or newer.
    ['expo-build-properties', { android: { minSdkVersion: 26 } }],
    ['react-native-health', { healthSharePermission: HEALTH_TEXT, healthUpdatePermission: HEALTH_TEXT }],
    'react-native-health-connect',
  ],
  extra: {
    apiUrl: process.env.EXPO_PUBLIC_API_URL,
    ...(process.env.EAS_PROJECT_ID ? { eas: { projectId: process.env.EAS_PROJECT_ID } } : {}),
  },
});
