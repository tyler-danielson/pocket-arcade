package com.usbfree.arcadecompanion;

import java.net.URI;
import java.util.Locale;

/** A server origin, never arbitrary HTML, credentials, file URLs or script. */
public final class Endpoint {
    private Endpoint() {}

    /** Migrate only an explicitly retired relay, once. Retain other operator choices. */
    static String initial(String saved, String setup, String servers, boolean migrate) {
        String[] origins = servers == null ? new String[0] : servers.split(",");
        String primary = origins.length > 0 ? normalize(origins[0]) : null;
        String current = normalize(saved);
        if (current != null) {
            if (migrate && primary != null)
                for (int i = 1; i < origins.length; i++)
                    if (current.equals(normalize(origins[i]))) return primary;
            return current;
        }
        if (primary != null) return primary;
        String supplied = normalize(setup);
        return supplied != null ? supplied : "http://arcadecompanion.local:8088";
    }

    static boolean panel(String origin, String target) {
        return contains(origin, target) && "/marquee/pi.html".equals(URI.create(target).getRawPath());
    }

    public static String normalize(String input) {
        try {
            URI value = new URI(input.trim());
            String scheme = value.getScheme();
            if (scheme == null || !(scheme.equalsIgnoreCase("http") || scheme.equalsIgnoreCase("https"))
                    || value.getHost() == null || value.getUserInfo() != null
                    || value.getQuery() != null || value.getFragment() != null
                    || !(value.getPath().isEmpty() || value.getPath().equals("/"))
                    || value.getPort() == 0 || value.getPort() > 65535) return null;
            return new URI(scheme.toLowerCase(Locale.ROOT), null,
                    value.getHost().toLowerCase(Locale.ROOT), value.getPort(), null, null, null).toString();
        } catch (Exception ignored) { return null; }
    }

    public static boolean contains(String origin, String target) {
        try {
            URI value = new URI(target);
            String candidate = new URI(value.getScheme(), null, value.getHost(), value.getPort(),
                    null, null, null).toString();
            return value.getUserInfo() == null && origin.equals(normalize(candidate));
        } catch (Exception ignored) { return false; }
    }
}
