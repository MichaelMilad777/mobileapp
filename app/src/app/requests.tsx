import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { requestsApi } from '../api/endpoints';
import { keys, useMe } from '../api/hooks';
import type { RequestKind, SupportRequest } from '../api/types';
import { TierGate } from '../components/Upgrade';
import { Button, Card, Chips, ErrorText, Input, QueryState, Screen, Txt } from '../components/ui';
import { formatDateTime } from '../utils/format';

const KINDS: { value: RequestKind; label: string }[] = [
  { value: 'request', label: 'طلب' },
  { value: 'complaint', label: 'شكوى' },
  { value: 'inquiry', label: 'استفسار' },
];

const STATUS: Record<SupportRequest['status'], string> = { open: 'قيد المراجعة', answered: 'تم الرد', closed: 'مقفول' };

export default function RequestsScreen() {
  return (
    <TierGate needed="pro" title="طلباتي وشكاوي">
      <Requests />
    </TierGate>
  );
}

function Requests() {
  const queryClient = useQueryClient();
  const limited = useMe().data?.tier === 'pro';
  const requests = useQuery({ queryKey: keys.requests, queryFn: requestsApi.list });
  const [kind, setKind] = useState<RequestKind>('inquiry');
  const [body, setBody] = useState('');

  const submit = useMutation({
    mutationFn: () => requestsApi.create(kind, body.trim()),
    onSuccess: () => {
      setBody('');
      void queryClient.invalidateQueries({ queryKey: keys.requests });
    },
  });

  return (
    <Screen refreshing={requests.isRefetching} onRefresh={() => void requests.refetch()}>
      <Card>
        <Txt variant="small">
          {limited ? 'تقدر تبعت طلب واحد كل 7 أيام، وهنرد عليك خلال 24 ساعة.' : 'ابعتلنا في أي وقت، وهنرد عليك خلال 24 ساعة.'}
        </Txt>
        <Chips label="النوع" options={KINDS} value={kind} onChange={setKind} />
        <Input label="اكتب التفاصيل" value={body} onChangeText={setBody} multiline maxLength={2000} />
        {/* The weekly-limit message comes from the API. */}
        <ErrorText error={submit.error} />
        {submit.isSuccess ? <Txt>✅ تم الإرسال.</Txt> : null}
        <Button title="إرسال" loading={submit.isPending} disabled={!body.trim()} onPress={() => submit.mutate()} />
      </Card>

      {!requests.data ? <QueryState query={requests} /> : null}
      {requests.data?.map((r) => (
        <Card key={r.id}>
          <Txt variant="small">
            {KINDS.find((k) => k.value === r.kind)?.label} • {STATUS[r.status]} • {formatDateTime(r.created_at)}
          </Txt>
          <Txt>{r.body}</Txt>
          {r.staff_reply ? (
            <Card>
              <Txt variant="small">رد الدعم {r.replied_at ? `- ${formatDateTime(r.replied_at)}` : ''}</Txt>
              <Txt>{r.staff_reply}</Txt>
            </Card>
          ) : null}
        </Card>
      ))}
    </Screen>
  );
}
