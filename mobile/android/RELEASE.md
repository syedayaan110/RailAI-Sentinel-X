# RailAI 7.0.1 preview

This Android 11+ preview uses a separate app ID, `in.sentinelx.railai.preview701`, and a temporary preview certificate. It can coexist with 7.0. Keep your previous copy and compare the APK with SHA256SUMS.txt. Device permissions and local trip data are separate.

Two precise, nearly stationary fixes can conflict with a high reported speed. The estimator now falls back to displacement in that case and starts a fresh speed window after interrupted tracking. The checks use simulated readings. Train rides, battery impact and background behaviour still need physical validation. Use station announcements for platform changes.
