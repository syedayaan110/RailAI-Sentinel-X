package in.sentinelx.railai.preview701;

import android.content.Context;
import android.graphics.*;
import android.os.SystemClock;
import android.view.View;

final class Gauge extends View {
  final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);

  Gauge(Context context) {
    super(context);
  }

  @Override
  protected void onDraw(Canvas canvas) {
    float w = getWidth(), h = getHeight(), d = getResources().getDisplayMetrics().density;
    float center = w / 2, r = Math.min(w * .35f, h * .48f), top = h * .09f;
    Ride.Session s = Ride.session;
    Motion m = s == null ? null : s.motion;
    double speed =
        m != null && s.active && m.fresh(SystemClock.elapsedRealtime()) ? m.speed : Double.NaN;
    String digits = Double.isFinite(speed) ? Long.toString(Math.round(speed)) : "—";
    String legend =
        !Double.isFinite(speed)
            ? "Speed unavailable"
            : m.estimated ? "km/h   ·   estimated" : "km/h   ·   GPS";
    setContentDescription(digits + " " + legend);
    p.setStyle(Paint.Style.FILL);
    p.setColor(0xff063d42);
    canvas.drawRoundRect(0, 0, w, h, d * 16, d * 16, p);
    p.setStrokeWidth(10 * d);
    p.setStrokeCap(Paint.Cap.ROUND);
    p.setStyle(Paint.Style.STROKE);
    p.setColor(0xff346466);
    canvas.drawArc(center - r, top, center + r, top + r * 2, 180, 180, false, p);
    if (Double.isFinite(speed)) {
      p.setColor(0xffffb548);
      canvas.drawArc(
          center - r,
          top,
          center + r,
          top + r * 2,
          180,
          (float) Math.min(speed / 200 * 180, 180),
          false,
          p);
    }
    p.setStyle(Paint.Style.FILL);
    p.setColor(Color.WHITE);
    p.setTextAlign(Paint.Align.CENTER);
    p.setTypeface(Typeface.DEFAULT_BOLD);
    p.setTextSize(47 * d);
    canvas.drawText(digits, center, h * .49f, p);
    p.setTypeface(Typeface.DEFAULT);
    p.setTextSize(14 * d);
    canvas.drawText(legend, center, h * .62f, p);
    p.setTextSize(12 * d);
    p.setColor(0xffc1dfdd);
    canvas.drawText("0", center - r, h * .68f, p);
    canvas.drawText("200+", center + r, h * .68f, p);
    float left = w * .09f, width = w - 2 * left;
    p.setStrokeWidth(1.8f * d);
    p.setColor(0xff58b2af);
    canvas.drawLine(left, h * .92f, w - left, h * .92f, p);
    if (m == null || m.size < 2) return;
    p.setColor(0xff92f6df);
    float scale = h * .16f / (float) Math.max(30, m.peak);
    for (int i = 1; i < m.size; i++) {
      float x = left + (i - 1) * width / (m.size - 1);
      canvas.drawLine(
          x,
          h * .92f - (float) m.trail[i - 1] * scale,
          x + width / (m.size - 1),
          h * .92f - (float) m.trail[i] * scale,
          p);
    }
  }
}
