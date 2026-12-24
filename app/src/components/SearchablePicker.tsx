import { useState } from 'react';
import { FlatList, KeyboardAvoidingView, Modal, Pressable, StyleSheet, View } from 'react-native';

import { colors, radius, sizes, spacing } from '../theme';
import { normalizeArabic } from '../utils/arabic';
import { Button, Input, Txt } from './ui';

/** A field that opens a bottom sheet listing the options, filtered as the user types. */
export function SearchablePicker({
  label,
  placeholder,
  options,
  value,
  onChange,
  disabled,
  loading,
}: {
  label: string;
  placeholder: string;
  options: { id: number; name: string }[];
  value: number | null;
  onChange: (id: number) => void;
  disabled?: boolean;
  loading?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const selected = options.find((o) => o.id === value);
  const shown = loading ? 'جاري التحميل...' : (selected?.name ?? placeholder);
  const q = normalizeArabic(search);
  const matches = q ? options.filter((o) => normalizeArabic(o.name).includes(q)) : options;

  const close = () => {
    setOpen(false);
    setSearch('');
  };

  return (
    <View style={styles.field}>
      <Txt variant="small">{label}</Txt>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={label}
        accessibilityValue={{ text: shown }}
        accessibilityState={{ disabled: Boolean(disabled), expanded: open }}
        disabled={disabled}
        onPress={() => setOpen(true)}
        style={[styles.box, disabled && styles.disabled]}
      >
        <Txt variant={selected ? 'body' : 'muted'}>{shown}</Txt>
      </Pressable>
      <Modal visible={open} transparent animationType="slide" onRequestClose={close}>
        {/* Keeps the sheet above the keyboard while searching. */}
        <KeyboardAvoidingView style={styles.fill} behavior="padding">
          <Pressable style={styles.backdrop} onPress={close} accessibilityLabel="إغلاق" />
          <View style={styles.sheet}>
            <Txt variant="title">{label}</Txt>
            <Input
              accessibilityLabel={`بحث في ${label}`}
              placeholder="اكتب للبحث..."
              value={search}
              onChangeText={setSearch}
              autoCorrect={false}
              returnKeyType="search"
            />
            <FlatList
              data={matches}
              keyExtractor={(o) => String(o.id)}
              style={styles.list}
              keyboardShouldPersistTaps="handled"
              renderItem={({ item }) => (
                <Pressable
                  accessibilityRole="button"
                  accessibilityState={{ selected: item.id === value }}
                  style={styles.item}
                  onPress={() => {
                    onChange(item.id);
                    close();
                  }}
                >
                  <Txt style={item.id === value ? styles.itemSelected : undefined}>{item.name}</Txt>
                </Pressable>
              )}
              ListEmptyComponent={
                <Txt variant="muted">
                  {loading ? 'جاري التحميل...' : q ? 'مفيش نتايج للبحث ده.' : 'مفيش اختيارات متاحة.'}
                </Txt>
              }
            />
            <Button title="إغلاق" kind="plain" onPress={close} />
          </View>
        </KeyboardAvoidingView>
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  field: { gap: spacing.xs },
  box: {
    minHeight: sizes.touch,
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.md,
    backgroundColor: colors.bg,
    paddingHorizontal: spacing.md,
  },
  disabled: { opacity: 0.6 },
  fill: { flex: 1 },
  backdrop: { flex: 1, minHeight: spacing.xxl * 2, backgroundColor: colors.overlay },
  sheet: {
    backgroundColor: colors.bg,
    borderTopLeftRadius: radius.lg,
    borderTopRightRadius: radius.lg,
    padding: spacing.lg,
    paddingBottom: spacing.xxl,
    gap: spacing.md,
    // A fixed share of the screen, so the search box doesn't jump as the results shrink.
    height: '80%',
    flexShrink: 1,
  },
  list: { flex: 1 },
  item: { minHeight: sizes.touch, justifyContent: 'center', borderBottomWidth: 1, borderColor: colors.border },
  itemSelected: { color: colors.primaryDark },
});
