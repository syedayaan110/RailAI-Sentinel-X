package in.sentinelx.railai.preview701;

import android.Manifest;
import android.app.*;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.hardware.*;
import android.location.*;
import android.os.*;
import android.telephony.*;
import java.util.*;
import java.util.concurrent.ThreadLocalRandom;

/** Only an explicit request from the visible native activity can start a session. */
public final class Ride extends Service implements LocationListener, SensorEventListener {
  static final String CHANNEL = "journey", START = "start", PAUSE = "pause", STOP = "stop";
  private static final int NOTIFICATION = 70;
  // The service and activity use the same main thread. Sessions never survive process death.
  static Session session;
  static String status = "Ready to start";

  static final class Session {
    final Motion motion = new Motion();
    final String train;
    final long deadline;
    final boolean radio, sensors;
    final int salt = ThreadLocalRandom.current().nextInt();
    int lastTag, changes, satellites, used;
    boolean active, hasTag;
    long lastCell, lastSensor, lastSky;
    double intensity = Double.NaN,
        pressure = Double.NaN,
        field = Double.NaN,
        spin = Double.NaN,
        elevation = Double.NaN,
        bearing = Double.NaN;
    String cell = "No recent signal reading";

    Session(String train, int minutes, boolean radio, boolean sensors) {
      this.train = train;
      this.radio = radio;
      this.sensors = sensors;
      deadline = SystemClock.elapsedRealtime() + 60_000L * minutes;
    }

    void wipe() {
      active = false;
      motion.clearPosition();
      lastTag = 0;
      hasTag = false;
      lastCell = lastSensor = lastSky = 0;
      satellites = used = 0;
      cell = "";
      elevation = bearing = intensity = pressure = field = spin = Double.NaN;
    }
  }

  private final Handler handler = new Handler(Looper.getMainLooper());
  private LocationManager location;
  private SensorManager sensors;
  private NotificationManager alerts;
  private Session current;
  private boolean relaxed;
  private long nextCell;
  private boolean skyActive;
  private final GnssStatus.Callback sky =
      new GnssStatus.Callback() {
        @Override
        public void onSatelliteStatusChanged(GnssStatus status) {
          if (current == null || !current.active) return;
          current.lastSky = SystemClock.elapsedRealtime();
          current.satellites = status.getSatelliteCount();
          current.used = 0;
          for (int i = 0; i < current.satellites; i++) if (status.usedInFix(i)) current.used++;
        }
      };
  private int generation;
  private String lastMessage = "";

  private final Runnable tick =
      new Runnable() {
        public void run() {
          if (current == null || !current.active) return;
          long now = SystemClock.elapsedRealtime();
          if (now >= current.deadline) {
            end(false, "Journey timer ended");
            return;
          }
          if (!permission(Manifest.permission.ACCESS_FINE_LOCATION) || !notificationsEnabled()) {
            end(false, "Permission or notification access changed");
            return;
          }
          if (current.radio && now >= nextCell) {
            nextCell = now + 30_000;
            inspectSignal();
          }
          Motion m = current.motion;
          if (!m.fresh(now) && relaxed && !requestFixes(false)) return;
          String message =
              !m.fresh(now)
                  ? "Waiting for location"
                  : m.haltedAt > 0 ? "Possible halt • stationary" : "On board • device tracking";
          if (current.active && !message.equals(lastMessage)) {
            lastMessage = message;
            alerts.notify(NOTIFICATION, notice(message));
          }
          if (current.active) handler.postDelayed(this, 2000);
        }
      };

  @Override
  public void onCreate() {
    location = getSystemService(LocationManager.class);
    sensors = getSystemService(SensorManager.class);
    alerts = getSystemService(NotificationManager.class);
    alerts.createNotificationChannel(
        new NotificationChannel(CHANNEL, "Active ride", NotificationManager.IMPORTANCE_LOW));
  }

  static boolean allowed(NotificationManager n) {
    NotificationChannel c = n.getNotificationChannel(CHANNEL);
    return n.areNotificationsEnabled()
        && (c == null || c.getImportance() != NotificationManager.IMPORTANCE_NONE);
  }

  private boolean notificationsEnabled() {
    return allowed(alerts);
  }

