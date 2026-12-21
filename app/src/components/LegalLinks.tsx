import * as WebBrowser from 'expo-web-browser';

import { useAppConfig } from '../api/hooks';
import { Button, Row } from './ui';

/** Privacy policy and terms, as configured on the server. Renders nothing until a URL is set. */
export function LegalLinks() {
  const config = useAppConfig().data;
  const links = [
    { title: 'سياسة الخصوصية', url: config?.privacy_policy_url },
    { title: 'الشروط والأحكام', url: config?.terms_url },
  ].filter((l): l is { title: string; url: string } => Boolean(l.url));
  if (!links.length) return null;
  return (
    <Row style={{ justifyContent: 'center' }}>
      {links.map((l) => (
        <Button key={l.title} title={l.title} kind="plain" onPress={() => void WebBrowser.openBrowserAsync(l.url)} />
      ))}
    </Row>
  );
}
