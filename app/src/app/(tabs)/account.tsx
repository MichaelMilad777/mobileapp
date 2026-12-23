import { type Href, router } from 'expo-router';

import { CRM_PACKAGE_LABEL, hasTier, TIER_NAMES, useMe } from '../../api/hooks';
import type { Tier } from '../../api/types';
import { useAuth } from '../../auth/AuthContext';
import { LegalLinks } from '../../components/LegalLinks';
import { LockedCard } from '../../components/Upgrade';
import { Button, Card, Screen, Txt } from '../../components/ui';
import { formatDate } from '../../utils/format';

export default function Account() {
  const me = useMe();
  const { signOut } = useAuth();
  const data = me.data;
  if (!data) return null;
  const profile = data.profile;

  const link = (title: string, href: Href, body?: string) => (
    <Card onPress={() => router.push(href)}>
      <Txt variant="title">{title}</Txt>
      {body ? <Txt variant="small">{body}</Txt> : null}
    </Card>
  );
  const gated = (needed: Tier, title: string, href: Href) =>
    hasTier(data.tier, needed) ? link(title, href) : <LockedCard title={title} needed={needed} />;

  const endsAt = data.subscriptions.map((s) => s.ends_at).filter(Boolean).sort().at(-1);

  return (
    <Screen refreshing={me.isRefetching} onRefresh={() => void me.refetch()}>
      <Card>
        {/* Local form: the leading "+" of the E.164 number jumps to the wrong side in RTL text. */}
        <Txt variant="title">{data.user.normalized_phone}</Txt>
        {profile ? (
          <Txt variant="small">
            {profile.age} سنة • {profile.weight_kg} كيلو • {profile.height_cm} سم
          </Txt>
        ) : null}
      </Card>
      {link('✏️ تعديل بياناتي', '/profile-wizard')}
      {link('🕘 سجل التعديلات', '/history')}
      {link(
        '⭐ اشتراكي',
        '/subscription',
        `باقة ${TIER_NAMES[data.tier]}${endsAt ? ` - لحد ${formatDate(endsAt)}` : ''}${
          data.tier_source === 'crm' ? `\n${CRM_PACKAGE_LABEL}` : ''
        }`,
      )}
      {gated('pro', '📨 طلباتي وشكاوي', '/requests')}
      {gated('plus', '💬 الشات مع الدعم', '/chat')}
      {profile?.gender === 'female' ? gated('pro', '🌸 الدورة واحتباس المياه', '/cycle') : null}
      <Button title="تسجيل خروج" kind="plain" onPress={() => void signOut()} />
      <Button title="حذف الحساب" kind="plain" onPress={() => router.push('/delete-account')} />
      <LegalLinks />
    </Screen>
  );
}
