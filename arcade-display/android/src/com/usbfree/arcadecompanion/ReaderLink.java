package com.usbfree.arcadecompanion;

import android.security.keystore.KeyProperties;
import android.security.keystore.KeyProtection;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.Arrays;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;
import org.json.JSONObject;

/** Native-only requests, with the signed-in panel cookie and its CSRF token. */
final class ReaderLink {
    private static final String ALIAS = "companion.card-reader.v1";

    private static KeyStore store() throws Exception {
        KeyStore keys = KeyStore.getInstance("AndroidKeyStore");
        keys.load(null);
        return keys;
    }

    static void pair(String code) throws Exception {
        String value = code.replaceAll("[\\s-]", "");
        if (!value.matches("[a-fA-F0-9]{32}")) throw new IllegalArgumentException();
        byte[] bytes = new byte[16];
        for (int i = 0; i < 16; i++)
            bytes[i] = (byte)Integer.parseInt(value.substring(i*2, i*2+2), 16);
        try {
            store().setEntry(ALIAS, new KeyStore.SecretKeyEntry(new SecretKeySpec(bytes, "HmacSHA256")),
                    new KeyProtection.Builder(KeyProperties.PURPOSE_SIGN)
                            .setDigests(KeyProperties.DIGEST_SHA256).build());
        } finally { Arrays.fill(bytes, (byte)0); }
    }

    static void forget() throws Exception { store().deleteEntry(ALIAS); }

    private static JSONObject request(String url, String cookie, String csrf, JSONObject payload)
            throws Exception {
        HttpURLConnection conn = (HttpURLConnection)new URL(url).openConnection();
        try {
            conn.setInstanceFollowRedirects(false);
            conn.setUseCaches(false);
            conn.setConnectTimeout(2200);
            conn.setReadTimeout(2500);
            conn.setRequestProperty("Cookie", cookie);
            if (payload != null) {
                conn.setRequestMethod("POST");
                conn.setRequestProperty("X-Arcade-Control", "1");
                conn.setRequestProperty("X-CSRF-Token", csrf);
                conn.setRequestProperty("Content-Type", "application/json");
                byte[] bytes = payload.toString().getBytes(StandardCharsets.UTF_8);
                conn.setFixedLengthStreamingMode(bytes.length);
                conn.setDoOutput(true);
                try (OutputStream out = conn.getOutputStream()) { out.write(bytes); }
            }
            if (conn.getResponseCode() != 200) throw new IOException("Reader unavailable");
            ByteArrayOutputStream body = new ByteArrayOutputStream();
            try (InputStream in = conn.getInputStream()) {
                byte[] buf = new byte[512];
                int n;
                while ((n = in.read(buf)) != -1) {
                    if (body.size() + n > 4096) throw new IOException("Unexpected reply");
                    body.write(buf,0,n);
                }
            }
            return new JSONObject(body.toString("UTF-8"));
        } finally { conn.disconnect(); }
    }

    static boolean present(String origin, String cookie, byte[] uid,
                           java.util.function.BooleanSupplier current) throws Exception {
        if (cookie == null || !cookie.contains("arcade_admin=") || !current.getAsBoolean())
            throw new IOException();
        SecretKey key = (SecretKey)store().getKey(ALIAS, null);
        JSONObject session = request(origin+"/api/public", cookie, null, null);
        if (!session.getBoolean("authenticated") || session.getBoolean("setup") || !current.getAsBoolean())
            throw new IOException();
        String csrf = session.getString("csrf");
        String url = origin + "/api/panel/reader/";
        JSONObject challenge = request(url+"challenge", cookie, csrf, new JSONObject());
        String nonce = challenge.getString("nonce");
        String proof = CardProof.respond(key, nonce, challenge.getString("server"), uid);
        if (!current.getAsBoolean()) throw new IOException();
        JSONObject payload = new JSONObject().put("nonce",nonce).put("proof",proof);
        return request(url+"present",cookie,csrf,payload).getBoolean("accepted");
    }
}
