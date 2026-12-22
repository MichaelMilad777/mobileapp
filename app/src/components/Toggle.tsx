import { Switch, type SwitchProps } from 'react-native';

import { colors } from '../theme';

export function Toggle(props: SwitchProps) {
  return <Switch trackColor={{ true: colors.primary }} {...props} />;
}
