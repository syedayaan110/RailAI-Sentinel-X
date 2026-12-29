package in.sentinelx.railai.preview701;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.location.LocationManager;
import android.net.Uri;
import android.os.*;
import android.text.*;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.io.ByteArrayInputStream;
import java.util.*;

public final class Passenger extends Activity {
  private static final String HOST = "railai-sentinel-x.vercel.app", SITE = "https://" + HOST + "/";
  private static final int TEAL = 0xff05786f,
      INK = 0xff102e37,
      DARK = 0xff063d42,
      LIGHT = 0xfff1f6f5,
      MUTED = 0xff46606a,
      PAPER = 0xffffffff,
      GOLD = 0xffffb548;
  private final Handler ui = new Handler(Looper.getMainLooper());
  private final Runnable clock =
      new Runnable() {
        @Override
        public void run() {
          update();
          ui.postDelayed(this, 1000);
        }
      };
  private LinearLayout root, setup, controls, ride;
  private FrameLayout pages;
  private ScrollView onboard;
  private WebView web;
  private Button webTab, nativeTab, pause;
  private TextView status, location, stats, halt, radio, sensors;
  private EditText number;
  private Spinner duration;
  private CheckBox signal, motion;
  private Gauge gauge;
  private boolean nativePage;
  private final int[] minutes = {30, 60, 120, 240, 480, 720, 1440};

  private int dp(int n) {
    return Math.round(n * getResources().getDisplayMetrics().density);
  }

  private GradientDrawable shape(int color, int radius) {
    GradientDrawable d = new GradientDrawable();
    d.setColor(color);
    d.setCornerRadius(dp(radius));
    return d;
  }

  private LinearLayout group(int orientation) {
    LinearLayout l = new LinearLayout(this);
    l.setOrientation(orientation);
    return l;
  }

  private LinearLayout panel(LinearLayout parent) {
    LinearLayout l = group(LinearLayout.VERTICAL);
    l.setBackground(shape(PAPER, 16));
    l.setPadding(dp(18), dp(14), dp(18), dp(14));
    LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
    p.topMargin = dp(12);
    parent.addView(l, p);
    return l;
  }

  private TextView label(LinearLayout p, String title, int size, int color, boolean strong) {
    TextView t = new TextView(this);
    t.setText(title);
    t.setTextColor(color);
    t.setTextSize(size);
    t.setPadding(0, dp(3), 0, dp(4));
    if (strong) t.setTypeface(Typeface.DEFAULT_BOLD);
    p.addView(t, -1, -2);
    return t;
  }

  private Button button(LinearLayout p, String title, int bg, int fg, Runnable click) {
    Button b = new Button(this);
    b.setText(title);
    b.setTextColor(fg);
    b.setAllCaps(false);
    b.setTypeface(Typeface.DEFAULT_BOLD);
    b.setBackground(shape(bg, 11));
    b.setTextSize(16);
    b.setMinHeight(dp(50));
    b.setOnClickListener(v -> click.run());
    LinearLayout.LayoutParams spec = new LinearLayout.LayoutParams(-1, -2);
    if (p.getOrientation() == LinearLayout.HORIZONTAL) {
      spec.width = 0;
      spec.weight = 1;
      spec.setMargins(dp(3), 0, dp(3), 0);
    } else spec.topMargin = dp(10);
    p.addView(b, spec);
    return b;
  }

  private CheckBox option(String title) {
    CheckBox b = new CheckBox(this);
    b.setText(title);
    b.setMinHeight(dp(48));
    b.setTextColor(INK);
    b.setTextSize(15);
    setup.addView(b, -1, -2);
    return b;
  }

