import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { cycleApi } from '../api/endpoints';
import { keys, useMe } from '../api/hooks';
import type { CycleProfile } from '../api/types';
import { TierGate } from '../components/Upgrade';
import { Button, Card, Caution, Chips, ErrorText, Input, QueryState, Screen, Txt } from '../components/ui';
import { dayString, formatDate, inRange, parseNumber, toAsciiDigits } from '../utils/format';

export default function CycleScreen() {
  const me = useMe();
  if (me.data && me.data.profile?.gender !== 'female') {
    return (
      <Screen>
        <Txt variant="muted">الخدمة دي للسيدات فقط.</Txt>
      </Screen>
    );
  }
  return (
    <TierGate needed="pro" title="الدورة واحتباس المياه">
      <Cycle />
    </TierGate>
  );
}

function Cycle() {
  const profile = useQuery({ queryKey: keys.cycle, queryFn: cycleApi.get });
  const insight = useQuery({ queryKey: keys.cycleInsight, queryFn: cycleApi.insight, enabled: Boolean(profile.data) });
  const [editing, setEditing] = useState(false);

  if (profile.data === undefined) {
    return (
      <Screen>
        <QueryState query={profile} />
      </Screen>
    );
  }
  // First use: ask for the cycle data before showing anything.
  if (!profile.data || editing) return <CycleForm initial={profile.data} onDone={() => setEditing(false)} />;

  return (
    <Screen
      refreshing={insight.isRefetching}
      onRefresh={() => {
        void profile.refetch();
        void insight.refetch();
      }}
    >
      <Card>
        <Txt variant="title">وضعك النهارده</Txt>
        {!insight.data ? <QueryState query={insight} /> : <Txt>{insight.data.text}</Txt>}
        <Caution note={insight.data?.caution_note} />
      </Card>
      <Card>
        <Txt>أول يوم في آخر دورة: {formatDate(profile.data.last_period_start)}</Txt>
        <Txt>طول الدورة: {profile.data.cycle_length_days} يوم</Txt>
        <Txt>مدة الحيض: {profile.data.period_length_days} أيام</Txt>
        <Button title="تعديل" kind="secondary" onPress={() => setEditing(true)} />
      </Card>
    </Screen>
  );
}

const daysAgo = (n: number) => {
  const d = new Date();
  d.setDate(d.getDate() - n);
  return dayString(d);
};

function CycleForm({ initial, onDone }: { initial: CycleProfile | null; onDone: () => void }) {
  const queryClient = useQueryClient();
  const [date, setDate] = useState(initial?.last_period_start ?? '');
  const [cycle, setCycle] = useState(String(initial?.cycle_length_days ?? 28));
  const [period, setPeriod] = useState(String(initial?.period_length_days ?? 5));

  const cleanDate = toAsciiDigits(date).trim();
  const parsed = new Date(`${cleanDate}T00:00:00`);
  const dateOk =
    /^\d{4}-\d{2}-\d{2}$/.test(cleanDate) && !Number.isNaN(parsed.getTime()) && dayString(parsed) === cleanDate && cleanDate <= dayString();
  const cycleN = parseNumber(cycle);
  const periodN = parseNumber(period);

  const save = useMutation({
    mutationFn: () => cycleApi.save({ last_period_start: cleanDate, cycle_length_days: cycleN!, period_length_days: periodN! }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: keys.cycle });
      onDone();
    },
  });

  return (
    <Screen>
      <Txt variant="muted">محتاجين المعلومات دي علشان نوضّحلك إمتى الوزن ممكن يزيد بسبب احتباس المياه.</Txt>
      <Chips
        label="أول يوم في آخر دورة"
        value={date}
        onChange={setDate}
        options={[
          { value: daysAgo(0), label: 'النهارده' },
          { value: daysAgo(7), label: 'من أسبوع' },
          { value: daysAgo(14), label: 'من أسبوعين' },
          { value: daysAgo(21), label: 'من 3 أسابيع' },
        ]}
      />
      <Input label="أو اكتب التاريخ (سنة-شهر-يوم)" value={date} onChangeText={setDate} placeholder={dayString()} maxLength={10} keyboardType="numbers-and-punctuation" />
      <Input label="طول الدورة (يوم)" value={cycle} onChangeText={setCycle} keyboardType="number-pad" maxLength={2} />
      <Input label="مدة الحيض (أيام)" value={period} onChangeText={setPeriod} keyboardType="number-pad" maxLength={2} />
      <ErrorText error={save.error} />
      <Button
        title="حفظ"
        loading={save.isPending}
        disabled={!dateOk || !inRange(cycleN, 20, 45) || !inRange(periodN, 1, 10)}
        onPress={() => save.mutate()}
      />
      {initial ? <Button title="إلغاء" kind="plain" onPress={onDone} /> : null}
    </Screen>
  );
}
