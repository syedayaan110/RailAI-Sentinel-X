#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${ANDROID_HOME:?Set ANDROID_HOME to the SDK directory}"
tools=${TOOLS:-"$ANDROID_HOME/build-tools/35.0.0"}
sdk=${SDK_JAR:-"$ANDROID_HOME/platforms/android-35/android.jar"}
out=${APK_OUT:-"$PWD/RailAI-7-Android.apk"}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp"/{classes,gen,dex,tests}
compiler=(javac -encoding UTF-8 -source 8 -target 8)
if [[ -n "${ECJ:-}" ]]; then compiler=(java -jar "$ECJ" -proc:none -encoding UTF-8 -1.8); fi
"${compiler[@]}" -d "$tmp/tests" src/Motion.java test/MotionTest.java
java -cp "$tmp/tests" in.sentinelx.railai.preview701.MotionTest
"$tools/aapt2" compile --dir res -o "$tmp/res.zip"
"$tools/aapt2" link -I "$sdk" --manifest AndroidManifest.xml --java "$tmp/gen" -o "$tmp/base.apk" "$tmp/res.zip"
"${compiler[@]}" -classpath "$sdk" -d "$tmp/classes" src/*.java "$tmp/gen/in/sentinelx/railai/preview701/R.java"
(cd "$tmp/classes" && zip -qr "$tmp/app.jar" .)
"$tools/d8" --release --lib "$sdk" --min-api 30 --output "$tmp/dex" "$tmp/app.jar"
(cd "$tmp/dex" && zip -q "$tmp/base.apk" classes.dex)
"$tools/zipalign" -f -p 4 "$tmp/base.apk" "$tmp/aligned.apk"
if [[ -z "${RAILAI_KEYSTORE:-}" ]]; then
    echo "Building preview with a temporary test certificate"
    RAILAI_KEYSTORE="$tmp/pilot.p12"
    export RAILAI_PASSWORD="$(openssl rand -hex 24)"
    keytool -genkeypair -keyalg RSA -keysize 3072 -alias railai -dname "CN=RailAI local preview" \
      -storetype PKCS12 -keystore "$RAILAI_KEYSTORE" -storepass:env RAILAI_PASSWORD -validity 3650
fi
"$tools/apksigner" sign --v4-signing-enabled false --ks "$RAILAI_KEYSTORE" --ks-pass env:RAILAI_PASSWORD --out "$out" "$tmp/aligned.apk"
"$tools/apksigner" verify -v --print-certs "$out"
"$tools/zipalign" -c -p 4 "$out"
"$tools/aapt" dump badging "$out" | grep -E '^(package:|sdkVersion:|targetSdkVersion:|launchable-activity:)'
sha256sum "$out"