  private boolean permission(String name) {
    return checkSelfPermission(name) == PackageManager.PERMISSION_GRANTED;
  }

  private Notification notice(String message) {
    Intent start =
        new Intent(this, Passenger.class)
            .setAction("dashboard")
            .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP);
    return new Notification.Builder(this, CHANNEL)
        .setSmallIcon(R.drawable.signal)
        .setOngoing(true)
        .setOnlyAlertOnce(true)
        .setVisibility(Notification.VISIBILITY_PRIVATE)
        .setContentTitle("RailAI journey active")
        .setContentText(message)
        .setContentIntent(PendingIntent.getActivity(this, 0, start, PendingIntent.FLAG_IMMUTABLE))
        .addAction(action(PAUSE, "Pause", 1))
        .addAction(action(STOP, "Stop", 2))
        .build();
  }

  private Notification.Action action(String command, String label, int id) {
    PendingIntent pi =
        PendingIntent.getService(
            this,
            id,
            new Intent(this, Ride.class).setAction(command),
            PendingIntent.FLAG_IMMUTABLE);
    return new Notification.Action.Builder(null, label, pi).build();
  }

  @Override
  public int onStartCommand(Intent intent, int flags, int id) {
    String command = intent == null ? "" : intent.getAction();
    if (!START.equals(command) || session == null) {
      end(PAUSE.equals(command), PAUSE.equals(command) ? "Paused" : "Journey ended");
      return START_NOT_STICKY;
    }
    if (current != null && current.active) return START_NOT_STICKY;
    current = session;
    if (!permission(Manifest.permission.ACCESS_FINE_LOCATION)
        || !notificationsEnabled()
        || current.deadline <= SystemClock.elapsedRealtime()) {
      end(false, "Check ride time, location and notification permissions");
      return START_NOT_STICKY;
    }
    try {
      startForeground(NOTIFICATION, notice("Starting location updates"));
      current.active = true;
      status = "Tracking";
      nextCell = 0;
      if (!requestFixes(false)) return START_NOT_STICKY;
      try {
        skyActive = location.registerGnssStatusCallback(getMainExecutor(), sky);
      } catch (RuntimeException unsupported) {
        skyActive = false;
      }
      if (current.sensors && sensors != null) {
        for (int type :
            new int[] {
              Sensor.TYPE_LINEAR_ACCELERATION,
              Sensor.TYPE_GYROSCOPE,
              Sensor.TYPE_PRESSURE,
              Sensor.TYPE_MAGNETIC_FIELD
            }) {
          Sensor sensor = sensors.getDefaultSensor(type);
          if (sensor != null)
            sensors.registerListener(this, sensor, SensorManager.SENSOR_DELAY_NORMAL);
        }
      }
      handler.post(tick);
    } catch (RuntimeException unavailable) {
      end(false, "Unable to start. Check device permissions.");
    }
    return START_NOT_STICKY;
  }

  private boolean requestFixes(boolean slow) {
    relaxed = slow;
    try {
      location.removeUpdates(this);
    } catch (SecurityException revoked) {
      end(false, "Location permission removed");
      return false;
    }
    int providers = 0;
    for (String source :
        new String[] {LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER}) {
      try {
        if (!location.getAllProviders().contains(source)) continue;
        long period = slow ? 20_000 : source.equals(LocationManager.GPS_PROVIDER) ? 5000 : 15_000;
        location.requestLocationUpdates(source, period, 0, this, Looper.getMainLooper());
        providers++;
      } catch (SecurityException | IllegalArgumentException ignored) {
        /* Try another provider. */
      }
    }
    if (providers == 0) end(false, "No supported location provider");
    return providers > 0;
  }

  @Override
  public void onLocationChanged(Location p) {
    Session s = current;
    if (s == null || !s.active || !p.hasAccuracy()) return;
    long now = SystemClock.elapsedRealtime();
    if (now >= s.deadline) {
      end(false, "Journey timer ended");
      return;
    }
    if (Build.VERSION.SDK_INT >= 31 ? p.isMock() : p.isFromMockProvider()) {
      s.motion.clearPosition();
      s.motion.warning = "Test position skipped";
      return;
    }
    double mps =
        p.hasSpeed() && (!p.hasSpeedAccuracy() || p.getSpeedAccuracyMetersPerSecond() <= 2.5)
            ? p.getSpeed()
            : Double.NaN;
    if (s.motion.accept(
        now,
        p.getElapsedRealtimeNanos() / 1_000_000,
        p.getLatitude(),
        p.getLongitude(),
        p.getAccuracy(),
        mps,
        LocationManager.NETWORK_PROVIDER.equals(p.getProvider()))) {
      s.bearing =
          p.hasBearing() && (!p.hasBearingAccuracy() || p.getBearingAccuracyDegrees() <= 30)
              ? p.getBearing()
              : Double.NaN;
      s.elevation =
          p.hasAltitude() && p.hasVerticalAccuracy() && p.getVerticalAccuracyMeters() <= 30
              ? p.getAltitude()
              : Double.NaN;
      boolean slow = s.motion.haltedAt > 0 && s.motion.speed < 2;
      if (slow != relaxed) requestFixes(slow);
    }
  }

  @Override
  public void onSensorChanged(SensorEvent e) {
    if (current == null || !current.active || SystemClock.elapsedRealtime() >= current.deadline)
      return;
    float[] a = e.values;
    current.lastSensor = SystemClock.elapsedRealtime();
    if (e.sensor.getType() == Sensor.TYPE_PRESSURE) current.pressure = a[0];
    else {
      double magnitude = Math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]);
      if (e.sensor.getType() == Sensor.TYPE_GYROSCOPE) current.spin = magnitude;
      else if (e.sensor.getType() == Sensor.TYPE_MAGNETIC_FIELD) current.field = magnitude;
      else current.intensity = magnitude;
    }
  }

  @Override
  public void onAccuracyChanged(Sensor sensor, int accuracy) {}

  private void inspectSignal() {
    TelephonyManager tm = getSystemService(TelephonyManager.class);
    int run = generation;
    if (tm == null) return;
    try {
      tm.requestCellInfoUpdate(
          getMainExecutor(),
          new TelephonyManager.CellInfoCallback() {
            @Override
            public void onCellInfo(List<CellInfo> cells) {
              if (run != generation || current == null || !current.active) return;
              for (CellInfo c : cells) {
                if (!c.isRegistered()
                    || c.getCellConnectionStatus() == CellInfo.CONNECTION_SECONDARY_SERVING)
                  continue;
                long time = c.getTimestampMillis();
                if (time <= current.lastCell || SystemClock.elapsedRealtime() - time > 60_000)
                  continue;
                String tech =
                    c instanceof CellInfoNr
                        ? "5G"
                        : c instanceof CellInfoLte
                            ? "LTE"
                            : c instanceof CellInfoGsm
                                ? "GSM"
                                : c instanceof CellInfoWcdma ? "WCDMA" : "Cell";
                int tag = c.getCellIdentity().hashCode() ^ current.salt;
                if (current.hasTag && current.lastTag != tag) current.changes++;
                current.lastTag = tag;
                current.hasTag = true;
                current.lastCell = time;
                int dbm = c.getCellSignalStrength().getDbm();
                current.cell = tech + (dbm < 0 && dbm >= -160 ? "  " + dbm + " dBm" : "");
                break;
              }
            }
          });
    } catch (RuntimeException unsupported) {
      current.cell = "Signal data unavailable";
    }
  }

  private void detach() {
    generation++;
    handler.removeCallbacksAndMessages(null);
    if (location != null) {
      try {
        location.removeUpdates(this);
        if (skyActive) location.unregisterGnssStatusCallback(sky);
      } catch (SecurityException revoked) {
        /* Permission changed during cleanup. */
      }
      skyActive = false;
    }
    if (sensors != null) sensors.unregisterListener(this);
    if (current != null) current.wipe();
    current = null;
  }

  private void end(boolean pause, String reason) {
    detach();
    if (!pause) session = null;
    status = reason;
    stopForeground(STOP_FOREGROUND_REMOVE);
    stopSelf();
  }

  @Override
  public void onDestroy() {
    if (current != null && current.active) {
      session = null;
      status = "Journey stopped";
    }
    detach();
    super.onDestroy();
  }

  @Override
  public IBinder onBind(Intent i) {
    return null;
  }
}
