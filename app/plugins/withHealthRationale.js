// Health Connect's "privacy policy" link must open the privacy policy. react-native-health-connect
// points that intent at the main screen, so send it to a tiny activity that opens the policy instead.
// Must be listed BEFORE 'react-native-health-connect' in app.config.ts (mods run in reverse order).
const fs = require('fs');
const path = require('path');
const { AndroidConfig, withAndroidManifest, withDangerousMod } = require('expo/config-plugins');

const ACTIVITY = 'HealthRationaleActivity';
const ACTION = 'androidx.health.ACTION_SHOW_PERMISSIONS_RATIONALE';

module.exports = function withHealthRationale(config, { url }) {
  const pkg = config.android.package;

  config = withDangerousMod(config, [
    'android',
    async (cfg) => {
      const dir = path.join(cfg.modRequest.platformProjectRoot, 'app/src/main/java', ...pkg.split('.'));
      fs.mkdirSync(dir, { recursive: true });
      fs.writeFileSync(
        path.join(dir, `${ACTIVITY}.kt`),
        `package ${pkg}

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Bundle

class ${ACTIVITY} : Activity() {
  override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    try {
      startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("${url}")))
    } catch (e: Exception) {
      // No browser installed.
    }
    finish()
  }
}
`,
      );
      return cfg;
    },
  ]);

  return withAndroidManifest(config, (cfg) => {
    const app = AndroidConfig.Manifest.getMainApplicationOrThrow(cfg.modResults);
    const main = AndroidConfig.Manifest.getMainActivityOrThrow(cfg.modResults);
    main['intent-filter'] = (main['intent-filter'] ?? []).filter(
      (f) => !(f.action ?? []).some((a) => a.$['android:name'] === ACTION),
    );
    app.activity = app.activity.filter((a) => a.$['android:name'] !== `.${ACTIVITY}`);
    app.activity.push({
      $: { 'android:name': `.${ACTIVITY}`, 'android:exported': 'true', 'android:theme': '@android:style/Theme.Translucent.NoTitleBar' },
      'intent-filter': [{ action: [{ $: { 'android:name': ACTION } }] }],
    });
    for (const alias of app['activity-alias'] ?? []) {
      if (alias.$['android:name'] === 'ViewPermissionUsageActivity') alias.$['android:targetActivity'] = `.${ACTIVITY}`;
    }
    return cfg;
  });
};
