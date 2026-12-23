import { useQuery } from '@tanstack/react-query';
import { router } from 'expo-router';

import { subscriptionsApi } from '../api/endpoints';
import { CRM_PACKAGE_LABEL, keys, TIER_NAMES, useMe } from '../api/hooks';
import type { Subscription } from '../api/types';
import { TierList } from '../components/Upgrade';
import { Card, QueryState, Screen, Txt } from '../components/ui';
import { formatDate } from '../utils/format';

const STATUS: Record<Subscription['status'], string> = {
  awaiting_payment: 'في انتظار الدفع',
  active: 'نشط',
  expired: 'منتهي',
  cancelled: 'ملغي',
};

export default function SubscriptionScreen() {
  const me = useMe();
  const subs = useQuery({ queryKey: keys.subscriptions, queryFn: subscriptionsApi.list });
  return (
    <Screen
      refreshing={subs.isRefetching}
      onRefresh={() => {
        void me.refetch();
        void subs.refetch();
      }}
    >
      <Txt variant="title">باقتك الحالية: {TIER_NAMES[me.data?.tier ?? 'free']}</Txt>
      {me.data?.tier_source === 'crm' ? <Txt variant="small">🎁 {CRM_PACKAGE_LABEL}</Txt> : null}
      <Txt variant="small">الاشتراك شهر ومش بيتجدد تلقائي.</Txt>
      <TierList onChoose={(tier) => router.push({ pathname: '/checkout', params: { tier } })} />

      <Txt variant="title">اشتراكاتي</Txt>
      {!subs.data ? <QueryState query={subs} /> : null}
      {subs.data?.length === 0 ? <Txt variant="muted">لسه مفيش اشتراكات.</Txt> : null}
      {subs.data?.map((s) => (
        <Card key={s.id}>
          <Txt>
            باقة {TIER_NAMES[s.tier]} - {STATUS[s.status]}
          </Txt>
          {s.source === 'crm' ? <Txt variant="small">من طلبك من الشركة</Txt> : null}
          {s.starts_at ? (
            <Txt variant="small">
              من {formatDate(s.starts_at)} لحد {formatDate(s.ends_at)}
            </Txt>
          ) : (
            <Txt variant="small">{formatDate(s.created_at)}</Txt>
          )}
        </Card>
      ))}
    </Screen>
  );
}
