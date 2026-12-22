import { useQuery } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';

import { planApi, trackingApi } from '../../api/endpoints';
import { hasTier, keys, TIER_NAMES, useMe } from '../../api/hooks';
import { StepsCard } from '../../components/Steps';
import { LockedCard, UpgradeSheet } from '../../components/Upgrade';
import { Button, Card, QueryState, Row, Screen, Stat, Txt } from '../../components/ui';
import { WaterCard } from '../../components/Water';
import { dayString, round1 } from '../../utils/format';

export default function Home() {
  const me = useMe();
  const summary = useQuery({ queryKey: keys.summary, queryFn: trackingApi.summary });
  const tier = me.data?.tier ?? 'free';
  const paid = hasTier(tier, 'pro');
  const plan = useQuery({ queryKey: [...keys.plan, dayString()], queryFn: planApi.today, enabled: paid });
  const [upgrade, setUpgrade] = useState(false);

  const done = plan.data?.items.filter((i) => i.checked).length ?? 0;

  return (
    <Screen
      refreshing={summary.isRefetching}
      onRefresh={() => {
        void me.refetch();
        void summary.refetch();
        if (paid) void plan.refetch();
      }}
    >
      <Txt variant="heading">صباح الهمة 🌿</Txt>
      <Txt variant="small">باقتك الحالية: {TIER_NAMES[tier]}</Txt>

      {!summary.data ? (
        <QueryState query={summary} />
      ) : (
        <>
          <Card onPress={() => router.push('/tracking')}>
            <Txt variant="title">⚖️ وزنك</Txt>
            <Row>
              <Stat label="آخر وزن" value={summary.data.last_weight?.weight_kg ?? me.data?.profile?.weight_kg ?? '—'} unit="كيلو" />
              <Stat label="مؤشر الكتلة" value={summary.data.bmi != null ? round1(summary.data.bmi) : '—'} unit="BMI" />
            </Row>
          </Card>
          <WaterCard ml={summary.data.water_today_ml} />
          <StepsCard steps={summary.data.steps_today} />
        </>
      )}

      {paid ? (
        <Card onPress={() => router.push('/plan')}>
          <Txt variant="title">📋 نظام اليوم</Txt>
          {!plan.data ? (
            <QueryState query={plan} />
          ) : plan.data.items.length ? (
            <Txt>
              خلّصت {done} من {plan.data.items.length}
            </Txt>
          ) : (
            <Txt variant="muted">لسه مفيش نظام متسجل. هيظهر بعد تجهيز طلبك.</Txt>
          )}
        </Card>
      ) : (
        <>
          <LockedCard title="نظام اليوم والجرعات" needed="pro" />
          <Card>
            <Txt variant="title">✨ متابعة حقيقية توصلك لهدفك</Txt>
            <Txt variant="small">نظام يومي، متابعة أسبوعية، ودعم من فريقنا مع طرد يوصلك لحد البيت.</Txt>
            <Button title="شوف الباقات" onPress={() => setUpgrade(true)} />
          </Card>
          <UpgradeSheet visible={upgrade} onClose={() => setUpgrade(false)} />
        </>
      )}
    </Screen>
  );
}
