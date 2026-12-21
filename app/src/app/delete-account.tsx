import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';
import { Alert } from 'react-native';

import { accountApi, authApi } from '../api/endpoints';
import { useMe } from '../api/hooks';
import { useAuth } from '../auth/AuthContext';
import { Button, Card, ErrorText, Input, QueryState, Screen, Txt } from '../components/ui';
import { toAsciiDigits } from '../utils/format';

export default function DeleteAccount() {
  const me = useMe();
  const { forgetAccount } = useAuth();
  const [code, setCode] = useState('');
  const [sent, setSent] = useState(false);
  const phone = me.data?.user.normalized_phone;

  const request = useMutation({
    mutationFn: () => authApi.requestOtp(phone!),
    onSuccess: () => setSent(true),
  });

  const remove = useMutation({
    mutationFn: async () => {
      const { delete_token } = await authApi.confirmDeletion(phone!, code);
      await accountApi.delete(delete_token);
      await forgetAccount();
      Alert.alert('تم حذف حسابك', 'مسحنا بياناتك من التطبيق.');
    },
    // A used code cannot be retried: ask for a new one.
    onError: () => setCode(''),
  });

  if (!phone) {
    return (
      <Screen>
        <QueryState query={me} />
      </Screen>
    );
  }

  return (
    <Screen>
      <Card>
        <Txt variant="title">هيتمسح نهائياً</Txt>
        <Txt>• بياناتك الشخصية والصحية وسجل تعديلاتها</Txt>
        <Txt>• الوزن والمياه والخطوات والمتابعات الأسبوعية وبيانات الدورة</Txt>
        <Txt>• نظام اليوم اللي علّمت عليه، والمحادثات والطلبات والشكاوي</Txt>
        <Txt>• رقمك المرتبط بحساب التطبيق والإشعارات</Txt>
      </Card>
      <Card>
        <Txt variant="title">اللي هيفضل</Txt>
        <Txt>• سجل اشتراكاتك ومدفوعاتك (لأغراض محاسبية)</Txt>
        <Txt>• بياناتك وطلباتك المسجلة في سجلات الشركة</Txt>
        <Txt variant="small">لو عندك اشتراك شغال هتخسر مزاياه، ومش هينفع ترجّع الحساب بعد الحذف.</Txt>
      </Card>

      {!sent ? (
        <>
          <Txt variant="muted">علشان نتأكد إنك صاحب الحساب هنبعتلك كود على واتساب.</Txt>
          <ErrorText error={request.error} />
          <Button title="ابعتلي كود التأكيد" loading={request.isPending} onPress={() => request.mutate()} />
        </>
      ) : (
        <>
          <Input
            label={`الكود اللي وصلك على ${phone}`}
            value={code}
            onChangeText={(t) => setCode(toAsciiDigits(t).replace(/\D/g, ''))}
            keyboardType="number-pad"
            autoComplete="one-time-code"
            textContentType="oneTimeCode"
            maxLength={6}
          />
          <ErrorText error={remove.error ?? request.error} />
          <Button
            title="احذف حسابي نهائياً"
            kind="danger"
            disabled={code.length !== 6}
            loading={remove.isPending}
            onPress={() => remove.mutate()}
          />
          <Button title="ابعت كود جديد" kind="plain" loading={request.isPending} onPress={() => request.mutate()} />
        </>
      )}
    </Screen>
  );
}
