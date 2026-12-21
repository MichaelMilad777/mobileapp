import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { planApi } from '../api/endpoints';
import { keys } from '../api/hooks';
import type { Plan } from '../api/types';
import { TierGate } from '../components/Upgrade';
import { Card, Checkbox, ErrorText, QueryState, Screen, Txt } from '../components/ui';
import { dayString } from '../utils/format';

export default function PlanScreen() {
  return (
    <TierGate needed="pro" title="نظام اليوم والجرعات">
      <TodayPlan />
    </TierGate>
  );
}

function TodayPlan() {
  const day = dayString();
  const key = [...keys.plan, day];
  const queryClient = useQueryClient();
  const plan = useQuery({ queryKey: key, queryFn: planApi.today });

  const check = useMutation({
    // The server's day, not the phone's: it rejects a day that is still in the future in Cairo.
    mutationFn: ({ item, checked }: { item: string; checked: boolean }) => planApi.check(plan.data!.day, item, checked),
    onMutate: async ({ item, checked }) => {
      await queryClient.cancelQueries({ queryKey: key });
      queryClient.setQueryData<Plan>(key, (old) =>
        old && { ...old, items: old.items.map((i) => (i.item_key === item ? { ...i, checked } : i)) },
      );
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: key }),
  });

  const items = [...(plan.data?.items ?? [])].sort((a, b) => (a.time_slots[0] ?? '').localeCompare(b.time_slots[0] ?? ''));

  return (
    <Screen refreshing={plan.isRefetching} onRefresh={() => void plan.refetch()}>
      {!plan.data ? <QueryState query={plan} /> : null}
      {plan.data && !items.length ? <Txt variant="muted">لسه مفيش نظام متسجل. هيظهر بعد تجهيز طلبك.</Txt> : null}
      <ErrorText error={check.error} />
      {items.map((item) => (
        <Card key={item.item_key}>
          {item.time_slots.length ? <Txt variant="small">⏰ {item.time_slots.join(' • ')}</Txt> : null}
          <Txt variant="title">{item.product_name}</Txt>
          {item.dose ? <Txt>الجرعة: {item.dose}</Txt> : null}
          {item.instructions ? <Txt variant="small">{item.instructions}</Txt> : null}
          <Checkbox
            checked={Boolean(item.checked)}
            label={item.checked ? 'تم' : 'علّم إنك أخدتها'}
            onChange={(checked) => check.mutate({ item: item.item_key, checked })}
          />
        </Card>
      ))}
    </Screen>
  );
}
