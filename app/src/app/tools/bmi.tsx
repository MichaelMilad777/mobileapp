import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';

import { calcApi } from '../../api/endpoints';
import { useMe } from '../../api/hooks';
import { Button, Card, Caution, ErrorText, Input, Row, Screen, Stat, Txt } from '../../components/ui';
import { inRange, parseNumber, round1 } from '../../utils/format';

const category = (bmi: number) =>
  bmi < 18.5 ? 'أقل من الطبيعي' : bmi < 25 ? 'وزن طبيعي' : bmi < 30 ? 'وزن زائد' : 'سمنة';

export default function BmiCalculator() {
  const profile = useMe().data?.profile;
  const [weight, setWeight] = useState(profile ? String(profile.weight_kg) : '');
  const [height, setHeight] = useState(profile ? String(profile.height_cm) : '');
  const w = parseNumber(weight);
  const h = parseNumber(height);

  const calc = useMutation({
    mutationFn: async () => {
      const input = {
        weight_kg: w!,
        height_cm: h!,
        age: profile?.age,
        gender: profile?.gender,
        pregnant: profile?.pregnant,
        breastfeeding: profile?.breastfeeding,
        diseases: profile?.diseases,
        daily_medications: profile?.daily_medications,
      };
      const [bmi, ideal] = await Promise.all([calcApi.bmi(input), calcApi.idealWeight(input)]);
      return { bmi, ideal };
    },
  });

  return (
    <Screen>
      <Input label="الوزن (كيلو)" value={weight} onChangeText={(t) => { setWeight(t); calc.reset(); }} keyboardType="decimal-pad" maxLength={6} />
      <Input label="الطول (سم)" value={height} onChangeText={(t) => { setHeight(t); calc.reset(); }} keyboardType="decimal-pad" maxLength={6} />
      <Button title="احسب" loading={calc.isPending} disabled={!inRange(w, 30, 350) || !inRange(h, 100, 230)} onPress={() => calc.mutate()} />
      <ErrorText error={calc.error} />
      {calc.data ? (
        <Card>
          <Row>
            <Stat label="مؤشر كتلة الجسم" value={round1(calc.data.bmi.bmi)} unit={category(calc.data.bmi.bmi)} />
          </Row>
          <Txt>
            الوزن المناسب لطولك: من {round1(calc.data.ideal.min_kg)} لحد {round1(calc.data.ideal.max_kg)} كيلو
          </Txt>
          {calc.data.ideal.devine_kg != null ? <Txt variant="small">وزن مرجعي (معادلة Devine): {round1(calc.data.ideal.devine_kg)} كيلو</Txt> : null}
          <Caution note={calc.data.bmi.caution_note ?? calc.data.ideal.caution_note} />
        </Card>
      ) : null}
    </Screen>
  );
}
