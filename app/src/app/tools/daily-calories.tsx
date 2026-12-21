import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';

import { calcApi } from '../../api/endpoints';
import { useMe } from '../../api/hooks';
import type { Gender } from '../../api/types';
import { Button, Card, Caution, Chips, ErrorText, Input, Row, Screen, Stat } from '../../components/ui';
import { inRange, parseNumber } from '../../utils/format';

const ACTIVITY = [
  { value: 1.2, label: 'قليل الحركة' },
  { value: 1.375, label: 'نشاط خفيف' },
  { value: 1.55, label: 'نشاط متوسط' },
  { value: 1.725, label: 'نشاط عالي' },
  { value: 1.9, label: 'نشاط عالي جداً' },
];

export default function DailyCalories() {
  const profile = useMe().data?.profile;
  const [age, setAge] = useState(profile ? String(profile.age) : '');
  const [gender, setGender] = useState<Gender | null>(profile?.gender ?? null);
  const [weight, setWeight] = useState(profile ? String(profile.weight_kg) : '');
  const [height, setHeight] = useState(profile ? String(profile.height_cm) : '');
  const [activity, setActivity] = useState<number | null>(null);
  const a = parseNumber(age);
  const w = parseNumber(weight);
  const h = parseNumber(height);

  const calc = useMutation({
    mutationFn: () =>
      calcApi.dailyCalories({
        age: a!,
        gender: gender!,
        weight_kg: w!,
        height_cm: h!,
        activity_factor: activity!,
        pregnant: profile?.pregnant,
        breastfeeding: profile?.breastfeeding,
        diseases: profile?.diseases,
        daily_medications: profile?.daily_medications,
      }),
  });

  const edit = (set: (v: string) => void) => (v: string) => {
    set(v);
    calc.reset();
  };

  return (
    <Screen>
      <Input label="السن" value={age} onChangeText={edit(setAge)} keyboardType="number-pad" maxLength={3} />
      <Chips
        label="النوع"
        value={gender}
        onChange={(g) => { setGender(g); calc.reset(); }}
        options={[
          { value: 'female', label: 'أنثى' },
          { value: 'male', label: 'ذكر' },
        ]}
      />
      <Input label="الوزن (كيلو)" value={weight} onChangeText={edit(setWeight)} keyboardType="decimal-pad" maxLength={6} />
      <Input label="الطول (سم)" value={height} onChangeText={edit(setHeight)} keyboardType="decimal-pad" maxLength={6} />
      <Chips label="مستوى نشاطك" options={ACTIVITY} value={activity} onChange={(v) => { setActivity(v); calc.reset(); }} />
      <Button
        title="احسب"
        loading={calc.isPending}
        disabled={!inRange(a, 10, 100) || !gender || !inRange(w, 30, 350) || !inRange(h, 100, 230) || !activity}
        onPress={() => calc.mutate()}
      />
      <ErrorText error={calc.error} />
      {calc.data ? (
        <Card>
          <Row>
            <Stat label="احتياجك اليومي" value={Math.round(calc.data.daily_need)} unit="سعر" />
            <Stat label="هدف إنقاص الوزن" value={Math.round(calc.data.weight_loss_target)} unit="سعر" />
          </Row>
          <Caution note={calc.data.caution_note} />
        </Card>
      ) : null}
    </Screen>
  );
}
