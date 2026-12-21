import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useIsFocused } from 'expo-router';
import { useState } from 'react';
import { FlatList, KeyboardAvoidingView, Platform, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { chatApi } from '../api/endpoints';
import { keys } from '../api/hooks';
import type { ChatMessage } from '../api/types';
import { TierGate } from '../components/Upgrade';
import { Button, ErrorText, Input, QueryState, Txt } from '../components/ui';
import { colors, radius, spacing } from '../theme';
import { formatDateTime } from '../utils/format';

const POLL_MS = 5000;

export default function ChatScreen() {
  return (
    <TierGate needed="plus" title="الشات مع الدعم">
      <Chat />
    </TierGate>
  );
}

function Chat() {
  const queryClient = useQueryClient();
  const focused = useIsFocused();
  const insets = useSafeAreaInsets();
  const [text, setText] = useState('');

  // Fetch only messages newer than the last cached one and append them.
  const messages = useQuery({
    queryKey: keys.chat,
    queryFn: async () => {
      const old = queryClient.getQueryData<ChatMessage[]>(keys.chat) ?? [];
      const fresh = await chatApi.messages(old.at(-1)?.id);
      const byId = new Map([...old, ...fresh].map((m) => [m.id, m]));
      return [...byId.values()].sort((a, b) => a.id - b.id);
    },
    refetchInterval: focused ? POLL_MS : false,
    staleTime: 0,
  });

  const send = useMutation({
    mutationFn: (body: string) => chatApi.send(body),
    onSuccess: () => {
      setText('');
      void queryClient.invalidateQueries({ queryKey: keys.chat });
    },
  });

  return (
    <KeyboardAvoidingView
      style={styles.flex}
      behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
      keyboardVerticalOffset={90}
    >
      {!messages.data ? <QueryState query={messages} /> : null}
      <FlatList
        inverted
        data={[...(messages.data ?? [])].reverse()}
        keyExtractor={(m) => String(m.id)}
        contentContainerStyle={styles.list}
        keyboardShouldPersistTaps="handled"
        renderItem={({ item }) => (
          <View style={[styles.bubble, item.sender === 'customer' ? styles.mine : styles.staff]}>
            <Txt>{item.body}</Txt>
            <Txt variant="small">{formatDateTime(item.created_at)}</Txt>
          </View>
        )}
      />
      <View style={[styles.composer, { paddingBottom: spacing.md + insets.bottom }]}>
        <ErrorText error={send.error} />
        <Input placeholder="اكتب رسالتك..." value={text} onChangeText={setText} multiline maxLength={2000} style={styles.input} />
        <Button title="إرسال" loading={send.isPending} disabled={!text.trim()} onPress={() => send.mutate(text.trim())} />
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: colors.bg },
  list: { padding: spacing.lg, gap: spacing.sm },
  bubble: { maxWidth: '85%', padding: spacing.md, borderRadius: radius.md },
  mine: { alignSelf: 'flex-start', backgroundColor: colors.primarySoft },
  staff: { alignSelf: 'flex-end', backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border },
  composer: { padding: spacing.md, gap: spacing.sm, borderTopWidth: 1, borderColor: colors.border },
  input: { minHeight: 52, maxHeight: 120 },
});
