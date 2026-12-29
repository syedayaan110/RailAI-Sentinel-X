package in.sentinelx.railai.preview701;

/** Pure JVM estimator. Units are monotonic milliseconds, metres and km/h. */
final class Motion {
  static final long MAX_GAP = 45_000;
  long fix, anchor, startSlow, startFast, haltedAt, lastHalt, stoppedMs, movingMs;
  int slowCount, fastCount, halts, size;
  double lat, lon, uncertainty, metres, peak, anchorLat, anchorLon, anchorError;
  double speed = Double.NaN, acceleration = Double.NaN;
  double slowLat, slowLon;
  boolean estimated, coarse;
  String warning = "";
  final double[] trail = new double[60];

  static double distance(double a, double b, double x, double y) {
    double s = Math.sin(Math.toRadians(x - a) / 2);
    double t = Math.sin(Math.toRadians(y - b) / 2);
    double h = s * s + t * t * Math.cos(Math.toRadians(a)) * Math.cos(Math.toRadians(x));
    return 12_742_000 * Math.asin(Math.min(1, Math.sqrt(h)));
  }

  boolean fresh(long now) {
    return fix > 0 && now >= fix && now - fix <= (haltedAt > 0 ? MAX_GAP : 23_000);
  }

  void clearPosition() {
    fix = anchor = startSlow = startFast = haltedAt = 0;
    lat = lon = anchorLat = anchorLon = slowLat = slowLon = 0;
    slowCount = fastCount = 0;
    speed = acceleration = Double.NaN;
    size = 0;
    warning = "";
  }

  boolean accept(
      long now, long time, double x, double y, double error, double reportedMps, boolean network) {
    if (time <= fix
        || time > now
        || now - time > 15_000
        || !(error > 0 && error <= 2000)
        || !(Math.abs(x) <= 90 && Math.abs(y) <= 180)) return false;
    if (network && !coarse && uncertainty <= 40 && fresh(now)) return false;
    long elapsed = time - fix;
    boolean linked = fix > 0 && elapsed <= MAX_GAP && !coarse && !network;
    if (linked
        && (elapsed < 1000 || distance(lat, lon, x, y) > elapsed * .11 + uncertainty + error)) {
      if (elapsed >= 1000) {
        warning = "Position jump ignored";
        speed = acceleration = Double.NaN;
        startSlow = haltedAt = startFast = 0;
        slowCount = fastCount = 0;
      }
      return false;
    }
    double prior = speed;
    if (!linked || error > 40 || uncertainty > 40) {
      clearPosition();
      linked = false;
    }
    lat = x;
    lon = y;
    fix = time;
    uncertainty = error;
    coarse = network;
    if (error > 40 || network) {
      warning = network ? "Approximate network position" : "Weak GPS";
      return true;
    }
    warning = "";
    double kmh = reportedMps * 3.6;
    estimated = !(kmh >= 0 && kmh <= 396);
    // A speed estimate cannot imply sustained fast travel between two precise,
    // almost stationary fixes. Re-estimate from position before counting distance.
    if (!estimated && linked && elapsed >= 5000 && reportedMps >= 10
        && distance(anchorLat, anchorLon, x, y) <= error + anchorError
        && reportedMps * elapsed / 1000 > 4 * (error + anchorError)) {
      estimated = true;
    }
    if (estimated && (anchor == 0 || time - anchor < 5000)) {
      if (anchor == 0) setAnchor();
      speed = Double.NaN;
      acceleration = Double.NaN;
      return true;
    }
    if (estimated) {
      double change = distance(anchorLat, anchorLon, x, y);
      if (change <= Math.max(8, error + anchorError)) {
        if (time - anchor < 15_000) {
          if (speed != 0 || error + anchorError > 30) speed = Double.NaN;
          acceleration = Double.NaN;
          return true;
        }
        if (error + anchorError > 30) {
          clearPosition();
          warning = "Waiting for a better fix";
          return false;
        }
        kmh = 0;
      } else kmh = change * 3600 / (time - anchor);
    }
    long dt = linked ? time - anchor : 0;
    setAnchor();
    if (kmh > 396) {
      speed = Double.NaN;
      warning = "Unreliable speed";
      return true;
    }
    acceleration =
        Double.isFinite(prior) && dt > 0 ? (kmh - prior) * 1000 / (3.6 * dt) : Double.NaN;
    speed = kmh;
    peak = Math.max(peak, kmh);
    if (size == trail.length) System.arraycopy(trail, 1, trail, 0, --size);
    trail[size++] = kmh;
    if (speed < 2) {
      stoppedMs += dt;
      if (startSlow == 0 || distance(slowLat, slowLon, x, y) > 35) {
        startSlow = estimated && dt > 0 ? time - dt : time;
        slowLat = x;
        slowLon = y;
        slowCount = 0;
        haltedAt = 0;
      }
      startFast = 0;
      fastCount = 0;
      if (++slowCount >= 3 && time - startSlow >= 45_000) haltedAt = startSlow;
    } else {
      movingMs += dt;
      metres += kmh * dt / 3600;
      if (haltedAt == 0) startSlow = 0;
      if (speed >= 5) {
        if (startFast == 0) startFast = time;
        if (++fastCount >= 2 && haltedAt > 0) {
          lastHalt = startFast - haltedAt;
          halts++;
          startSlow = haltedAt = 0;
        }
      } else {
        startFast = 0;
        fastCount = 0;
      }
    }
    return true;
  }

  private void setAnchor() {
    anchor = fix;
    anchorLat = lat;
    anchorLon = lon;
    anchorError = uncertainty;
  }

  double recent() {
    if (size == 0) return Double.NaN;
    int count = Math.min(size, 6);
    double sum = 0;
    for (int i = size - count; i < size; i++) sum += trail[i];
    return sum / count;
  }
}
