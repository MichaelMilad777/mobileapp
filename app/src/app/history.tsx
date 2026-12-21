import { useQuery } from '@tanstack/react-query';

import { profileApi } from '../api/endpoints';
import { keys } from '../api/hooks';
import { Card, QueryState, Screen, Txt } from '../components/ui';
import { formatDateTime } from '../utils/format';

const LABELS: Record<string, string> = {
  age: 'السن',
  gender: 'النوع',
  weight_kg: 'الوزن',
  height_cm: 'الطول',
  marital_status: 'الحالة الاجتماعية',
  pregnant: 'الحمل',
  pregnancy_month: 'شهر الحمل',
  breastfeeding: 'الرضاعة',
  breastfeeding_months: 'مدة الرضاعة',
  diseases: 'الأمراض',
  daily_medications: 'الأدوية اليومية',
  governorate_id: 'المحافظة',
  area_id: 'المنطقة',
  address: 'العنوان',
  health_consent_at: 'الموافقة على البيانات',
};

export default function History() {
  const history = useQuery({ queryKey: keys.history, queryFn: profileApi.history });
  return (
    <Screen refreshing={history.isRefetching} onRefresh={() => void history.refetch()}>
      {!history.data ? <QueryState query={history} /> : null}
      {history.data?.length === 0 ? <Txt variant="muted">مفيش تعديلات لسه.</Txt> : null}
      {[...(history.data ?? [])]
        .sort((a, b) => b.version - a.version)
        .map((v) => {
          const fields = Array.isArray(v.changed_fields) ? v.changed_fields : Object.keys(v.changed_fields ?? {});
          return (
            <Card key={v.version}>
              <Txt variant="title">{formatDateTime(v.created_at)}</Txt>
              <Txt variant="small">{v.source === 'crm' ? 'تعديل من فريقنا' : 'تعديل من التطبيق'}</Txt>
              <Txt>{fields.length ? fields.map((f) => LABELS[f] ?? f).join('، ') : 'أول تسجيل للبيانات'}</Txt>
            </Card>
          );
        })}
    </Screen>
  );
}
