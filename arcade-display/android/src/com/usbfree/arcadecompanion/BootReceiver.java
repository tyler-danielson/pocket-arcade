package com.usbfree.arcadecompanion;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;

/** Ask the OS to restore the cabinet display after boot. Never dismiss the device lock. */
public final class BootReceiver extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent intent) {
        if (!Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) return;
        SharedPreferences prefs = context.getSharedPreferences("companion", Context.MODE_PRIVATE);
        if (!prefs.contains("server") || !prefs.getBoolean("start_on_boot", true)) return;
        try {
            context.startActivity(new Intent(context, CompanionActivity.class)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP));
        } catch (SecurityException ignored) {
            // Some builds only allow the user's chosen Home app to start at boot.
        }
    }
}
