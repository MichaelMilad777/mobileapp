import type { ConfigContext, ExpoConfig } from 'expo/config';

// iOS bundle identifier and Android package. Never change after the first store release.
const APP_ID = 'com.ds.ginger';

// iOS permission prompts. The per-language versions are in locales/*.json; keep ar.json in step.
const HEALTH_READ_TEXT = 'بنقرأ خطواتك ووزنك من تطبيق «صحتي» (Apple Health) علشان تتابع تقدمك داخل عالم جينجر. بنحفظهم على سيرفرات الشركة ومش بنستخدمهم في الإعلانات.';
const HEALTH_WRITE_TEXT = 'عالم جينجر بيقرأ الخطوات والوزن بس، ومش بيكتب أي بيانات في تطبيق «صحتي».';

// Expo project id: run `eas init`, then paste the id it prints between the quotes.
const EAS_PROJECT_ID = process.env.EAS_PROJECT_ID || '';

const PRIVACY_URL = 'https://app.doaasohiel.com/legal/privacy';

// Firebase config for Android push: an EAS "file" variable (or a local path). Never committed.
const GOOGLE_SERVICES = process.env.GOOGLE_SERVICES_JSON;

export default ({ config }: ConfigContext): ExpoConfig => ({
  ...config,
  name: 'Ginger World',
  slug: 'ginger',
  scheme: 'ginger',
  version: '1.0.0',
  orientation: 'portrait',
  icon: './assets/icon.png',
  userInterfaceStyle: 'light',
  locales: { ar: './locales/ar.json', en: './locales/en.json' },
  ios: {
    bundleIdentifier: APP_ID,
    supportsTablet: false,
    buildNumber: '1',
    // Only standard HTTPS: no export-compliance questions on each upload.
    config: { usesNonExemptEncryption: false },
    infoPlist: { CFBundleAllowMixedLocalizations: true },
  },
  android: {
    package: APP_ID,
    versionCode: 1,
    ...(GOOGLE_SERVICES ? { googleServicesFile: GOOGLE_SERVICES } : {}),
    adaptiveIcon: {
      backgroundColor: '#2C7653',
      foregroundImage: './assets/android-icon-foreground.png',
      monochromeImage: './assets/android-icon-monochrome.png',
    },
    permissions: ['android.permission.health.READ_STEPS', 'android.permission.health.READ_WEIGHT'],
    // Added by the project template but not used by the app.
    blockedPermissions: [
      'android.permission.SYSTEM_ALERT_WINDOW',
      'android.permission.READ_EXTERNAL_STORAGE',
      'android.permission.WRITE_EXTERNAL_STORAGE',
    ],
  },
  plugins: [
    'expo-router',
    ['expo-secure-store', { faceIDPermission: false }],
    'expo-font',
    ['expo-notifications', { icon: './assets/notification-icon.png', color: '#2C7653' }],
    ['expo-splash-screen', { image: './assets/splash-icon.png', imageWidth: 180, backgroundColor: '#2C7653' }],
    'expo-web-browser',
    ['expo-localization', { supportsRTL: true, forcesRTL: true }],
    // Health Connect requires Android 8 (API 26) or newer.
    ['expo-build-properties', { android: { minSdkVersion: 26 } }],
    // Read only, no background delivery. Adds the HealthKit entitlement and both prompts.
    [
      '@kingstinct/react-native-healthkit',
      { NSHealthShareUsageDescription: HEALTH_READ_TEXT, NSHealthUpdateUsageDescription: HEALTH_WRITE_TEXT, background: false },
    ],
    // Keep before react-native-health-connect (see the plugin).
    ['./plugins/withHealthRationale', { url: PRIVACY_URL }],
    'react-native-health-connect',
  ],
  extra: {
    apiUrl: process.env.EXPO_PUBLIC_API_URL,
    ...(EAS_PROJECT_ID ? { eas: { projectId: EAS_PROJECT_ID } } : {}),
  },
});
