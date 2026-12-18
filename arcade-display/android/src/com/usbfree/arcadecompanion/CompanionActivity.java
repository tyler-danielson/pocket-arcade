package com.usbfree.arcadecompanion;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.BroadcastReceiver;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.os.BatteryManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import org.json.JSONObject;

/** An optional display client. The Pi remains the sole profile/PIN/NFC authority. */
public final class CompanionActivity extends Activity {
    private final Handler handler = new Handler(Looper.getMainLooper());
    private WebView web;
    private TabletReader reader;
    private LinearLayout connection;
    private TextView connectionTitle;
    private String origin, sessionScript, readerScript, tabletCss;
    private boolean failed, foreground;
    private SharedPreferences preferences;
    private final Runnable retry = () -> { if (foreground) connect(); };
    private final BroadcastReceiver power = new BroadcastReceiver() {
        @Override public void onReceive(Context context, Intent intent) {
            if (intent.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) != 0)
                getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        }
    };

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        preferences = getSharedPreferences("companion", MODE_PRIVATE);
        origin = Endpoint.initial(preferences.getString("server", null),
                getIntent().getStringExtra("server_url"), deploymentServers(),
                !preferences.getBoolean("relay_migrated_v2", false));
        preferences.edit().putString("server", origin).putBoolean("relay_migrated_v2", true).apply();
        sessionScript = asset("session.js");
        readerScript = asset("reader.js");
        tabletCss = asset("tablet.css");
        FrameLayout root = new FrameLayout(this);
        web = new WebView(this);
        reader = new TabletReader(this, web, preferences);
        web.setBackgroundColor(Color.rgb(11,17,24));
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSupportMultipleWindows(false);
        settings.setMediaPlaybackRequiresUserGesture(true);
        settings.setTextZoom(Math.round(100 * getResources().getConfiguration().fontScale));
        settings.setUserAgentString(settings.getUserAgentString() + " ArcadeCompanion/0.2");
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
        WebView.setWebContentsDebuggingEnabled((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0);
        web.setWebViewClient(new WebViewClient() {
            @Override public void onPageStarted(WebView view, String url, android.graphics.Bitmap favicon) {
                reader.stop();
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return !Endpoint.contains(origin, request.getUrl().toString());
            }
            @Override public void onPageFinished(WebView view, String url) {
                if (failed || !Endpoint.contains(origin, url)) return;
                handler.removeCallbacks(retry);
                connection.setVisibility(View.GONE);
                if (Endpoint.panel(origin, url)) {
                    view.evaluateJavascript("(()=>{if(!document.getElementById('tablet-layout')){const s=document.createElement('style');s.id='tablet-layout';s.textContent="
                            + JSONObject.quote(tabletCss) + ";document.head.append(s);dispatchEvent(new Event('resize'));}})()", null);
                    view.evaluateJavascript(readerScript, ignored -> {
                        if (foreground && !failed) reader.start(origin);
                    });
                }
                view.evaluateJavascript(sessionScript, null);
                CookieManager.getInstance().flush();
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) offline();
            }
            @Override public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse response) {
                if (request.isForMainFrame()) offline();
            }
        });
        root.addView(web, new FrameLayout.LayoutParams(-1,-1));
        connection = new LinearLayout(this);
        connection.setOrientation(LinearLayout.VERTICAL);
        connection.setGravity(Gravity.CENTER);
        connection.setPadding(dp(32),dp(32),dp(32),dp(32));
        connection.setBackgroundColor(Color.rgb(11,17,24));
        connectionTitle = new TextView(this);
        connectionTitle.setTextColor(Color.WHITE);
        connectionTitle.setTextSize(26);
        connectionTitle.setGravity(Gravity.CENTER);
        connection.addView(connectionTitle);
        TextView help = new TextView(this);
        help.setText("Keep the tablet and Pi on the same home network.");
        help.setTextColor(Color.rgb(195,211,224));
        help.setTextSize(18);
        help.setGravity(Gravity.CENTER);
        help.setPadding(0,dp(16),0,dp(24));
        connection.addView(help);
        Button reconnect = new Button(this);
        reconnect.setText("Try again");
        reconnect.setMinHeight(dp(48));
        reconnect.setOnClickListener(v -> connect());
        connection.addView(reconnect, new LinearLayout.LayoutParams(dp(240),-2));
        Button address = new Button(this);
        address.setText("Connection settings");
        address.setMinHeight(dp(48));
        address.setOnClickListener(v -> settings());
        connection.addView(address, new LinearLayout.LayoutParams(dp(240),-2));
        root.addView(connection, new FrameLayout.LayoutParams(-1,-1));
        setContentView(root);
        registerReceiver(power, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        connect();
    }

    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    private String deploymentServers() {
        try {
            Bundle meta = getPackageManager().getApplicationInfo(getPackageName(), PackageManager.GET_META_DATA).metaData;
            return meta == null ? null : meta.getString("companion.servers");
        } catch (PackageManager.NameNotFoundException ignored) { return null; }
    }
    private String asset(String name) {
        try (InputStream input = getAssets().open(name); ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096]; int count;
            while ((count=input.read(buffer)) != -1) output.write(buffer,0,count);
            return output.toString("UTF-8");
        } catch (Exception error) { throw new IllegalStateException("Missing bundled display asset", error); }
    }
    private void connect() {
        reader.stop();
        handler.removeCallbacks(retry);
        failed = false;
        connectionTitle.setText("Connecting to your arcade…");
        connection.setVisibility(View.VISIBLE);
        web.loadUrl(origin + "/admin");
    }
    private void offline() {
        reader.stop();
        failed = true;
        connectionTitle.setText("Reconnecting to your arcade…");
        connection.setVisibility(View.VISIBLE);
        handler.removeCallbacks(retry);
        if (foreground) handler.postDelayed(retry,5000);
    }
    private void settings() {
        EditText input = new EditText(this);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        input.setSingleLine(true);
        input.setText(origin);
        input.setSelectAllOnFocus(true);
        input.setPadding(dp(24),dp(16),dp(24),dp(16));
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle("Arcade Companion address")
                .setView(input).setNegativeButton("Cancel",null).setPositiveButton("Connect",null).create();
        dialog.setOnShowListener(ignored -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String next = Endpoint.normalize(input.getText().toString());
            if (next == null) { input.setError("Enter a server address, such as http://ArcadeCompanion.local:8088"); return; }
            origin = next;
            preferences.edit().putString("server",origin).apply();
            dialog.dismiss(); connect();
        }));
        dialog.show();
    }
    private void fullscreen() {
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }
    @Override public void onWindowFocusChanged(boolean focused) { super.onWindowFocusChanged(focused); if(focused) fullscreen(); }
    @Override public void onResume() {
        super.onResume(); foreground=true;
        if(web!=null) {web.onResume(); if(failed) connect(); else reader.start(origin);}
        fullscreen();
    }
    @Override public void onPause() {
        foreground=false; handler.removeCallbacks(retry);
        reader.stop();
        if(web!=null) web.onPause();
        super.onPause();
    }
    private void chooseHome() {
        try {
            startActivity(new Intent(Settings.ACTION_HOME_SETTINGS));
        } catch (ActivityNotFoundException | SecurityException unavailable) {
            Toast.makeText(this, "This tablet doesn’t offer a Home app chooser.", Toast.LENGTH_LONG).show();
        }
    }
    @Override public void onBackPressed() {
        boolean boot = preferences.getBoolean("start_on_boot", true);
        String[] options = {"Connection", "Card reader", "Open after restart   ·   " + (boot ? "On" : "Off"),
                "Choose Home app", "Exit Companion"};
        new AlertDialog.Builder(this).setTitle("Arcade Companion")
                .setItems(options, (dialog, which) -> {
                    switch (which) {
                        case 0: settings(); break;
                        case 1: reader.settings(origin); break;
                        case 2:
                            preferences.edit().putBoolean("start_on_boot", !boot).apply();
                            Toast.makeText(this, boot ? "Startup request off" : "Startup request on", Toast.LENGTH_SHORT).show();
                            break;
                        case 3: chooseHome(); break;
                        case 4: finish(); break;
                    }
                }).setNegativeButton("Stay here",null).show();
    }
    @Override public void onDestroy() {
        reader.close();
        handler.removeCallbacksAndMessages(null);
        unregisterReceiver(power);
        if(web!=null) {web.stopLoading(); web.destroy();}
        super.onDestroy();
    }
}
