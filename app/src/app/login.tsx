import { useMutation } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { authApi } from '../api/endpoints';
import { useAuth } from '../auth/AuthContext';
import { LegalLinks } from '../components/LegalLinks';
import { Button, ErrorText, Input, Screen, Txt } from '../components/ui';
import { colors, spacing } from '../theme';
import { toAsciiDigits } from '../utils/format';

const RESEND_SECONDS = 60;

export default function Login() {
  const { signIn } = useAuth();
  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [sent, setSent] = useState(false);
  const [wait, setWait] = useState(0);

  useEffect(() => {
    if (wait <= 0) return;
    const timer = setTimeout(() => setWait(wait - 1), 1000);
    return () => clearTimeout(timer);
  }, [wait]);

  const cleanPhone = toAsciiDigits(phone).replace(/[^\d+]/g, '');
  const phoneOk = /^(\+?2)?01\d{9}$/.test(cleanPhone);

  const request = useMutation({
    mutationFn: () => authApi.requestOtp(cleanPhone),
    onSuccess: () => {
      setSent(true);
      setWait(RESEND_SECONDS);
    },
  });

  const verify = useMutation({
    mutationFn: async () => {
      const result = await authApi.verifyOtp(cleanPhone, code);
      await signIn(result);
    },
  });

  return (
    <SafeAreaView style={styles.safe}>
      <Screen>
        <View style={styles.header}>
          <Txt variant="heading">أهلاً بيك 🌿</Txt>
          <Txt variant="muted">
            {sent
              ? `بعتنالك كود من 6 أرقام على واتساب الرقم ${cleanPhone}`
              : 'اكتب رقم موبايلك (يُفضَّل الرقم المسجل عندنا) وهنبعتلك كود على واتساب.'}
          </Txt>
        </View>

        {!sent ? (
          <>
            <Input label="رقم الموبايل" value={phone} onChangeText={setPhone} keyboardType="phone-pad" autoComplete="tel" placeholder="01xxxxxxxxx" maxLength={15} />
            <ErrorText error={request.error} />
            <Button title="ابعتلي الكود" onPress={() => request.mutate()} disabled={!phoneOk} loading={request.isPending} />
          </>
        ) : (
          <>
            <Input
              label="كود التأكيد"
              value={code}
              onChangeText={(t) => setCode(toAsciiDigits(t).replace(/\D/g, ''))}
              keyboardType="number-pad"
              autoComplete="one-time-code"
              textContentType="oneTimeCode"
              maxLength={6}
              autoFocus
            />
            <ErrorText error={verify.error ?? request.error} />
            <Button title="دخول" onPress={() => verify.mutate()} disabled={code.length !== 6} loading={verify.isPending} />
            <Button
              title={wait > 0 ? `إعادة الإرسال بعد ${wait} ثانية` : 'إعادة إرسال الكود'}
              kind="secondary"
              disabled={wait > 0}
              loading={request.isPending}
              onPress={() => request.mutate()}
            />
            <Button
              title="تغيير الرقم"
              kind="plain"
              onPress={() => {
                setSent(false);
                setCode('');
                verify.reset();
              }}
            />
          </>
        )}
        <LegalLinks />
      </Screen>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.bg },
  header: { paddingVertical: spacing.xl, gap: spacing.sm },
});
