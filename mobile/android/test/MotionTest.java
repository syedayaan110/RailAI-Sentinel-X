package in.sentinelx.railai.preview701;

public final class MotionTest {
  static void check(boolean value, String name) {
    if (!value) throw new AssertionError(name);
  }

  static boolean send(Motion m, long time, double x, double speed) {
    return m.accept(time, time, 0, x, 4, speed, false);
  }

  public static void main(String[] args) {
    Motion m = new Motion();
    check(!m.accept(20_000, 1000, 0, 0, 3, 4, false), "stale");
    check(!m.accept(20_000, 20_000, 91, 0, 3, 4, false), "invalid");
    check(send(m, 21_000, 0, 25) && m.speed == 90, "device speed");
    check(!send(m, 26_000, 15, 22), "reject jump");
    check(send(m, 26_000, .001, 25) && m.metres == 125, "distance");
    check(!m.accept(29_000, 29_000, 0, .001, 20, 0, true), "prefer recent GPS");
    check(
        m.accept(60_000, 60_000, 0, .001, 500, 0, true) && Double.isNaN(m.speed),
        "network location");
    check(send(m, 70_000, 0, Double.NaN) && Double.isNaN(m.speed), "wait");
    check(send(m, 75_000, .001, Double.NaN) && Math.abs(m.speed - 80) < 1, "distance speed");
    for (long t = 80_000; t <= 125_000; t += 5000) send(m, t, .001, 0);
    check(m.haltedAt == 80_000, "backdate");
    send(m, 130_000, .0011, 2);
    check(m.halts == 0, "single motion");
    send(m, 135_000, .0012, 2);
    check(m.halts == 1 && m.lastHalt == 50_000, "resumed");
    check(!m.fresh(165_000), "dropout");
    m.clearPosition();
    check(m.fix == 0 && m.lon == 0 && Double.isNaN(m.speed), "pause");
    check(send(m, 190_000, 0, Double.NaN), "new fix");
    for (long t = 195_000; t <= 260_000; t += 5000) send(m, t, .000002, Double.NaN);
    check(m.haltedAt == 190_000 && m.speed == 0, "jitter suppresses fake movement");
    check(send(m, 320_000, .1, 0) && m.haltedAt == 0, "signal gap resets halt");
    check(!send(m, 320_100, .1, 0), "short interval");
    check(m.accept(326_000, 326_000, 0, .1, 90, 20, false) && Double.isNaN(m.speed), "uncertain");
    check(send(m, 335_000, .1, 150) && Double.isNaN(m.speed), "excessive speed");
    check(send(m, 340_000, .1, 0), "stationary");
    for (long t = 345_000; t < 760_000; t += 5000) send(m, t, .1, 0);
    check(m.size == 60 && m.recent() == 0, "bounded recent history");
    Motion stationary = new Motion();
    send(stationary, 1000, 0, 0);
    send(stationary, 6000, 0, 24);
    check(stationary.metres == 0 && stationary.peak == 0, "reject stationary speed spike");
    stationary.clearPosition();
    check(Double.isNaN(stationary.recent()), "fresh rolling window after reset");
    System.out.println("Motion test passed");
  }
}
