import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { followupApi } from '../api/endpoints';
import { keys } from '../api/hooks';
import { Toggle } from '../components/Toggle';
import { TierGate } from '../components/Upgrade';
import { Button, Card, ErrorText, Input, QueryState, Row, Screen, Txt } from '../components/ui';
import { formatDate, inRange, parseNumber } from '../utils/format';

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
  const [notes, setNotes] = useState('');

  const weightN = parseNumber(weight);

  const submit = useMutation({
    mutationFn: () =>
      followupApi.create({
        weight_kg: weightN!,
        measurements_changed: changed,
        measurements: null,
        notes: notes.trim(),
      }),
    onSuccess: () => {
      setWeight('');
      setChanged(false);
      setNotes('');
      for (const key of [keys.followups, keys.weights, keys.summary]) void queryClient.invalidateQueries({ queryKey: key });
    },
  });

  return (
    <Screen>
      <Card>
        <Input label="وزنك الجديد (كيلو) - مطلوب" value={weight} onChangeText={setWeight} keyboardType="decimal-pad" maxLength={6} />
        <Row>
          <Toggle value={changed} onValueChange={setChanged} accessibilityLabel="في تغيير في المقاسات" />
          <Txt>في تغيير في المقاسات</Txt>
        </Row>
        <Input label="ملاحظاتك" value={notes} onChangeText={setNotes} multiline maxLength={2000} />
        <ErrorText error={submit.error} />
        {submit.isSuccess ? <Txt>✅ وصلتنا متابعتك، شكراً.</Txt> : null}
        <Button title="إرسال" loading={submit.isPending} disabled={!inRange(weightN, 30, 350)} onPress={() => submit.mutate()} />
      </Card>

      <Txt variant="title">متابعاتك السابقة</Txt>
      {!history.data ? <QueryState query={history} /> : null}
      {history.data?.map((f) => (
        <Card key={f.id}>
          <Txt>
            {formatDate(f.created_at)} - {f.weight_kg} كيلو
          </Txt>
          {f.measurements_changed ? <Txt variant="small">في تغيير في المقاسات</Txt> : null}
          {f.notes ? <Txt variant="small">{f.notes}</Txt> : null}
        </Card>
      ))}
    </Screen>
  );
}