  @Override
  public void onCreate(Bundle saved) {
    super.onCreate(saved);
    getWindow().setDecorFitsSystemWindows(false);
    root = group(LinearLayout.VERTICAL);
    root.setBackgroundColor(DARK);
    root.setOnApplyWindowInsetsListener(
        (v, w) -> {
          Insets in =
              w.getInsets(
                  WindowInsets.Type.systemBars()
                      | WindowInsets.Type.displayCutout()
                      | WindowInsets.Type.ime());
          v.setPadding(in.left, in.top, in.right, in.bottom);
          return WindowInsets.CONSUMED;
        });
    setContentView(root);
    pages = new FrameLayout(this);
    root.addView(pages, new LinearLayout.LayoutParams(-1, 0, 1f));
    LinearLayout tabs = group(LinearLayout.HORIZONTAL);
    tabs.setBackgroundColor(DARK);
    tabs.setPadding(dp(7), dp(6), dp(7), dp(6));
    root.addView(tabs, -1, -2);
    webTab = button(tabs, "Train tracker", DARK, PAPER, () -> show(false));
    nativeTab = button(tabs, "On board", DARK, PAPER, () -> show(true));
    buildTracker();
    buildRide();
    show(
        "dashboard".equals(getIntent().getAction())
            || Ride.session != null
            || (saved != null && saved.getBoolean("native")));
  }

  @Override
  protected void onSaveInstanceState(Bundle b) {
    b.putBoolean("native", nativePage);
    super.onSaveInstanceState(b);
  }

  @Override
  protected void onNewIntent(Intent i) {
    super.onNewIntent(i);
    if ("dashboard".equals(i.getAction())) show(true);
  }

  private void show(boolean nativeView) {
    nativePage = nativeView;
    if (nativeView) getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
    else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
    nativeTab.setTextColor(nativeView ? INK : PAPER);
    nativeTab.setBackground(shape(nativeView ? GOLD : DARK, 11));
    webTab.setTextColor(nativeView ? PAPER : INK);
    webTab.setBackground(shape(nativeView ? DARK : GOLD, 11));
    pages.getChildAt(0).setVisibility(nativeView ? View.GONE : View.VISIBLE);
    onboard.setVisibility(nativeView ? View.VISIBLE : View.GONE);
    if (web != null) {
      if (nativeView) web.onPause();
      else web.onResume();
    }
    update();
  }

  private static boolean trusted(Uri uri) {
    return "https".equals(uri.getScheme())
        && HOST.equals(uri.getHost())
        && uri.getUserInfo() == null
        && (uri.getPort() == -1 || uri.getPort() == 443);
  }

  private void buildTracker() {
    FrameLayout frame = new FrameLayout(this);
    frame.setBackgroundColor(LIGHT);
    pages.addView(frame);
    LinearLayout warning = group(LinearLayout.VERTICAL);
    warning.setPadding(dp(25), dp(40), dp(25), dp(20));
    label(warning, "RailAI", 28, DARK, true);
    label(
        warning,
        "Open On board for the offline speedometer. Train reports need internet and a current"
            + " Android System WebView.",
        17,
        INK,
        false);
    button(
        warning,
        "Reload train tracker",
        TEAL,
        PAPER,
        () -> {
          if (web == null) recreate();
          else {
            web.setVisibility(View.VISIBLE);
            web.loadUrl(SITE);
          }
        });
    frame.addView(warning);
    try {
      web = new WebView(this);
    } catch (RuntimeException e) {
      return;
    }
    frame.addView(web);
    WebSettings s = web.getSettings();
    s.setJavaScriptEnabled(true);
    s.setDomStorageEnabled(true);
    s.setAllowFileAccess(false);
    s.setAllowContentAccess(false);
    s.setGeolocationEnabled(true);
    s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
    CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
    web.setWebViewClient(
        new WebViewClient() {
          @Override
          public boolean shouldOverrideUrlLoading(WebView w, WebResourceRequest q) {
            if (trusted(q.getUrl())) return false;
            if (q.isForMainFrame() && q.hasGesture() && "https".equals(q.getUrl().getScheme())) {
              try {
                startActivity(
                    new Intent(Intent.ACTION_VIEW, q.getUrl())
                        .addCategory(Intent.CATEGORY_BROWSABLE));
              } catch (ActivityNotFoundException ex) {
                toast("No browser available");
              }
            }
            return true;
          }

          @Override
          public WebResourceResponse shouldInterceptRequest(WebView w, WebResourceRequest q) {
            Uri u = q.getUrl();
            if (trusted(u)) return null;
            if (!q.isForMainFrame()
                && "https".equals(u.getScheme())
                && Arrays.asList(
                        "unpkg.com",
                        "tile.openstreetmap.org",
                        "cdn.jsdelivr.net",
                        "fonts.gstatic.com",
                        "fonts.googleapis.com",
                        "upload.wikimedia.org")
                    .contains(u.getHost())) return null;
            return new WebResourceResponse(
                "text/plain", "utf-8", new ByteArrayInputStream(new byte[0]));
          }

          @Override
          public void onReceivedError(WebView w, WebResourceRequest q, WebResourceError error) {
            if (q.isForMainFrame()) w.setVisibility(View.GONE);
          }

          @Override
          public void onReceivedHttpError(
              WebView w, WebResourceRequest q, WebResourceResponse error) {
            if (q.isForMainFrame()) w.setVisibility(View.GONE);
          }
        });
    web.setWebChromeClient(
        new WebChromeClient() {
          @Override
          public void onGeolocationPermissionsShowPrompt(
              String origin, GeolocationPermissions.Callback cb) {
            if (!trusted(Uri.parse(origin)) || nativePage || isFinishing()) {
              cb.invoke(origin, false, false);
              return;
            }
            if (!fine()) {
              cb.invoke(origin, false, false);
              new AlertDialog.Builder(Passenger.this)
                  .setTitle("Website location")
                  .setMessage(
                      "Allow location in Android, then try the web map again. You can also track"
                          + " locally under On board.")
                  .setPositiveButton(
                      "Ask Android", (d, v) -> requestPermissions(locationPermissions(), 8))
                  .setNegativeButton("Cancel", null)
                  .show();
              return;
            }
            new AlertDialog.Builder(Passenger.this)
                .setTitle("Use location in RailAI web?")
                .setMessage(
                    "Allow the RailAI website to access this device’s location for its web map?"
                        + " Stop web tracking in that page. The native ride has separate controls.")
                .setPositiveButton("Allow", (d, v) -> cb.invoke(origin, true, false))
                .setNegativeButton("Decline", (d, v) -> cb.invoke(origin, false, false))
                .setOnCancelListener(d -> cb.invoke(origin, false, false))
                .show();
          }
        });
    web.loadUrl(SITE);
  }

