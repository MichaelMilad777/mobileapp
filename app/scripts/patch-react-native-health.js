// react-native-health 1.19.0 does not compile with React Native 0.88: RCTCallableJSModules lost
// setBridge:. React Native now sets callableJSModules on every module itself, so the library's own
// copy is removed. Runs after every `npm install` / `npm ci`, also on EAS Build.
const fs = require('fs');
const path = require('path');

const file = path.join(__dirname, '..', 'node_modules', 'react-native-health', 'RCTAppleHealthKit', 'RCTAppleHealthKit.m');
const remove = [
  /\+ \(RCTCallableJSModules \*\)sharedJsModule \{[\s\S]*?\r?\n\}\r?\n\r?\n/,
  / *self\.callableJSModules = \[RCTAppleHealthKit sharedJsModule\];\r?\n/,
  / *\[self\.callableJSModules setBridge:self\.bridge\];\r?\n/,
];

let source = fs.readFileSync(file, 'utf8');
if (source.includes('sharedJsModule')) {
  for (const pattern of remove) {
    if (!pattern.test(source)) throw new Error(`react-native-health changed, review ${path.basename(__filename)}: ${pattern}`);
    source = source.replace(pattern, '');
  }
  fs.writeFileSync(file, source);
  console.log('Patched react-native-health for React Native 0.88');
}
