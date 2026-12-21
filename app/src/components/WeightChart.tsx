import { useState } from 'react';
import { View } from 'react-native';
import Svg, { Circle, Line, Polyline, Text as SvgText } from 'react-native-svg';

import { colors, fonts, spacing } from '../theme';
import { parseDate, round1 } from '../utils/format';
import { Txt } from './ui';

const HEIGHT = 180;
const PAD_X = 36;
const PAD_Y = 22;

/** Weight over time, oldest on the right to follow the reading direction. */
export function WeightChart({ points }: { points: { day: string; weight_kg: number }[] }) {
  const [width, setWidth] = useState(0);
  const sorted = [...points]
    .sort((a, b) => parseDate(a.day).getTime() - parseDate(b.day).getTime())
    .slice(-12);

  if (sorted.length < 2) return <Txt variant="muted">سجّل وزنك مرتين على الأقل علشان يظهر الرسم البياني.</Txt>;

  const values = sorted.map((p) => p.weight_kg);
  const min = Math.min(...values) - 1;
  const max = Math.max(...values) + 1;
  const x = (i: number) => width - PAD_X - (i * (width - PAD_X * 2)) / (sorted.length - 1);
  const y = (v: number) => PAD_Y + ((max - v) / (max - min)) * (HEIGHT - PAD_Y * 2);
  const first = values[0]!;
  const last = values[values.length - 1]!;

  return (
    <View
      onLayout={(e) => setWidth(e.nativeEvent.layout.width)}
      accessible
      accessibilityLabel={`رسم بياني للوزن من ${first} إلى ${last} كيلو`}
      style={{ marginVertical: spacing.sm }}
    >
      {width > 0 ? (
        <Svg width={width} height={HEIGHT}>
          <Line x1={0} x2={width} y1={HEIGHT - PAD_Y} y2={HEIGHT - PAD_Y} stroke={colors.border} strokeWidth={1} />
          <Polyline
            points={values.map((v, i) => `${x(i)},${y(v)}`).join(' ')}
            fill="none"
            stroke={colors.primary}
            strokeWidth={3}
            strokeLinejoin="round"
          />
          {values.map((v, i) => (
            <Circle key={i} cx={x(i)} cy={y(v)} r={4} fill={colors.primaryDark} />
          ))}
          {[0, values.length - 1].map((i) => (
            <SvgText key={i} x={x(i)} y={y(values[i]!) - 9} fontSize={12} fontFamily={fonts.semibold} fill={colors.text} textAnchor="middle">
              {round1(values[i]!)}
            </SvgText>
          ))}
        </Svg>
      ) : null}
    </View>
  );
}
