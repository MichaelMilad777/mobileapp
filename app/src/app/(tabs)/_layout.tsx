import Ionicons from '@expo/vector-icons/Ionicons';
import { useQueryClient } from '@tanstack/react-query';
import { Redirect } from 'expo-router';
import { Tabs } from 'expo-router/js-tabs';
import { type ComponentProps, useEffect } from 'react';
import { AppState, type ColorValue, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { keys, useMe } from '../../api/hooks';
import { useAuth } from '../../auth/AuthContext';
import { Button, QueryState, Screen } from '../../components/ui';
import { syncHealth } from '../../services/health';
import { colors, fonts } from '../../theme';

const icon = (name: ComponentProps<typeof Ionicons>['name']) =>
  function TabIcon({ color, size }: { color: ColorValue; size: number }) {
    return <Ionicons name={name} color={color as string} size={size} />;
  };

export default function TabsLayout() {
  const me = useMe();
  const { signOut } = useAuth();
  const queryClient = useQueryClient();
  const insets = useSafeAreaInsets();
  const hasProfile = Boolean(me.data?.profile);

  useEffect(() => {
    if (!hasProfile) return;
    const sync = () =>
      syncHealth()
        .then(() => queryClient.invalidateQueries({ queryKey: keys.summary }))
        .catch(() => {});
    void sync();
    const sub = AppState.addEventListener('change', (state) => {
      if (state === 'active') void sync();
    });
    return () => sub.remove();
  }, [hasProfile, queryClient]);

  if (!me.data) {
    return (
      <View style={{ flex: 1, justifyContent: 'center' }}>
        <Screen>
          <QueryState query={me} />
          {me.error ? <Button title="تسجيل خروج" kind="plain" onPress={() => void signOut()} /> : null}
        </Screen>
      </View>
    );
  }
  if (!me.data.profile) return <Redirect href="/profile-wizard" />;

  return (
    <Tabs
      screenOptions={{
        tabBarActiveTintColor: colors.primaryDark,
        tabBarInactiveTintColor: colors.muted,
        // Cairo is taller than the system font: the default 49pt bar clips the labels.
        tabBarLabelStyle: { fontFamily: fonts.semibold, fontSize: 11, lineHeight: 18 },
        tabBarStyle: { backgroundColor: colors.bg, borderTopColor: colors.border, height: 64 + insets.bottom },
        headerTitleStyle: { fontFamily: fonts.bold, color: colors.text },
        headerStyle: { backgroundColor: colors.bg },
      }}
    >
      <Tabs.Screen name="index" options={{ title: 'الرئيسية', tabBarIcon: icon('home-outline') }} />
      <Tabs.Screen name="tracking" options={{ title: 'التتبع', tabBarIcon: icon('stats-chart-outline') }} />
      <Tabs.Screen name="tools" options={{ title: 'الأدوات', tabBarIcon: icon('calculator-outline') }} />
      <Tabs.Screen name="account" options={{ title: 'حسابي', tabBarIcon: icon('person-outline') }} />
    </Tabs>
  );
}
