package com.usbfree.arcadecompanion;

import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.Arrays;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ReaderCheck {
    static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static final class Fixture implements Pn532.Serial {
        byte[] response;
        int pos, chunk, cardSize=4;
        boolean corrupt, wrongDevice;
        Fixture(int chunk) { this.chunk=chunk; }
        public void write(byte[] frame) {
            if (frame[0]==0x55) return;
            int sum=0;
            for (int i=3; i<frame.length; i++) sum+=frame[i];
            require((sum&255)==0 && frame[5]==(byte)0xd4 && frame[3]==frame.length-7,"command checksum");
            int cmd=frame[6]&255;
            byte[] payload;
            if (cmd==0x14 || cmd==0x32) payload=new byte[0];
            else if (cmd==0x02) payload=new byte[]{(byte)(wrongDevice?0x11:0x32),1,6,7};
            else if (cmd==0x4a && cardSize==0) payload=new byte[]{0};
            else if (cmd==0x4a) {
                payload=new byte[6+cardSize];
                payload[0]=payload[1]=1; payload[5]=(byte)cardSize;
                for (int i=0;i<cardSize;i++) payload[6+i]=(byte)(i+1);
            } else throw new AssertionError("unexpected command");
            int n=payload.length+2;
            response=new byte[13+n];
            byte[] header={0,0,-1,0,-1,0,0,0,-1,(byte)n,(byte)-n,(byte)0xd5,(byte)(cmd+1)};
            System.arraycopy(header,0,response,0,header.length);
            System.arraycopy(payload,0,response,13,payload.length);
            int total=0xd5+cmd+1;
            for (byte value:payload) total+=value;
            response[11+n]=(byte)(-total+(corrupt?1:0));
            pos=0;
        }
        public int read(byte[] data) throws IOException {
            if (pos==response.length) throw new IOException("overread");
            int n=Math.min(chunk,response.length-pos);
            System.arraycopy(response,pos,data,0,n);
            pos+=n;
            return n;
        }
    }

    public static void main(String[] args) throws Exception {
        for (int size:new int[]{1,5,6,7,64}) {
            Fixture port=new Fixture(size);
            Pn532 reader=new Pn532(port);
            reader.start();
            for (int n:new int[]{0,4,7,10}) {
                port.cardSize=n;
                byte[] uid=reader.poll();
                require(n==0 ? uid==null : uid.length==n && uid[0]==1 && uid[n-1]==n,"UID byte order");
            }
            port.cardSize=5;
            try {reader.poll();throw new AssertionError("length accepted");} catch(IOException ok){}
            port.cardSize=4; port.corrupt=true;
            try {reader.poll();throw new AssertionError("checksum accepted");} catch(IOException ok){}
            port.corrupt=false; port.wrongDevice=true;
            try {reader.start();throw new AssertionError("other firmware accepted");} catch(IOException ok){}
        }
        Pn532.Presence held=new Pn532.Presence();
        byte[] uid={1,2,3,4};
        require(held.update(uid,0) && !held.update(uid,5000),"held card");
        held.update(null,5599);
        require(!held.update(uid.clone(),5700),"brief absence");
        held.update(null,6400);
        require(held.update(uid,6500) && held.update(new byte[]{7,8,9,0},6600),"new tap");
        byte[] bytes=new byte[16];
        for (int i=0;i<16;i++) bytes[i]=(byte)i;
        SecretKeySpec key=new SecretKeySpec(bytes,"HmacSHA256");
        String nonce="010101010101010101010101010101010101010101010101";
        Mac mac=Mac.getInstance("HmacSHA256"); mac.init(key);
        String server=CardProof.hex(mac.doFinal(("server/"+nonce).getBytes("US-ASCII")));
        require(CardProof.respond(key,nonce,server,uid).equals(
                "18878993f61dd0d02bcac0d8a39ad79f85867903f0d7fb36887cd3cf64e68fc3"),"Pi proof mismatch");
        try {CardProof.respond(key,nonce,server,new byte[2]);throw new AssertionError("invalid card");}
        catch (GeneralSecurityException ok) {}
        try {CardProof.respond(key,nonce,server.substring(1),uid);throw new AssertionError("server verification");}
        catch (GeneralSecurityException ok) {}
        System.out.println("PN532 frames, presence and paired card proofs passed");
    }
}
