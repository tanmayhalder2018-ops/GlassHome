#!/usr/bin/env bash
# Builds the ChordSathi Android app (APK) from the web app in ../chord-app.
# Needs Node 20+, JDK 21 and the Android SDK (ANDROID_HOME). GitHub's ubuntu runners have all three.
# Output: ChordSathi.apk in the repo root.
set -euo pipefail
cd "$(dirname "$0")"
VERSION_NAME="${VERSION_NAME:-1.9.0}"
VERSION_CODE="${VERSION_CODE:-1}"

npm install --no-audit --no-fund

# 1. Copy the web app in (the APK works fully offline).
rm -rf www android
mkdir www
cp -r ../chord-app/. www/
rm -f www/README.md

# 2. Generate the native Android project.
npx cap add android
RES=android/app/src/main/res
MANIFEST=android/app/src/main/AndroidManifest.xml

# 3. Microphone for Live mode.
sed -i 's#<uses-permission android:name="android.permission.INTERNET" />#&\n    <uses-permission android:name="android.permission.RECORD_AUDIO" />\n    <uses-permission android:name="android.permission.MODIFY_AUDIO_SETTINGS" />#' "$MANIFEST"
grep -q RECORD_AUDIO "$MANIFEST" || { echo "Could not add the microphone permission"; exit 1; }

# 4. App icon: the ChordSathi icon instead of the Capacitor default.
rm -rf "$RES/mipmap-anydpi-v26"
for d in "$RES"/mipmap-*; do
  cp ../chord-app/icons/icon-192.png "$d/ic_launcher.png"
  cp ../chord-app/icons/icon-192.png "$d/ic_launcher_round.png"
  rm -f "$d/ic_launcher_foreground.png"
done

# 5. Splash screen: app colour with the icon in the middle.
find "$RES" -name 'splash.png' -delete
cat > "$RES/drawable/splash.xml" <<'XML'
<?xml version="1.0" encoding="utf-8"?>
<layer-list xmlns:android="http://schemas.android.com/apk/res/android">
    <item><color android:color="#0c1524" /></item>
    <item android:gravity="center" android:width="128dp" android:height="128dp" android:drawable="@mipmap/ic_launcher" />
</layer-list>
XML

# 6. Version.
sed -i -E "s/versionCode [0-9]+/versionCode ${VERSION_CODE}/; s/versionName \"[^\"]*\"/versionName \"${VERSION_NAME}\"/" android/app/build.gradle

# 7. Build.
npx cap sync android
(cd android && chmod +x gradlew && ./gradlew assembleDebug --no-daemon)
cp android/app/build/outputs/apk/debug/app-debug.apk ../ChordSathi.apk
echo "Built ChordSathi.apk (version ${VERSION_NAME}, code ${VERSION_CODE})"
