import { Cairo_400Regular, Cairo_600SemiBold, Cairo_700Bold, useFonts } from '@expo-google-fonts/cairo';
import { focusManager, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import * as Notifications from 'expo-notifications';
import { SplashScreen, Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import { AppState, I18nManager } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { ApiError } from '../api/client';
import { AuthProvider, useAuth } from '../auth/AuthContext';
import { RenewalModal } from '../components/RenewalModal';
import { registerPush } from '../services/push';
import { colors, fonts } from '../theme';

// Takes effect from the next launch in Expo Go; builds force it natively via expo-localization.
I18nManager.allowRTL(true);
I18nManager.forceRTL(true);

void SplashScreen.preventAutoHideAsync();

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      // Client errors (validation, tier gating) will not succeed on retry.
      retry: (count, error) => !(error instanceof ApiError && error.status >= 400) && count < 2,
    },
  },
});

export default function RootLayout() {
  const [fontsLoaded, fontError] = useFonts({ Cairo_400Regular, Cairo_600SemiBold, Cairo_700Bold });

  useEffect(() => {
    const sub = AppState.addEventListener('change', (state) => focusManager.setFocused(state === 'active'));
    return () => sub.remove();
  }, []);

  if (!fontsLoaded && !fontError) return null;

  return (
    <SafeAreaProvider>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <Navigation />
        </AuthProvider>
      </QueryClientProvider>
    </SafeAreaProvider>
  );
}

function Navigation() {
  const { status } = useAuth();
  const signedIn = status === 'signedIn';

  useEffect(() => {
    if (status !== 'loading') void SplashScreen.hideAsync();
    if (status === 'signedIn') void registerPush();
  }, [status]);

  useEffect(() => {
    // Any push means something changed on the server.
    const sub = Notifications.addNotificationReceivedListener(() => void queryClient.invalidateQueries());
    return () => sub.remove();
  }, []);

  if (status === 'loading') return null;

  return (
    <>
      <StatusBar style="dark" />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: colors.bg },
          headerTitleStyle: { fontFamily: fonts.bold },
          headerTintColor: colors.primaryDark,
          headerBackButtonDisplayMode: 'minimal',
          contentStyle: { backgroundColor: colors.bg },
        }}
      >
        <Stack.Protected guard={!signedIn}>
          <Stack.Screen name="login" options={{ headerShown: false }} />
        </Stack.Protected>
        <Stack.Protected guard={signedIn}>
          <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
          <Stack.Screen name="profile-wizard" options={{ title: 'بياناتك' }} />
          <Stack.Screen name="history" options={{ title: 'سجل بياناتي' }} />
          <Stack.Screen name="delete-account" options={{ title: 'حذف الحساب' }} />
          <Stack.Screen name="subscription" options={{ title: 'اشتراكي' }} />
          <Stack.Screen name="checkout" options={{ title: 'الدفع' }} />
          <Stack.Screen name="plan" options={{ title: 'نظام اليوم' }} />
          <Stack.Screen name="followup" options={{ title: 'المتابعة الأسبوعية' }} />
          <Stack.Screen name="requests" options={{ title: 'طلباتي وشكاوي' }} />
          <Stack.Screen name="chat" options={{ title: 'الدعم' }} />
          <Stack.Screen name="cycle" options={{ title: 'الدورة واحتباس المياه' }} />
          <Stack.Screen name="tools/bmi" options={{ title: 'الوزن المثالي و BMI' }} />
          <Stack.Screen name="tools/daily-calories" options={{ title: 'احتياجك اليومي' }} />
          <Stack.Screen name="tools/food-calories" options={{ title: 'حاسبة سعرات الأكل' }} />
          <Stack.Screen name="tools/foods" options={{ title: 'دليل الأكلات' }} />
          <Stack.Screen name="tools/meals" options={{ title: 'بدائل الوجبات' }} />
        </Stack.Protected>
      </Stack>
      {signedIn ? <RenewalModal /> : null}
    </>
  );
}
