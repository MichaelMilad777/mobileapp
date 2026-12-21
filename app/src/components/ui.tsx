import { type ReactNode, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  I18nManager,
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  type TextInputProps,
  TextInput,
  type TextProps,
  View,
  type ViewStyle,
} from 'react-native';

import { errorMessage } from '../api/client';
import { colors, fonts, radius, sizes, spacing } from '../theme';

type Variant = 'body' | 'muted' | 'small' | 'title' | 'heading' | 'big';

export function Txt({ variant = 'body', style, ...props }: TextProps & { variant?: Variant }) {
  return <Text {...props} style={[styles.text, styles[variant], style]} />;
}

export function Screen({
  children,
  onRefresh,
  refreshing = false,
}: {
  children: ReactNode;
  onRefresh?: () => void;
  refreshing?: boolean;
}) {
  return (
    <KeyboardAvoidingView style={styles.screen} behavior={Platform.OS === 'ios' ? 'padding' : 'height'} keyboardVerticalOffset={90}>
      <ScrollView
        contentContainerStyle={styles.content}
        keyboardShouldPersistTaps="handled"
        refreshControl={onRefresh ? <RefreshControl refreshing={refreshing} onRefresh={onRefresh} /> : undefined}
      >
        {children}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

export function Card({ children, style, onPress }: { children: ReactNode; style?: ViewStyle; onPress?: () => void }) {
  if (!onPress) return <View style={[styles.card, style]}>{children}</View>;
  return (
    <Pressable accessibilityRole="button" onPress={onPress} style={({ pressed }) => [styles.card, style, pressed && styles.pressed]}>
      {children}
    </Pressable>
  );
}

export function Row({ children, style }: { children: ReactNode; style?: ViewStyle }) {
  return <View style={[styles.row, style]}>{children}</View>;
}

export function Button({
  title,
  onPress,
  loading,
  disabled,
  kind = 'primary',
  style,
}: {
  title: string;
  onPress: () => void;
  loading?: boolean;
  disabled?: boolean;
  kind?: 'primary' | 'secondary' | 'plain' | 'danger';
  style?: ViewStyle;
}) {
  const off = disabled || loading;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: off }}
      onPress={onPress}
      disabled={off}
      style={({ pressed }) => [
        styles.button,
        kind === 'secondary' && styles.buttonSecondary,
        kind === 'plain' && styles.buttonPlain,
        kind === 'danger' && styles.buttonDanger,
        (pressed || off) && styles.pressed,
        style,
      ]}
    >
      {loading ? (
        <ActivityIndicator color={kind === 'primary' || kind === 'danger' ? colors.white : colors.primary} />
      ) : (
        <Txt style={[styles.buttonText, (kind === 'secondary' || kind === 'plain') && styles.buttonTextAlt]}>{title}</Txt>
      )}
    </Pressable>
  );
}

// React Native mirrors `textAlign` on iOS in an RTL layout (so 'left' lands on the right), while
// Android's TextInput applies it literally.
const INPUT_ALIGN = Platform.OS === 'ios' && I18nManager.isRTL ? 'left' : 'right';
const LTR_KEYBOARDS: TextInputProps['keyboardType'][] = ['phone-pad', 'number-pad', 'decimal-pad', 'numbers-and-punctuation'];

/** The only TextInput in the app: right-aligned, with number entry kept left-to-right. */
export function Input({ label, style, multiline, ...props }: TextInputProps & { label?: string }) {
  return (
    <View style={styles.field}>
      {label ? <Txt variant="small">{label}</Txt> : null}
      <TextInput
        placeholderTextColor={colors.muted}
        accessibilityLabel={label}
        textAlign={INPUT_ALIGN}
        multiline={multiline}
        {...props}
        style={[
          styles.input,
          { writingDirection: LTR_KEYBOARDS.includes(props.keyboardType) ? 'ltr' : 'rtl' },
          multiline && styles.multiline,
          style,
        ]}
      />
    </View>
  );
}

