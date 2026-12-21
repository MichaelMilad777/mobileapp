import { useState } from 'react';

import { useFoodSearch } from '../../components/FoodSearch';
import { Card, Chips, Input, QueryState, Screen, Txt } from '../../components/ui';

export default function Foods() {
  const { text, setText, foods } = useFoodSearch();
  const [category, setCategory] = useState('');
  const categories = [...new Set((foods.data ?? []).map((f) => f.category).filter(Boolean))];
  const shown = (foods.data ?? []).filter((f) => !category || f.category === category);

  return (
    <Screen>
      <Input label="ابحث عن أكلة" value={text} onChangeText={(t) => { setText(t); setCategory(''); }} placeholder="مثلاً: تفاح" />
      {categories.length > 1 ? (
        <Chips value={category} onChange={setCategory} options={[{ value: '', label: 'الكل' }, ...categories.map((c) => ({ value: c, label: c }))]} />
      ) : null}
      {!foods.data ? <QueryState query={foods} /> : null}
      {foods.data && !shown.length ? <Txt variant="muted">مفيش نتائج.</Txt> : null}
      {shown.map((f) => (
        <Card key={f.id}>
          <Txt variant="title">{f.name_ar}</Txt>
          <Txt variant="small">
            {f.serving_desc ? `${f.serving_desc} ` : ''}({f.serving_grams ?? 100} جم)
          </Txt>
          <Txt>{f.calories} سعر</Txt>
          <Txt variant="small">
            بروتين {f.protein_g} جم • كربوهيدرات {f.carbs_g} جم • دهون {f.fat_g} جم • ألياف {f.fiber_g} جم
          </Txt>
        </Card>
      ))}
    </Screen>
  );
}