  private void buildRide() {
    onboard = new ScrollView(this);
    onboard.setBackgroundColor(LIGHT);
    pages.addView(onboard);
    LinearLayout content = group(LinearLayout.VERTICAL);
    content.setPadding(dp(14), dp(12), dp(14), dp(24));
    onboard.addView(content, -1, -2);
    label(content, "RailAI   /   ON BOARD", 13, TEAL, true);
    label(content, "Your speed", 28, INK, true);
    status = label(content, "", 15, MUTED, false);
    gauge = new Gauge(this);
    content.addView(gauge, -1, dp(215));
    controls = group(LinearLayout.HORIZONTAL);
    controls.setPadding(0, dp(12), 0, 0);
    content.addView(controls, -1, -2);
    pause =
        button(
            controls,
            "Pause",
            TEAL,
            PAPER,
            () -> {
              if (Ride.session != null && Ride.session.active) command(Ride.PAUSE);
              else begin();
            });
    button(controls, "End & erase", 0xfff8e5dc, 0xff903d18, () -> command(Ride.STOP));
    setup = panel(content);
    label(setup, "Start a private ride", 19, INK, true);
    label(
        setup,
        "Track this phone using GPS and network location, even when the screen is locked. Your"
            + " train number is a label only. End the ride when you get off.",
        15,
        MUTED,
        false);
    number = new EditText(this);
    number.setInputType(InputType.TYPE_CLASS_NUMBER);
    number.setHint("Your train number");
    number.setFilters(new InputFilter[] {new InputFilter.LengthFilter(6)});
    number.setSaveEnabled(false);
    number.setTextColor(INK);
    number.setTextSize(17);
    number.setMinHeight(dp(55));
    setup.addView(number, -1, -2);
    label(setup, "Stop automatically after", 14, TEAL, true);
    duration = new Spinner(this);
    ArrayAdapter<String> a =
        new ArrayAdapter<>(
            this,
            android.R.layout.simple_spinner_item,
            new String[] {
              "30 minutes", "1 hour", "2 hours", "4 hours", "8 hours", "12 hours", "24 hours"
            });
    a.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
    duration.setAdapter(a);
    duration.setSelection(1);
    setup.addView(duration, -1, dp(50));
    signal = option("Show serving cell signal and count cell changes");
    motion = option("Show phone motion and atmospheric pressure");
    label(
        setup,
        "No native measurements are uploaded. Readings stay in memory until you end the ride or the"
            + " timer expires. Location and notifications are required.",
        14,
        MUTED,
        false);
    button(setup, "Start device tracking", TEAL, PAPER, this::begin);
    ride = group(LinearLayout.VERTICAL);
    content.addView(ride, -1, -2);
    LinearLayout p = panel(ride);
    label(p, "Device location", 18, TEAL, true);
    location = label(p, "", 16, INK, false);
    radio = label(p, "", 15, MUTED, false);
    sensors = label(p, "", 15, MUTED, false);
    p = panel(ride);
    label(p, "Journey readings", 18, TEAL, true);
    stats = label(p, "", 16, INK, false);
    halt = label(p, "", 15, MUTED, false);
    label(
        content,
        "Estimates for this phone only. A stop can reflect passenger movement or poor reception."
            + " Never use for train operations.",
        13,
        MUTED,
        false);
  }

