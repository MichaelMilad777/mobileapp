# Ginger — تطبيق العملاء (Expo)

Android + iOS app for the customer service described in `../docs/SPEC.md`. Arabic, RTL only.

## Run

```bash
npm install
cp .env.example .env          # set EXPO_PUBLIC_API_URL
npx expo start
```

To try it without the real services, run the demo server (`../backend/README.md`, "Local demo") and use the
address it prints. A browser preview also works (`npx expo start --web`): a development aid only, not a
target (tokens are kept in `localStorage`, no health sync or push).

## Environment

| variable | when | meaning |
|---|---|---|
| `EXPO_PUBLIC_API_URL` | required | App server origin, e.g. `https://app.example.com` (`/api/v1` is added by the app). Inlined into the bundle: not a secret. On a real phone use the machine's LAN IP, not `localhost`. |
| `EAS_PROJECT_ID` | builds with push | Needed by `getExpoPushTokenAsync`. |

Release builds block plain `http://` on both platforms; production needs HTTPS.

## Builds

Apple Health / Health Connect need a **development build**; they do not work in Expo Go (the app
hides the feature there). Push notifications also need a build.

```bash
npx expo run:android          # needs Android SDK
npx expo run:ios              # needs macOS + Xcode
# or: npx eas-cli@latest build --profile development
```

`ios/` and `android/` are generated from `app.config.ts`; do not edit them by hand.
In Expo Go, RTL applies from the second launch. Builds are RTL from the first launch.

Before store release:
- Android push needs Firebase (`google-services.json`, `android.googleServicesFile`) and FCM credentials in EAS.
- Health Connect access needs the Play Console health-data declaration and a privacy policy.
- HealthKit needs the capability enabled on the Apple App ID.
- The app is `Ginger` (`com.ds.ginger`, scheme `ginger`), set in `app.config.ts`. The icons are still placeholders.

## Checks

```bash
npm run typecheck
npx expo export --platform android
```

## Layout

- `src/app/` screens (expo-router)
- `src/api/` typed client, token refresh, endpoints, response types
- `src/services/` health (HealthKit / Health Connect, no-op fallback) and push
- `src/components/`, `src/theme.ts`
