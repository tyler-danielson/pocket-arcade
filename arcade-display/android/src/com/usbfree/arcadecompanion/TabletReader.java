package com.usbfree.arcadecompanion;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.PendingIntent;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.hardware.usb.UsbDevice;
import android.hardware.usb.UsbManager;
import android.nfc.NfcAdapter;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.text.InputType;
import android.view.View;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.WebView;
import android.widget.EditText;
import android.widget.Toast;
import java.util.Arrays;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.json.JSONObject;

/** Opt-in card input. No JavaScript bridge and no reader activity on the login page. */
final class TabletReader {
    private final Activity activity;
    private final SharedPreferences prefs;
    private final WebView web;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService usb = Executors.newSingleThreadExecutor();
    private final ExecutorService requests = Executors.newSingleThreadExecutor();
    private final Pn532.Presence presence = new Pn532.Presence();
    private Future<?> worker;
    private NfcAdapter nfc;
    private String activeOrigin;
    private volatile int generation;
    private volatile String requestedDevice;
    private boolean busy;

    TabletReader(Activity activity, WebView web, SharedPreferences prefs) {
        this.activity=activity;
        this.web=web;
        this.prefs=prefs;
    }

    private void toast(String message) { Toast.makeText(activity,message,Toast.LENGTH_LONG).show(); }

    private int mode(String origin) {
        return origin.equals(prefs.getString("reader_origin","")) ? prefs.getInt("reader",0) : 0;
    }

    void settings(String origin) {
        boolean builtIn=activity.getPackageManager().hasSystemFeature(PackageManager.FEATURE_NFC);
        boolean usbHost=activity.getPackageManager().hasSystemFeature(PackageManager.FEATURE_USB_HOST);
        String[] rows={"Pi reader", builtIn ? "Built-in NFC" : "Built-in NFC unavailable",
                usbHost ? "USB PN532 on tablet" : "USB host unavailable"};
        new AlertDialog.Builder(activity).setTitle("Card reader")
                .setSingleChoiceItems(rows,mode(origin),(dialog,which)->{
                    dialog.dismiss();
                    if ((which==1 && !builtIn) || (which==2 && !usbHost)) {
                        toast("Use the reader connected to the Pi on this tablet.");
                    } else if (which==0) {
                        stop();
                        prefs.edit().remove("reader").remove("reader_origin").apply();
                        try { ReaderLink.forget(); } catch (Exception ignored) { }
                        activity.recreate();
                    } else pair(origin,which);
                }).setNegativeButton("Cancel",null).show();
    }

