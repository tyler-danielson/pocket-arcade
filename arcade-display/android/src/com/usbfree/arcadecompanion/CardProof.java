package com.usbfree.arcadecompanion;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

/** A card never leaves this reader as an identifier. Only the Pi can match the proof. */
final class CardProof {
    private static final String HEX = "0123456789abcdef";

    static String hex(byte[] bytes) {
        StringBuilder out = new StringBuilder(bytes.length * 2);
        for (byte b : bytes) out.append(HEX.charAt((b & 255) >> 4)).append(HEX.charAt(b & 15));
        return out.toString();
    }

    static boolean valid(byte[] uid) {
        return uid != null && (uid.length == 4 || uid.length == 7 || uid.length == 10);
    }

    private static String sign(SecretKey key, String text) throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        return hex(mac.doFinal(text.getBytes(StandardCharsets.US_ASCII)));
    }

    static String respond(SecretKey key, String nonce, String server, byte[] uid)
            throws GeneralSecurityException {
        if (!valid(uid) || !nonce.matches("[0-9a-f]{48}") || !server.matches("[0-9a-f]{64}")
                || !MessageDigest.isEqual(sign(key, "server/" + nonce).getBytes(StandardCharsets.US_ASCII),
                        server.getBytes(StandardCharsets.US_ASCII)))
            throw new GeneralSecurityException("Check the reader pairing");
        return sign(key, "card/" + nonce + "/" + hex(uid).toUpperCase(java.util.Locale.ROOT));
    }
}
