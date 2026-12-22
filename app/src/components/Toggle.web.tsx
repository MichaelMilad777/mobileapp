import { Switch, type SwitchProps, View } from 'react-native';

import { colors } from '../theme';

// react-native-web's Switch places the thumb outside the track in an RTL document.
const LTR = { dir: 'ltr' } as object;

export function Toggle(props: SwitchProps) {
  return (
    <View {...LTR}>
      <Switch trackColor={{ true: colors.primary }} {...props} />
    </View>
  );
}
