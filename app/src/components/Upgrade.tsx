import { router } from 'expo-router';
import { type ReactNode, useState } from 'react';
import { ScrollView, StyleSheet } from 'react-native';

import { hasTier, TIER_NAMES, useMe, useTiers } from '../api/hooks';
import type { Tier } from '../api/types';
import { colors, spacing } from '../theme';
import { Button, Card, QueryState, Screen, Sheet, Txt } from './ui';

export function TierList({ onChoose }: { onChoose: (tier: Tier) => void }) {
  const tiers = useTiers();
  const current = useMe().data?.effective_tier ?? 'free';
  if (!tiers.data) return <QueryState query={tiers} />;
  return (
    <>
      {tiers.data
        .filter((t) => t.tier !== 'free')
        .map((t) => (
          <Card key={t.tier} style={t.tier === current ? styles.current : undefined}>
            <Txt variant="title">
              {t.name ?? `باقة ${TIER_NAMES[t.tier]}`} - {t.price} ج / شهر
            </Txt>
            {t.features.map((f) => (
              <Txt key={f} variant="small">
                • {f}
              </Txt>
            ))}
            <Button
              title={t.tier === current ? 'جدّد الاشتراك' : `اشترك في ${TIER_NAMES[t.tier]}`}
              onPress={() => onChoose(t.tier)}
            />
          </Card>
        ))}
    </>
  );
}

export function UpgradeSheet({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  return (
    <Sheet visible={visible} onClose={onClose} title="اختار الباقة المناسبة ليك">
      <ScrollView contentContainerStyle={styles.list}>
        <TierList
          onChoose={(tier) => {
            onClose();
            router.push({ pathname: '/checkout', params: { tier } });
          }}
        />
      </ScrollView>
    </Sheet>
  );
}

export function LockedCard({ title, needed }: { title: string; needed: Tier }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Card onPress={() => setOpen(true)} style={styles.locked}>
        <Txt variant="title">🔒 {title}</Txt>
        <Txt variant="small">متاحة من باقة {TIER_NAMES[needed]}. اضغط علشان تشوف الباقات.</Txt>
      </Card>
      <UpgradeSheet visible={open} onClose={() => setOpen(false)} />
    </>
  );
}

/** Renders `children` only when the user's tier allows it; otherwise the upgrade card. */
export function TierGate({ needed, title, children }: { needed: Tier; title: string; children: ReactNode }) {
  const me = useMe();
  if (!me.data) {
    return (
      <Screen>
        <QueryState query={me} />
      </Screen>
    );
  }
  if (!hasTier(me.data.effective_tier, needed)) {
    return (
      <Screen>
        <LockedCard title={title} needed={needed} />
      </Screen>
    );
  }
  return <>{children}</>;
}

const styles = StyleSheet.create({
  list: { gap: spacing.md },
  current: { borderColor: colors.primary, borderWidth: 2 },
  locked: { backgroundColor: colors.warnSoft },
});
