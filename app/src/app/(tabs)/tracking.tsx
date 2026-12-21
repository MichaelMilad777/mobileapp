import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';

import { trackingApi } from '../../api/endpoints';
import { hasTier, keys, useMe } from '../../api/hooks';
import { StepsCard } from '../../components/Steps';
import { LockedCard } from '../../components/Upgrade';
import { Button, Card, ErrorText, Input, QueryState, Row, Screen, Txt } from '../../components/ui';
import { WaterCard } from '../../components/Water';
import { WeightChart } from '../../components/WeightChart';
import { formatDate, inRange, parseDate, parseNumber } from '../../utils/format';

export default function Tracking() {
  const queryClient = useQueryClient();
  const me = useMe();
  const summary = useQuery({ queryKey: keys.summary, queryFn: trackingApi.summary });
  const weights = useQuery({ queryKey: keys.weights, queryFn: trackingApi.weights });
  const [weight, setWeight] = useState('');
  const value = parseNumber(weight);

  const add = useMutation({
    mutationFn: (kg: number) => trackingApi.addWeight(kg, { source: 'manual' }),
    onSuccess: () => {
      setWeight('');
      void queryClient.invalidateQueries({ queryKey: keys.weights });
      void queryClient.invalidateQueries({ queryKey: keys.summary });
    },
  });

  const recent = [...(weights.data ?? [])]
    .sort((a, b) => parseDate(b.logged_at).getTime() - parseDate(a.logged_at).getTime())
    .slice(0, 5);

  return (
    <Screen
      refreshing={weights.isRefetching}
      onRefresh={() => {
        void weights.refetch();
        void summary.refetch();
      }}
    >
      <Card>
        <Txt variant="title">⚖️ متابعة الوزن</Txt>
        <Input label="وزنك النهارده (كيلو)" value={weight} onChangeText={setWeight} keyboardType="decimal-pad" maxLength={6} />
        <Button title="سجّل الوزن" loading={add.isPending} disabled={!inRange(value, 30, 350)} onPress={() => add.mutate(value!)} />
        <ErrorText error={add.error} />
        {!weights.data ? (
          <QueryState query={weights} />
        ) : (
          <>
            <WeightChart points={weights.data.map((w) => ({ day: w.logged_at, weight_kg: w.weight_kg }))} />
            {recent.map((w) => (
              <Row key={w.id ?? w.logged_at}>
                <Txt variant="small">{formatDate(w.logged_at)}</Txt>
                <Txt>{w.weight_kg} كيلو</Txt>
              </Row>
            ))}
          </>
        )}
      </Card>

      {!summary.data ? (
        <QueryState query={summary} />
      ) : (
        <>
          <WaterCard ml={summary.data.water_ml} />
          <StepsCard steps={summary.data.steps} />
        </>
      )}

      {hasTier(me.data?.effective_tier, 'pro') ? (
        <Card>
          <Txt variant="title">📝 المتابعة الأسبوعية</Txt>
          <Txt variant="small">ابعتلنا وزنك ومقاساتك وملاحظاتك كل أسبوع.</Txt>
          <Button title="املأ المتابعة" onPress={() => router.push('/followup')} />
        </Card>
      ) : (
        <LockedCard title="المتابعة الأسبوعية" needed="pro" />
      )}
    </Screen>
  );
}
