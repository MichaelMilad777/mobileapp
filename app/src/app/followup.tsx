import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Switch } from 'react-native';

import { followupApi } from '../api/endpoints';
import { keys } from '../api/hooks';
import type { Measurements } from '../api/types';
import { TierGate } from '../components/Upgrade';
import { Button, Card, ErrorText, Input, QueryState, Row, Screen, Txt } from '../components/ui';
import { colors } from '../theme';
import { formatDate, inRange, parseNumber } from '../utils/format';

const FIELDS: { key: keyof Measurements; label: string }[] = [
  { key: 'waist_cm', label: 'الوسط (سم)' },
  { key: 'hips_cm', label: 'الأرداف (سم)' },
  { key: 'chest_cm', label: 'الصدر (سم)' },
  { key: 'arm_cm', label: 'الذراع (سم)' },
  { key: 'thigh_cm', label: 'الفخذ (سم)' },
];

export default function FollowupScreen() {
  return (
    <TierGate needed="pro" title="المتابعة الأسبوعية">
      <FollowupForm />
    </TierGate>
  );
}

function FollowupForm() {
  const queryClient = useQueryClient();
  const history = useQuery({ queryKey: keys.followups, queryFn: followupApi.list });
  const [weight, setWeight] = useState('');
  const [changed, setChanged] = useState(false);
  const [values, setValues] = useState<Partial<Record<keyof Measurements, string>>>({});
  const [notes, setNotes] = useState('');

  const weightN = parseNumber(weight);
  const filled = FIELDS.filter((f) => changed && values[f.key]?.trim());
  const measurementsOk = filled.every((f) => inRange(parseNumber(values[f.key]!), 10, 250));

  const submit = useMutation({
    mutationFn: () => {
      const measurements: Measurements = {};
      for (const f of filled) measurements[f.key] = parseNumber(values[f.key]!)!;
      return followupApi.create({
        weight_kg: weightN!,
        measurements_changed: changed,
        measurements: changed ? measurements : null,
        notes: notes.trim(),
      });
    },
    onSuccess: () => {
      setWeight('');
      setChanged(false);
      setValues({});
      setNotes('');
      for (const key of [keys.followups, keys.weights, keys.summary]) void queryClient.invalidateQueries({ queryKey: key });
    },
  });

  return (
    <Screen>
      <Card>
        <Input label="وزنك الجديد (كيلو) - مطلوب" value={weight} onChangeText={setWeight} keyboardType="decimal-pad" maxLength={6} />
        <Row>
          <Switch value={changed} onValueChange={setChanged} trackColor={{ true: colors.primary }} accessibilityLabel="في تغيير في المقاسات" />
          <Txt>في تغيير في المقاسات</Txt>
        </Row>
        {changed
          ? FIELDS.map((f) => (
              <Input
                key={f.key}
                label={`${f.label} - اختياري`}
                value={values[f.key] ?? ''}
                onChangeText={(t) => setValues((v) => ({ ...v, [f.key]: t }))}
                keyboardType="decimal-pad"
                maxLength={6}
              />
            ))
          : null}
        <Input label="ملاحظاتك" value={notes} onChangeText={setNotes} multiline maxLength={2000} />
        <ErrorText error={submit.error ?? (measurementsOk ? null : 'راجع المقاسات اللي كتبتها.')} />
        {submit.isSuccess ? <Txt>✅ وصلتنا متابعتك، شكراً.</Txt> : null}
        <Button title="إرسال" loading={submit.isPending} disabled={!inRange(weightN, 30, 350) || !measurementsOk} onPress={() => submit.mutate()} />
      </Card>

      <Txt variant="title">متابعاتك السابقة</Txt>
      {!history.data ? <QueryState query={history} /> : null}
      {history.data?.map((f) => (
        <Card key={f.id}>
          <Txt>
            {formatDate(f.created_at)} - {f.weight_kg} كيلو
          </Txt>
          {f.notes ? <Txt variant="small">{f.notes}</Txt> : null}
        </Card>
      ))}
    </Screen>
  );
}