  private void toast(String text) {
    Toast.makeText(this, text, Toast.LENGTH_LONG).show();
  }

  private boolean fine() {
    return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)
        == PackageManager.PERMISSION_GRANTED;
  }

  private String[] locationPermissions() {
    return new String[] {
      Manifest.permission.ACCESS_COARSE_LOCATION, Manifest.permission.ACCESS_FINE_LOCATION
    };
  }

  private void begin() {
    if (Ride.session == null && !number.getText().toString().matches("[0-9]{5,6}")) {
      number.setError("Enter 5 or 6 digits");
      number.requestFocus();
      return;
    }
    if (!fine()) {
      requestPermissions(locationPermissions(), 1);
      return;
    }
    if (Build.VERSION.SDK_INT >= 33
        && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
            != PackageManager.PERMISSION_GRANTED) {
      requestPermissions(new String[] {Manifest.permission.POST_NOTIFICATIONS}, 2);
      return;
    }
    if (!Ride.allowed(getSystemService(NotificationManager.class))) {
      toast("Allow RailAI notifications in Settings for ride controls.");
      return;
    }
    if (!getSystemService(LocationManager.class).isLocationEnabled()) {
      toast("Turn on device location in Settings.");
      return;
    }
    if (Ride.session == null) {
      Ride.session =
          new Ride.Session(
              number.getText().toString(),
              minutes[duration.getSelectedItemPosition()],
              signal.isChecked(),
              motion.isChecked());
      number.setText("");
      signal.setChecked(false);
      motion.setChecked(false);
    }
    command(Ride.START);
    onboard.scrollTo(0, 0);
  }

  private void command(String action) {
    Intent command = new Intent(this, Ride.class).setAction(action);
    try {
      if (action.equals(Ride.START)) startForegroundService(command);
      else if (Ride.session != null && !Ride.session.active && action.equals(Ride.STOP)) {
        Ride.session = null;
        Ride.status = "Journey ended";
      } else startService(command);
    } catch (RuntimeException e) {
      stopService(new Intent(this, Ride.class));
      Ride.session = null;
      Ride.status = "Check ride permissions in Settings.";
    }
    ui.postDelayed(this::update, 250);
  }

  @Override
  public void onRequestPermissionsResult(int code, String[] keys, int[] result) {
    super.onRequestPermissionsResult(code, keys, result);
    if (code == 8) {
      toast(fine() ? "Try location again on the website." : "Precise location was not granted.");
      return;
    }
    if (result.length > 0
        && fine()
        && (code == 1 || (code == 2 && result[0] == PackageManager.PERMISSION_GRANTED))) begin();
    else toast("Ride not started. Allow precise location and notifications in Settings.");
  }

  @Override
  public void onResume() {
    super.onResume();
    if (web != null && !nativePage) web.onResume();
    ui.post(clock);
  }

  @Override
  public void onPause() {
    ui.removeCallbacks(clock);
    if (web != null) web.onPause();
    super.onPause();
  }

  @Override
  public void onDestroy() {
    if (web != null) {
      ((ViewGroup) web.getParent()).removeView(web);
      web.destroy();
    }
    super.onDestroy();
  }

  @Override
  public void onBackPressed() {
    if (nativePage) show(false);
    else if (web != null && web.canGoBack()) web.goBack();
    else super.onBackPressed();
  }

  static String value(double n) {
    return Double.isFinite(n) ? String.format(Locale.US, "%.1f", n) : "—";
  }

  static String duration(long ms) {
    return String.format(
        Locale.US, "%d:%02d:%02d", ms / 3600000, (ms / 60000) % 60, (ms / 1000) % 60);
  }

  private void update() {
    Ride.Session s = Ride.session;
    long now = SystemClock.elapsedRealtime();
    if (s != null && !s.active && s.deadline <= now) {
      Ride.session = null;
      s = null;
      Ride.status = "Journey timer ended";
    }
    nativeTab.setText(s != null && s.active ? "●  On board" : "On board");
    if (s == null) {
      stats.setText("");
      radio.setText("");
      location.setText("");
      sensors.setText("");
      halt.setText("");
    }
    if (!nativePage) return;
    setup.setVisibility(s == null ? View.VISIBLE : View.GONE);
    ride.setVisibility(s == null ? View.GONE : View.VISIBLE);
    controls.setVisibility(ride.getVisibility());
    gauge.invalidate();
    status.setText(
        Ride.status
            + (s == null
                ? ""
                : "   ·   "
                    + s.train
                    + "   ·   "
                    + duration(Math.max(0, s.deadline - now))
                    + " left"));
    if (s == null) return;
    pause.setText(s.active ? "Pause" : "Resume");
    Motion m = s.motion;
    if (!s.active) location.setText("Paused. Resume to get a new fix.");
    else if (!m.fresh(now))
      location.setText(
          "Waiting for a fresh fix. Check location settings or move closer to a window.");
    else {
      String kind = m.coarse ? "Network estimate" : "GPS";
      String when =
          android.text.format.DateFormat.getTimeFormat(this)
              .format(new Date(System.currentTimeMillis() - now + m.fix));
      location.setText(
          String.format(
                  Locale.US,
                  "%s   ±%.0f m   ·   %s (%d s ago)\n%.5f, %.5f\nBearing %s°   ·   Altitude %s m",
                  kind,
                  m.uncertainty,
                  when,
                  (now - m.fix) / 1000,
                  m.lat,
                  m.lon,
                  value(s.bearing),
                  value(s.elevation))
              + (m.warning.isEmpty() ? "" : "\n" + m.warning));
    }
    if (s.active && s.lastSky > 0 && now - s.lastSky < 30_000)
      location.append("\nGNSS   " + s.used + " of " + s.satellites + " satellites used");
    radio.setVisibility(s.radio && s.active ? View.VISIBLE : View.GONE);
    radio.setText(
        (now - s.lastCell <= 60_000 && s.hasTag ? s.cell : "No recent cell signal")
            + "   ·   "
            + s.changes
            + " serving cell changes");
    sensors.setVisibility(s.sensors && s.active ? View.VISIBLE : View.GONE);
    sensors.setText(
        s.lastSensor == 0 || now - s.lastSensor > 15_000
            ? "No recent motion information"
            : "Phone motion   "
                + value(s.intensity)
                + " m/s²   ·   "
                + value(s.spin)
                + " rad/s\nPressure   "
                + value(s.pressure)
                + " hPa   ·   "
                + value(s.field)
                + " µT");
    long total = m.movingMs + m.stoppedMs;
    stats.setText(
        "Estimated distance   "
            + value(m.metres / 1000)
            + " km\nAverage   "
            + value(total == 0 ? Double.NaN : m.metres * 3600 / total)
            + "   ·   Peak   "
            + value(m.size > 0 ? m.peak : Double.NaN)
            + " km/h\nRecent mean   "
            + value(m.recent())
            + " km/h\nSpeed change   "
            + value(m.fresh(now) ? m.acceleration : Double.NaN)
            + " m/s²\nMoving   "
            + duration(m.movingMs)
            + "\nStationary   "
            + duration(m.stoppedMs));
    halt.setText(
        (m.fresh(now) && m.haltedAt > 0
                ? "Possible halt   " + duration(m.fix - m.haltedAt) + "\n"
                : "")
            + "Completed stops   "
            + m.halts
            + (m.halts > 0 ? "   ·   Last   " + duration(m.lastHalt) : ""));
  }
}
