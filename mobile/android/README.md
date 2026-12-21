# RailAI for Android 11 and later

[Download the preview APK](https://railai-sentinel-x.vercel.app/RailAI-7-Android.apk) on an Android phone. The package is in.sentinelx.railai, version 7.0-preview1, code 70001. The [GitHub releases page](https://github.com/syedayaan110/RailAI-Sentinel-X/releases) also lists versioned downloads. Check the APK’s SHA-256 before installing.

```text
293be519dc0adea6a36fcea741ecdc37a975d369f6e5aa41382d95f00f882f7a
```

Open the download using the system installer. Android may ask you to allow this source to install apps. Turn that permission back off afterwards. Do not bypass security warnings or a managed device policy. Use the [web version](https://railai-sentinel-x.vercel.app/) if sideloading is unavailable. This build uses a temporary preview certificate. A differently signed update requires uninstalling first, which removes local data. Export any journal you want to keep and withdraw shared data before uninstalling.

The tracker opens the production website in a restricted WebView. It needs a connection and an up-to-date Android System WebView. The native On board screen can measure movement without a train lookup. Choose the automatic end time, then start a private ride while the screen is open. Allow location and notifications. A train number here labels a ride and does not verify that you are on that train. Check the persistent notification, pause, resume and stop. Closing the task ends tracking. Android can also interrupt it.

The location service requests GNSS and Android network fixes when available. It can display serving radio type, signal and approximate cell changes. Radio transitions can happen when stationary. Network position comes from the OS. There is no tower coordinate database or triangulation. Native sensor state stays in memory and is separate from the website and research journal. See [device details](../../docs/GPS_TRACKING.md).

## Build and check

On Linux install a full JDK 17+, zip, OpenSSL, Android SDK platform 35 and build tools 35.0.0. Set ANDROID_HOME to your SDK root. From the repository root run

```bash
bash mobile/android/build.sh
```

The script runs MotionTest, compiles resources and Java, runs D8, aligns, signs and verifies the APK. By default it writes mobile/android/RailAI-7-Android.apk. To produce a maintainable release set RAILAI_KEYSTORE and RAILAI_PASSWORD using a private signing service and increment versionCode. Never commit the keystore. ECJ, TOOLS, SDK_JAR and APK_OUT support alternative installed tool locations. The distributed preview was compiled using ECJ with Android 35 tools.

The package and calculation checks ran on Linux. Physical tests remain open for first install, runtime permissions, offline recovery, background operation under battery restrictions, GPS loss, SIM and no-SIM behavior, a long journey and deletion. There is no store listing or native iOS build.
