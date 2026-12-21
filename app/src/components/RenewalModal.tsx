import { router, usePathname } from 'expo-router';
import { useSyncExternalStore } from 'react';

import { pendingModalStore } from '../api/pendingModal';
import { Button, Sheet, Txt } from './ui';

const CONTENT = {
  renewal: { title: 'اشتراكك قرّب يخلص', body: 'جدّد دلوقتي علشان تكمل متابعتك من غير ما توقف.' },
  expired: { title: 'اشتراكك خلص', body: 'رجعت للباقة المجانية. تقدر تجدّد في أي وقت وتكمل من مكانك.' },
};

/** Renewal / expiry reminder driven by `pending_modal` from GET /me. */
export function RenewalModal() {
  const pending = useSyncExternalStore(pendingModalStore.subscribe, pendingModalStore.get);
  const pathname = usePathname();
  const close = () => pendingModalStore.set(null);
  // Wait until the user is past login and the profile wizard.
  const visible = pending !== null && pathname !== '/login' && pathname !== '/profile-wizard';
  const content = CONTENT[pending ?? 'renewal'];

  return (
    <Sheet visible={visible} onClose={close} title={content.title}>
      <Txt>{content.body}</Txt>
      <Button
        title="جدّد الاشتراك"
        onPress={() => {
          close();
          router.push('/subscription');
        }}
      />
    </Sheet>
  );
}
