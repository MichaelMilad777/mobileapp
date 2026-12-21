import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { keys } from '../api/hooks';
import { connectHealth, disconnectHealth, health, healthName, isHealthConnected, syncHealth } from '../services/health';
import { Button, Card, ErrorText, Txt } from './ui';

export function StepsCard({ steps }: { steps: number }) {
  const queryClient = useQueryClient();
  const state = useQuery({
    queryKey: ['health'],
    queryFn: async () => ({ available: await health.isAvailable(), connected: await isHealthConnected() }),
  });
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ['health'] });
    void queryClient.invalidateQueries({ queryKey: keys.summary });
    void queryClient.invalidateQueries({ queryKey: keys.weights });
  };
  const connect = useMutation({
    mutationFn: async () => {
      if (!(await connectHealth())) return false;
      await syncHealth();
      return true;
    },
    onSettled: refresh,
  });
  const disconnect = useMutation({ mutationFn: disconnectHealth, onSettled: refresh });

  return (
    <Card>
      <Txt variant="title">👟 خطوات النهارده</Txt>
      <Txt variant="big">{steps}</Txt>
      {!state.data ? null : !state.data.available ? (
        <Txt variant="small">ربط {healthName} مش متاح على الجهاز ده.</Txt>
      ) : state.data.connected ? (
        <Button title={`إيقاف المزامنة مع ${healthName}`} kind="plain" onPress={() => disconnect.mutate()} />
      ) : (
        <Button title={`اربط بـ ${healthName}`} kind="secondary" loading={connect.isPending} onPress={() => connect.mutate()} />
      )}
      {connect.data === false ? <ErrorText error="ماقدرناش نوصل للبيانات. راجع صلاحيات التطبيق وجرّب تاني." /> : null}
      <ErrorText error={connect.error} />
    </Card>
  );
}
