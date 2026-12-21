import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { contentApi } from '../../api/endpoints';
import { Card, Chips, QueryState, Screen, Txt } from '../../components/ui';

export default function Meals() {
  const meals = useQuery({ queryKey: ['meals'], queryFn: contentApi.mealAlternatives });
  const [group, setGroup] = useState<string | null>(null);
  const groups = [...new Set((meals.data ?? []).map((m) => m.group_name_ar))];
  const current = group ?? groups[0] ?? null;

  return (
    <Screen refreshing={meals.isRefetching} onRefresh={() => void meals.refetch()}>
      {!meals.data ? <QueryState query={meals} /> : null}
      {meals.data?.length === 0 ? <Txt variant="muted">لسه مفيش بدائل مضافة.</Txt> : null}
      <Chips value={current} onChange={setGroup} options={groups.map((g) => ({ value: g, label: g }))} />
      {meals.data
        ?.filter((m) => m.group_name_ar === current)
        .map((m) => (
          <Card key={m.id}>
            <Txt variant="title">{m.item_name_ar}</Txt>
            {m.portion_desc ? <Txt variant="small">{m.portion_desc}</Txt> : null}
            {m.calories != null ? <Txt>{m.calories} سعر</Txt> : null}
          </Card>
        ))}
    </Screen>
  );
}
