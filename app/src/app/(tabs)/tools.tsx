import { router } from 'expo-router';

import { Card, Screen, Txt } from '../../components/ui';

const TOOLS = [
  { href: '/tools/bmi', title: '⚖️ الوزن المثالي و BMI', body: 'اعرف مؤشر كتلة جسمك والوزن المناسب لطولك.' },
  { href: '/tools/daily-calories', title: '🔥 احتياجك اليومي من السعرات', body: 'حسب سنك ووزنك وطولك ونشاطك.' },
  { href: '/tools/food-calories', title: '🧮 حاسبة سعرات الأكل', body: 'اختار الأكلات والكميات واعرف المجموع.' },
  { href: '/tools/foods', title: '🍎 دليل الأكلات', body: 'السعرات والقيم الغذائية للأطعمة والفواكه.' },
  { href: '/tools/meals', title: '🥗 بدائل الوجبات', body: 'بدّل وجبتك من غير ما تخرج عن نظامك.' },
] as const;

export default function Tools() {
  return (
    <Screen>
      {TOOLS.map((tool) => (
        <Card key={tool.href} onPress={() => router.push(tool.href)}>
          <Txt variant="title">{tool.title}</Txt>
          <Txt variant="small">{tool.body}</Txt>
        </Card>
      ))}
    </Screen>
  );
}