    private void pair(String origin, int selected) {
        EditText input=new EditText(activity);
        input.setSingleLine(true);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        input.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        input.setHint("32-character pairing key");
        boolean reuse=mode(origin)!=0;
        AlertDialog dialog=new AlertDialog.Builder(activity).setTitle("Pair tablet reader")
                .setMessage("Use the private reader key for "+origin+". Enroll new cards on the Pi."
                        +(reuse ? " Leave blank to keep your key." : ""))
                .setView(input).setPositiveButton("Connect",null).setNegativeButton("Cancel",null).create();
        dialog.getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        dialog.setOnShowListener(ignored->dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
            try {
                String code=input.getText().toString().trim();
                if (!reuse || !code.isEmpty()) ReaderLink.pair(code);
                input.getText().clear();
                stop();
                requestedDevice=null;
                prefs.edit().putString("reader_origin",origin).putInt("reader",selected).apply();
                dialog.dismiss();
                activity.recreate();
            } catch (Exception error) { input.setError("Check the key and try again."); }
        }));
        dialog.show();
    }

    private void status(int id, String state) {
        main.post(()->{
            if (id==generation && Endpoint.panel(activeOrigin,web.getUrl()))
                web.evaluateJavascript("window.arcadeReaderState && window.arcadeReaderState("+
                        JSONObject.quote(state)+")",null);
        });
    }

    void start(String origin) {
        if (activeOrigin!=null || !Endpoint.panel(origin,web.getUrl())) return;
        int selected=mode(origin);
        if (selected==0) return;
        activeOrigin=origin;
        int id=++generation;
        if (selected==2) {
            status(id,"waiting");
            worker=usb.submit(()->listenUsb(id));
        } else {
            try {
                nfc=NfcAdapter.getDefaultAdapter(activity);
                if (nfc==null || !nfc.isEnabled()) { status(id,"disabled"); return; }
                final NfcAdapter adapter=nfc;
                adapter.enableReaderMode(activity,tag->{
                    if (id!=generation) return;
                    try { adapter.ignore(tag,700,null,null); } catch (RuntimeException ignored) { }
                    tapped(id,tag.getId());
                },NfcAdapter.FLAG_READER_NFC_A | NfcAdapter.FLAG_READER_SKIP_NDEF_CHECK,null);
                status(id,"native");
            } catch (RuntimeException error) { status(id,"disabled"); }
        }
    }

    private void listenUsb(int id) {
        UsbManager manager=activity.getSystemService(UsbManager.class);
        if (manager==null) { status(id,"waiting"); return; }
        while (id==generation && !Thread.currentThread().isInterrupted()) {
            try {
                UsbDevice device=null;
                for (UsbDevice candidate : manager.getDeviceList().values()) {
                    if (!UsbSerial.matches(candidate)) continue;
                    if (device!=null) { status(id,"multiple"); return; }
                    device=candidate;
                }
                if (device==null) {
                    requestedDevice=null;
                    status(id,"waiting");
                } else if (!manager.hasPermission(device)) {
                    status(id,"permission");
                    if (!device.getDeviceName().equals(requestedDevice) && id==generation) {
                        requestedDevice=device.getDeviceName();
                        Intent action=new Intent(activity.getPackageName()+".USB_PERMISSION").setPackage(activity.getPackageName());
                        // Only trust hasPermission on the next pass. No broadcast data is consumed.
                        manager.requestPermission(device,PendingIntent.getBroadcast(activity,0,action,PendingIntent.FLAG_IMMUTABLE));
                    }
                } else {
                    try (UsbSerial port=new UsbSerial(manager,device)) {
                        Pn532 reader=new Pn532(port);
                        reader.start();
                        status(id,"usb");
                        while (id==generation) {
                            byte[] uid=reader.poll();
                            if (id==generation && presence.update(uid,SystemClock.elapsedRealtime())) tapped(id,uid);
                            Thread.sleep(80);
                        }
                    }
                }
            } catch (InterruptedException stopped) {
                return;
            } catch (Exception disconnected) { status(id,"retry"); }
            try { Thread.sleep(1600); } catch (InterruptedException stopped) { return; }
        }
    }

    private void tapped(int id, byte[] uid) {
        if (!CardProof.valid(uid)) return;
        byte[] card=uid.clone();
        main.post(()->{
            if (id!=generation || busy || !activity.hasWindowFocus()
                    || !Endpoint.panel(activeOrigin,web.getUrl())) return;
            String server=activeOrigin;
            String cookie=CookieManager.getInstance().getCookie(server+"/api/public");
            busy=true;
            long limit=SystemClock.elapsedRealtime()+6000;
            requests.execute(()->{
                String result;
                try {
                    boolean ok=ReaderLink.present(server,cookie,card,
                            ()->id==generation && SystemClock.elapsedRealtime()<limit);
                    result=ok ? "Card read" : "Card not recognized or disabled";
                } catch (java.security.GeneralSecurityException error) {
                    result="Check the reader pairing key.";
                } catch (Exception error) {
                    result="Couldn’t confirm the scan. Check the connection and reader pairing.";
                } finally { Arrays.fill(card,(byte)0); }
                String text=result;
                main.post(()->{ busy=false; if (id==generation) toast(text); });
            });
        });
    }

    void stop() {
        generation++;
        activeOrigin=null;
        if (worker!=null) { worker.cancel(true); worker=null; }
        if (nfc!=null) {
            try { nfc.disableReaderMode(activity); } catch (RuntimeException ignored) { }
            nfc=null;
        }
    }

    void close() {
        stop();
        usb.shutdownNow();
        requests.shutdownNow();
        main.removeCallbacksAndMessages(null);
    }
}