export function Chips<T extends string | number | boolean>({
  label,
  options,
  value,
  onChange,
}: {
  label?: string;
  options: { value: T; label: string }[];
  value: T | null;
  onChange: (value: T) => void;
}) {
  return (
    <View style={styles.field}>
      {label ? <Txt variant="small">{label}</Txt> : null}
      <View style={styles.chips}>
        {options.map((o) => {
          const selected = o.value === value;
          return (
            <Pressable
              key={String(o.value)}
              accessibilityRole="button"
              accessibilityState={{ selected }}
              onPress={() => onChange(o.value)}
              style={[styles.chip, selected && styles.chipSelected]}
            >
              <Txt style={selected ? styles.chipTextSelected : undefined}>{o.label}</Txt>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

export function Checkbox({ checked, label, onChange }: { checked: boolean; label: string; onChange: (v: boolean) => void }) {
  return (
    <Pressable accessibilityRole="checkbox" accessibilityState={{ checked }} onPress={() => onChange(!checked)} style={styles.checkRow}>
      <View style={[styles.checkbox, checked && styles.checkboxOn]}>{checked ? <Txt style={styles.checkMark}>✓</Txt> : null}</View>
      <Txt style={styles.flex}>{label}</Txt>
    </Pressable>
  );
}

export function Picker({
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
  const selected = options.find((o) => o.id === value);
  return (
    <View style={styles.field}>
      <Txt variant="small">{label}</Txt>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={label}
        disabled={disabled}
        onPress={() => setOpen(true)}
        style={[styles.input, styles.pickerBox, disabled && styles.pressed]}
      >
        <Txt variant={selected ? 'body' : 'muted'}>{loading ? 'جاري التحميل...' : (selected?.name ?? placeholder)}</Txt>
      </Pressable>
      <Sheet visible={open} onClose={() => setOpen(false)} title={label}>
        <FlatList
          data={options}
          keyExtractor={(o) => String(o.id)}
          style={styles.pickerList}
          renderItem={({ item }) => (
            <Pressable
              style={styles.pickerItem}
              onPress={() => {
                onChange(item.id);
                setOpen(false);
              }}
            >
              <Txt>{item.name}</Txt>
            </Pressable>
          )}
          ListEmptyComponent={<Txt variant="muted">مفيش اختيارات متاحة.</Txt>}
        />
      </Sheet>
    </View>
  );
}

export function Sheet({
  visible,
  onClose,
  title,
  children,
}: {
  visible: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
}) {
  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <Pressable style={styles.backdrop} onPress={onClose} accessibilityLabel="إغلاق" />
      <View style={styles.sheet}>
        <Txt variant="title">{title}</Txt>
        {children}
        <Button title="إغلاق" kind="plain" onPress={onClose} />
      </View>
    </Modal>
  );
}

export function ErrorText({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <View style={styles.error} accessibilityLiveRegion="polite">
      <Txt style={styles.errorText}>{typeof error === 'string' ? error : errorMessage(error)}</Txt>
    </View>
  );
}

export function Loading() {
  return (
    <View style={styles.center}>
      <ActivityIndicator size="large" color={colors.primary} />
    </View>
  );
}

/** Loading / error-with-retry placeholder for a query that has no data yet. */
export function QueryState({ query }: { query: { isPending: boolean; error: unknown; refetch: () => unknown } }) {
  if (query.error) {
    return (
      <View style={styles.field}>
        <ErrorText error={query.error} />
        <Button title="جرّب تاني" kind="secondary" onPress={() => void query.refetch()} />
      </View>
    );
  }
  return query.isPending ? <Loading /> : null;
}

/** Small print under calculator results. */
export function Caution({ note }: { note?: string | null }) {
  return note ? <Txt style={styles.caution}>{note}</Txt> : null;
}

export function Stat({ label, value, unit }: { label: string; value: string | number; unit?: string }) {
  return (
    <View style={styles.stat}>
      <Txt variant="small">{label}</Txt>
      <Txt variant="big">{value}</Txt>
      {unit ? <Txt variant="small">{unit}</Txt> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  text: { fontFamily: fonts.regular, color: colors.text, writingDirection: 'rtl' },
  body: { fontSize: sizes.body, lineHeight: 26 },
  muted: { fontSize: sizes.body, lineHeight: 26, color: colors.muted },
  small: { fontSize: sizes.small, lineHeight: 22, color: colors.muted },
  title: { fontSize: sizes.title, lineHeight: 32, fontFamily: fonts.bold },
  heading: { fontSize: sizes.heading, lineHeight: 40, fontFamily: fonts.bold },
  big: { fontSize: sizes.big, lineHeight: 50, fontFamily: fonts.bold, color: colors.primaryDark },
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { padding: spacing.lg, gap: spacing.md, paddingBottom: spacing.xxl * 2 },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.lg,
    gap: spacing.sm,
  },
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm, flexWrap: 'wrap' },
  pressed: { opacity: 0.6 },
  button: {
    minHeight: sizes.touch,
    borderRadius: radius.md,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: spacing.lg,
  },
  buttonSecondary: { backgroundColor: colors.primarySoft },
  buttonPlain: { backgroundColor: 'transparent' },
  buttonDanger: { backgroundColor: colors.danger },
  buttonText: { color: colors.white, fontFamily: fonts.semibold, textAlign: 'center' },
  buttonTextAlt: { color: colors.primaryDark },
  field: { gap: spacing.xs },
  input: {
    minHeight: sizes.touch,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.md,
    backgroundColor: colors.bg,
    paddingHorizontal: spacing.md,
    fontFamily: fonts.regular,
    fontSize: sizes.body,
    color: colors.text,
  },
  multiline: { minHeight: 110, textAlignVertical: 'top', paddingTop: spacing.md },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  chip: {
    minHeight: 44,
    justifyContent: 'center',
    paddingHorizontal: spacing.lg,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.bg,
  },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipTextSelected: { color: colors.white, fontFamily: fonts.semibold },
  checkRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, minHeight: sizes.touch },
  checkbox: {
    width: 28,
    height: 28,
    borderRadius: 8,
    borderWidth: 2,
    borderColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  checkboxOn: { backgroundColor: colors.primary },
  checkMark: { color: colors.white, fontFamily: fonts.bold, lineHeight: 22 },
  pickerBox: { justifyContent: 'center' },
  pickerList: { maxHeight: 360 },
  pickerItem: { minHeight: sizes.touch, justifyContent: 'center', borderBottomWidth: 1, borderColor: colors.border },
  backdrop: { flex: 1, backgroundColor: colors.overlay },
  sheet: {
    backgroundColor: colors.bg,
    borderTopLeftRadius: radius.lg,
    borderTopRightRadius: radius.lg,
    padding: spacing.lg,
    paddingBottom: spacing.xxl,
    gap: spacing.md,
    maxHeight: '80%',
  },
  error: { backgroundColor: colors.dangerSoft, borderRadius: radius.md, padding: spacing.md },
  errorText: { color: colors.danger },
  center: { padding: spacing.xl, alignItems: 'center', justifyContent: 'center' },
  caution: { fontSize: sizes.caption - 1, lineHeight: 18, color: colors.muted },
  stat: { flex: 1, alignItems: 'center', minWidth: 90 },
});
