import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';

import { calcApi } from '../../api/endpoints';
import type { Food } from '../../api/types';
import { useFoodSearch } from '../../components/FoodSearch';
import { Button, Card, Caution, ErrorText, Input, QueryState, Screen, Txt } from '../../components/ui';
import { inRange, parseNumber, round1 } from '../../utils/format';

export default function FoodCalories() {
  const { text, setText, foods } = useFoodSearch();
  const [items, setItems] = useState<{ food: Food; grams: string }[]>([]);
  const calc = useMutation({
    mutationFn: () => calcApi.foodCalories(items.map((i) => ({ food_id: i.food.id, grams: parseNumber(i.grams)! }))),
  });

  const update = (next: typeof items) => {
    setItems(next);
    calc.reset();
  };
  const valid = items.length > 0 && items.every((i) => inRange(parseNumber(i.grams), 1, 5000));

  return (
    <Screen>
      <Input label="ضيف أكلة" value={text} onChangeText={setText} placeholder="ابحث بالاسم" />
      {text.trim() ? (
        <Card>
          {!foods.data ? <QueryState query={foods} /> : null}
          {foods.data?.length === 0 ? <Txt variant="muted">مفيش نتائج.</Txt> : null}
          {foods.data?.slice(0, 8).map((f) => (
            <Button
              key={f.id}
              kind="secondary"
              title={`+ ${f.name_ar}`}
              onPress={() => {
                if (!items.some((i) => i.food.id === f.id)) update([...items, { food: f, grams: String(f.serving_grams || 100) }]);
                setText('');
              }}
            />
          ))}
        </Card>
      ) : null}

      {items.map((item) => (
        <Card key={item.food.id}>
          <Txt variant="title">{item.food.name_ar}</Txt>
          <Input
            label="الكمية (جرام)"
            value={item.grams}
            keyboardType="decimal-pad"
            maxLength={6}
            onChangeText={(grams) => update(items.map((i) => (i.food.id === item.food.id ? { ...i, grams } : i)))}
          />
          <Button title="حذف" kind="plain" onPress={() => update(items.filter((i) => i.food.id !== item.food.id))} />
        </Card>
      ))}

      <Button title="احسب المجموع" loading={calc.isPending} disabled={!valid} onPress={() => calc.mutate()} />
      <ErrorText error={calc.error} />
      {calc.data ? (
        <Card>
          <Txt variant="big">{Math.round(calc.data.totals.calories)} سعر</Txt>
          <Txt variant="small">
            بروتين {round1(calc.data.totals.protein_g)} جم • كربوهيدرات {round1(calc.data.totals.carbs_g)} جم • دهون{' '}
            {round1(calc.data.totals.fat_g)} جم • ألياف {round1(calc.data.totals.fiber_g)} جم
          </Txt>
          <Caution note={calc.data.caution_note} />
        </Card>
      ) : null}
    </Screen>
  );
}
