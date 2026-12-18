package com.usbfree.arcadecompanion;

import android.hardware.usb.UsbConstants;
import android.hardware.usb.UsbDevice;
import android.hardware.usb.UsbDeviceConnection;
import android.hardware.usb.UsbEndpoint;
import android.hardware.usb.UsbInterface;
import android.hardware.usb.UsbManager;
import java.io.IOException;

/** CDC ACM interface used by the arcade's USB PN532 in HSU mode. */
final class UsbSerial implements Pn532.Serial, AutoCloseable {
    private final UsbDeviceConnection port;
    private final UsbInterface control, data;
    private UsbEndpoint in, out;

    static boolean matches(UsbDevice device) {
        return device.getVendorId() == 0x1a86 && device.getProductId() == 0x55d3
                && device.getInterfaceCount() == 2
                && device.getInterface(0).getInterfaceClass() == UsbConstants.USB_CLASS_COMM
                && device.getInterface(0).getInterfaceSubclass() == 2
                && device.getInterface(1).getInterfaceClass() == UsbConstants.USB_CLASS_CDC_DATA;
    }

    UsbSerial(UsbManager manager, UsbDevice device) throws IOException {
        if (!matches(device)) throw new IOException("Unsupported USB interface");
        control = device.getInterface(0);
        data = device.getInterface(1);
        for (int i=0; i<data.getEndpointCount(); i++) {
            UsbEndpoint ep=data.getEndpoint(i);
            if (ep.getType() != UsbConstants.USB_ENDPOINT_XFER_BULK) continue;
            if (ep.getDirection() == UsbConstants.USB_DIR_IN) in=ep;
            else out=ep;
        }
        if (in == null || out == null) throw new IOException("No serial endpoints");
        port=manager.openDevice(device);
        if (port == null) throw new IOException("USB permission required");
        boolean ready=false;
        try {
            byte[] coding={0,(byte)0xc2,1,0,0,0,8}; // 115200 baud, 8N1
            ready = port.claimInterface(control,true) && port.claimInterface(data,true)
                    && port.controlTransfer(0x21,0x20,0,control.getId(),coding,coding.length,500)==coding.length
                    && port.controlTransfer(0x21,0x22,3,control.getId(),null,0,500)==0;
            if (!ready) throw new IOException("Serial configuration failed");
        } finally {
            if (!ready) port.close();
        }
    }

    @Override public int read(byte[] buffer) {
        return port.bulkTransfer(in,buffer,buffer.length,160);
    }
    @Override public void write(byte[] buffer) throws IOException {
        if (port.bulkTransfer(out,buffer,buffer.length,500) != buffer.length)
            throw new IOException("USB write failed");
    }
    @Override public void close() {
        try {
            port.releaseInterface(data);
            port.releaseInterface(control);
        } finally { port.close(); }
    }
}
