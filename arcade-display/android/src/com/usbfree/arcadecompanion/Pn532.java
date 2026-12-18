package com.usbfree.arcadecompanion;

import java.io.IOException;
import java.util.Arrays;

/** PN532 HSU normal frames. Only initialization and passive Type A inventory. */
final class Pn532 {
    interface Serial {
        void write(byte[] data) throws IOException;
        int read(byte[] data) throws IOException;
    }
    private final Serial port;
    private final byte[] input = new byte[128];
    private int offset, count;
    private long deadline;

    Pn532(Serial port) { this.port = port; }

    void start() throws IOException, InterruptedException {
        port.write(new byte[]{0x55,0x55,0,0,0,0,0,0,0,0,0,0,0,0,0,0});
        Thread.sleep(20);
        command(0x14,1,0x14,1); // SAM normal mode
        byte[] firmware = command(0x02);
        if (firmware.length != 4 || firmware[0] != 0x32) throw new IOException("Not a PN532");
        command(0x32,5,0xff,1,1); // Finite activation retries give an explicit no-card result.
    }

    byte[] poll() throws IOException {
        byte[] target = command(0x4a,1,0);
        if (target.length == 1 && target[0] == 0) return null;
        if (target.length < 6 || target[0] != 1 || target[1] != 1) throw new IOException("Invalid target");
        int n = target[5] & 255;
        if ((n != 4 && n != 7 && n != 10) || target.length < 6+n) throw new IOException("Invalid UID length");
        return Arrays.copyOfRange(target,6,6+n);
    }

    private int next() throws IOException {
        while (offset >= count) {
            if (Thread.currentThread().isInterrupted() || System.nanoTime() >= deadline)
                throw new IOException("Reader timeout");
            offset = 0;
            count = port.read(input);
        }
        return input[offset++] & 255;
    }

    private byte[] frame() throws IOException {
        int zeros = 0;
        while (true) {
            int b = next();
            if (zeros >= 2 && b == 255) break;
            zeros = b == 0 ? zeros+1 : 0;
        }
        int length = next(), check = next();
        if (length == 0 && check == 255 && next() == 0) return new byte[0];
        if (length < 2 || length == 255 || ((length + check) & 255) != 0)
            throw new IOException("Invalid frame length");
        byte[] data = new byte[length];
        int sum = 0;
        for (int i=0; i<length; i++) {
            data[i]=(byte)next();
            sum+=data[i];
        }
        if (((sum + next()) & 255) != 0 || next() != 0) throw new IOException("Damaged frame");
        return data;
    }

    private byte[] command(int code, int... args) throws IOException {
        int n = 2 + args.length;
        byte[] data = new byte[n+7];
        data[2]=(byte)255; data[3]=(byte)n; data[4]=(byte)-n;
        data[5]=(byte)0xd4; data[6]=(byte)code;
        int sum=0xd4+code;
        for (int i=0; i<args.length; i++) { data[7+i]=(byte)args[i]; sum+=args[i]; }
        data[5+n]=(byte)-sum;
        port.write(data);
        deadline = System.nanoTime() + 1200000000L;
        if (frame().length != 0) throw new IOException("Missing ACK");
        byte[] response = frame();
        if (response.length<2 || (response[0]&255)!=0xd5 || (response[1]&255)!=code+1)
            throw new IOException("Unexpected response");
        return Arrays.copyOfRange(response,2,response.length);
    }

    /** Do not retrigger a held card on a cable replug or a short loss of contact. */
    static final class Presence {
        private byte[] held;
        private long last;
        boolean update(byte[] id, long now) {
            if (id == null) {
                if (now-last >= 700) held=null;
                return false;
            }
            last=now;
            if (Arrays.equals(id,held)) return false;
            held=id.clone();
            return true;
        }
    }
}
