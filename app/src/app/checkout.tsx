import { useMutation, useQueryClient } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import * as WebBrowser from 'expo-web-browser';
import { useEffect, useRef, useState } from 'react';

import { API_ORIGIN } from '../api/client';
import { getMe, subscriptionsApi } from '../api/endpoints';
import { keys, TIER_NAMES, useTiers } from '../api/hooks';
import type { CheckoutResult, PaymentMethod, Tier } from '../api/types';
import { Button, Card, Chips, ErrorText, Loading, Screen, Txt } from '../components/ui';

const METHODS: { value: PaymentMethod; label: string }[] = [
  { value: 'vodafone_cash', label: 'فودافون كاش' },
  { value: 'instapay', label: 'إنستاباي' },
  { value: 'fawaterk', label: 'فواتيرك (كارت / محفظة)' },
];

const POLL_MS = 4000;
const POLL_TRIES = 15;

type Phase = 'choose' | 'checking' | 'paid' | 'waiting';

export default function Checkout() {
  const { tier: param } = useLocalSearchParams<{ tier?: string }>();
  const tiers = useTiers();
  const queryClient = useQueryClient();
  const [tier, setTier] = useState<Tier>((param as Tier) || 'pro');
  const [method, setMethod] = useState<PaymentMethod | null>(null);
  const [phase, setPhase] = useState<Phase>('choose');
  const [order, setOrder] = useState<CheckoutResult | null>(null);
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  const poll = async (subscriptionId: number) => {
    setPhase('checking');
    for (let i = 0; i < POLL_TRIES && alive.current; i++) {
      try {
        const me = await getMe();
        if (me.active_subscriptions.some((s) => s.id === subscriptionId && s.status !== 'awaiting_payment')) {
          queryClient.setQueryData(keys.me, me);
          void queryClient.invalidateQueries();
          if (alive.current) setPhase('paid');
          return;
        }
      } catch {
        // keep polling through a temporary network error
      }
      await new Promise((resolve) => setTimeout(resolve, POLL_MS));
    }
    void queryClient.invalidateQueries({ queryKey: keys.subscriptions });
    if (alive.current) setPhase('waiting');
  };

  const pay = async (result: CheckoutResult) => {
    // A relative payment link is resolved against the API server.
    const url = result.payment_url.startsWith('/') ? `${API_ORIGIN}${result.payment_url}` : result.payment_url;
    await WebBrowser.openBrowserAsync(url);
    // Android resolves as soon as the browser opens; polling covers the time the user spends there.
    await poll(result.subscription_id);
  };

  const checkout = useMutation({
    mutationFn: async () => {
      const result = await subscriptionsApi.checkout(tier, method!);
      setOrder(result);
      await pay(result);
    },
  });

  const price = tiers.data?.find((t) => t.tier === tier)?.price;

  if (phase === 'paid') {
    return (
      <Screen>
        <Card>
          <Txt variant="title">🎉 تم تفعيل باقتك</Txt>
          <Txt>هنجهّز طلبك ونبلغك أول ما يتشحن.</Txt>
          <Button title="تمام" onPress={() => router.dismissTo('/')} />
        </Card>
      </Screen>
    );
  }

  return (
    <Screen>
      <Chips
        label="الباقة"
        value={tier}
        onChange={(t) => {
          setTier(t);
          setOrder(null);
          setPhase('choose');
        }}
        options={(['pro', 'plus', 'vip'] as const).map((t) => ({ value: t, label: TIER_NAMES[t] }))}
      />
      {price != null ? <Txt variant="big">{price} ج</Txt> : null}
      <Chips
        label="طريقة الدفع"
        value={method}
        onChange={(m) => {
          setMethod(m);
          setOrder(null);
          setPhase('choose');
        }}
        options={METHODS}
      />
      <ErrorText error={checkout.error} />

      {phase === 'checking' ? (
        <Card>
          <Txt>بنتأكد من الدفع... لو لسه ما دفعتش كمّل في صفحة الدفع.</Txt>
          <Loading />
        </Card>
      ) : null}
      {phase === 'waiting' ? (
        <Card>
          <Txt>لسه ماوصلناش تأكيد الدفع. لو دفعت، الباقة هتتفعل أول ما يتأكد وهيوصلك إشعار.</Txt>
          <Button title="تحقق تاني" onPress={() => order && void poll(order.subscription_id)} />
        </Card>
      ) : null}

      {order ? (
        // Reuse the same order so a second tap does not create a duplicate.
        <Button title="افتح صفحة الدفع تاني" kind="secondary" disabled={phase === 'checking'} onPress={() => void pay(order).catch(() => setPhase('waiting'))} />
      ) : (
        <Button title="ادفع دلوقتي" disabled={!method} loading={checkout.isPending} onPress={() => checkout.mutate()} />
      )}
    </Screen>
  );
}
