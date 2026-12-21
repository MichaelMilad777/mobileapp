import { useMutation, useQueryClient } from '@tanstack/react-query';

import { trackingApi } from '../api/endpoints';
import { keys } from '../api/hooks';
import { Button, Card, ErrorText, Row, Txt } from './ui';

export function WaterCard({ ml }: { ml: number }) {
  const queryClient = useQueryClient();
  const add = useMutation({
    mutationFn: trackingApi.addWater,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.summary }),
  });
  return (
    <Card>
      <Txt variant="title">💧 المياه النهارده</Txt>
      <Txt variant="big">{ml} مل</Txt>
      <Row>
        {[200, 330, 500].map((amount) => (
          <Button key={amount} title={`+ ${amount} مل`} kind="secondary" disabled={add.isPending} onPress={() => add.mutate(amount)} />
        ))}
      </Row>
      <ErrorText error={add.error} />
    </Card>
  );
}
