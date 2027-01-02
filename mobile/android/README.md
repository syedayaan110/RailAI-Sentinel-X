# RailAI for Android 11 and later

[Download the preview APK](https://github.com/syedayaan110/RailAI-Sentinel-X/releases/download/v7.0.1-preview1/RailAI-7.0.1-Android.apk) on an Android phone. The package is in.sentinelx.railai.preview701, version 7.0.1-preview1, code 70002. The same APK is available from the [7.0.1 GitHub release](https://github.com/syedayaan110/RailAI-Sentinel-X/releases/tag/v7.0.1-preview1).

Check the APK against [SHA256SUMS.txt](https://github.com/syedayaan110/RailAI-Sentinel-X/releases/download/v7.0.1-preview1/SHA256SUMS.txt) before installing. In the download folder, run `Get-FileHash .\RailAI-7.0.1-Android.apk -Algorithm SHA256` in PowerShell or `shasum -a 256 RailAI-7.0.1-Android.apk` on macOS. Compare all 64 characters, ignoring uppercase and lowercase. Stop if the values differ.

```text
8104e36fbf42545c99c6de19b80113f091283c17d639450dd3adbba00296a9b5
```

Open the download using the system installer. Android may ask you to allow this source to install apps. Turn that permission back off afterwards. Do not bypass security warnings or a managed device policy. Use the [web version](https://railai-sentinel-x.vercel.app/) if sideloading is unavailable. This preview has its own app ID and a temporary signing certificate. You can keep 7.0 installed alongside 7.0.1. Permissions and local data are separate. Back up your journal and withdraw any shared data before removing an old copy. Uninstalling removes its local data.

The tracker opens the production website in a restricted WebView. After the next online reload, use **Play demo** on the sample or choose **My stop** to follow a destination. These web features use the existing Android preview. They do not start a background ride or schedule an alarm. It needs a connection and an up-to-date Android System WebView. The native On board screen can measure movement without a train lookup. Choose the automatic end time, then start a private ride while the screen is open. Allow location and notifications. A train number here labels a ride and does not verify that you are on that train. Check the persistent notification, pause, resume and stop. Closing the task ends tracking. Android can also interrupt it.

The location service requests GNSS and Android network fixes when available. It can display serving radio type, signal and approximate cell changes. Radio transitions can happen when stationary. Network position comes from the OS. There is no tower coordinate database or triangulation. Native sensor state stays in memory and is separate from the website and research journal. See [device details](../../docs/GPS_TRACKING.md).

## Build and check

On Linux install a full JDK 17+, zip, OpenSSL, Android SDK platform 35 and build tools 35.0.0. Set ANDROID_HOME to your SDK root. From the repository root run

```bash
bash mobile/android/build.sh
```

The script runs MotionTest, compiles resources and Java, runs D8, aligns, signs and verifies the APK. By default it writes mobile/android/RailAI-7-Android.apk. To produce a maintainable release set RAILAI_KEYSTORE and RAILAI_PASSWORD using a private signing service and increment versionCode. Never commit the keystore. ECJ, TOOLS, SDK_JAR and APK_OUT support alternative installed tool locations. The distributed preview was compiled using javac with Android 35 tools.

The package and calculation checks ran on Linux. Physical tests remain open for first install, runtime permissions, offline recovery, background operation under battery restrictions, GPS loss, SIM and no-SIM behavior, a long journey and deletion. There is no store listing or native iOS build.

## Earlier preview

The [7.0.0 package](https://railai-sentinel-x.vercel.app/RailAI-7-Android.apk) remains available under its original ID. Its SHA-256 is `293be519dc0adea6a36fcea741ecdc37a975d369f6e5aa41382d95f00f882f7a`. The 7.0.1 preview installs separately.
