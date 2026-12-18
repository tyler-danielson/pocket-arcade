package com.usbfree.arcadecompanion;

public final class EndpointCheck {
    public static void main(String[] args) {
        String origin = "http://arcadecompanion.local:8088";
        String old = "http://192.0.2.1:8088", next = "http://192.0.2.2:8088";
        String deployment = next + "," + old + "/,http://192.0.2.3:8088";
        if (!next.equals(Endpoint.initial(null, old, deployment, true))
                || !next.equals(Endpoint.initial(old, null, deployment, true))
                || !next.equals(Endpoint.initial("http://192.0.2.3:8088", null, deployment, true))
                || !old.equals(Endpoint.initial(old, null, deployment, false))
                || !origin.equals(Endpoint.initial(origin, old, deployment, true))
                || !old.equals(Endpoint.initial(null, old, null, true))
                || !origin.equals(Endpoint.initial(null, null, null, true)))
            throw new AssertionError("relay provisioning or migration");
        if (!Endpoint.panel(origin, origin+"/marquee/pi.html?view=art")
                || Endpoint.panel(origin, origin+"/admin?next=/marquee/pi.html")
                || Endpoint.panel(origin, next+"/marquee/pi.html")
                || Endpoint.panel(origin, null))
            throw new AssertionError("panel detection");
        if (!origin.equals(Endpoint.normalize(" HTTP://ArcadeCompanion.local:8088/ ")))
            throw new AssertionError("hostname normalization");
        for (String bad : new String[]{null,"file:///tmp/panel","javascript:alert(1)",
                "http://user:secret@arcade.local:8088", "http://arcade.local:0",
                "http://arcade.local:70000","http://arcade.local/admin",
                "http://arcade.local/?next=outside", "http://arcade.local/#fragment", "not a url"}) {
            if (Endpoint.normalize(bad) != null) throw new AssertionError("unsafe origin accepted");
        }
        for (String valid : new String[]{origin+"/admin",origin+"/panel",origin+"/marquee/pi.html?view=art"})
            if (!Endpoint.contains(origin,valid)) throw new AssertionError("same-origin navigation denied");
        for (String bad : new String[]{"https://arcadecompanion.local:8088/panel",
                "http://arcadecompanion.local/panel","http://arcadecompanion.local.evil.test:8088/panel",
                "http://user@arcadecompanion.local:8088/panel","javascript:alert(1)","file:///tmp/panel"})
            if (Endpoint.contains(origin,bad)) throw new AssertionError("foreign navigation accepted");
        System.out.println("Endpoint validation passed");
    }
}
