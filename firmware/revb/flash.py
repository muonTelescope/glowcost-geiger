#!/usr/bin/env python3
"""Load the firmware over USB through the CH32X035's built-in bootloader (USB 1a86:55e0). Needs only libusb (brew install libusb).
    python3 flash.py            identify the chip, change nothing
    python3 flash.py FILE.bin   erase, write, verify, restart
    python3 flash.py --decode RECORD   explain a record of the diagnostic build (make diag)
It waits for the board. A blank chip starts in the bootloader by itself for a few seconds after being plugged in; firmware 0x11 and later is asked
to restart into it over USB; if neither works, bridge the BOOT link while plugging in."""
import ctypes as C, ctypes.util, glob, os, struct, sys, time
WAIT = 3600     # seconds to wait for a board to be plugged in
P = C.c_void_p
def lib():
    for n in [ctypes.util.find_library("usb-1.0"), *glob.glob("/opt/homebrew/lib/libusb-1.0.dylib"), *glob.glob("/usr/local/lib/libusb-1.0.dylib"), "libusb-1.0.so.0"]:
        try:
            if n: return C.CDLL(n)
        except OSError: pass
    sys.exit("libusb not found")
def ask_reboot():    # a running board shows up as a serial port; its log line starts with s=
    for p in glob.glob("/dev/cu.usbmodem*") + glob.glob("/dev/ttyACM*"):
        try:
            f = os.open(p, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK); t, end = b"", time.time() + 2.5
            while time.time() < end and b"cpm=" not in t:
                try: t += os.read(f, 256)
                except BlockingIOError: pass
                time.sleep(.05)
            if b"count=" in t and b"cpm=" in t: os.write(f, b"boot\r"); print("asked the board on", p, "to restart into its bootloader", flush=True); time.sleep(1)
            os.close(f)
        except OSError: pass
class Isp:
    def __init__(s):
        s.u = u = lib(); u.libusb_open_device_with_vid_pid.restype = P; u.libusb_open_device_with_vid_pid.argtypes = [P, C.c_uint16, C.c_uint16]
        u.libusb_bulk_transfer.argtypes = [P, C.c_ubyte, P, C.c_int, P, C.c_uint]; u.libusb_claim_interface.argtypes = [P, C.c_int]; u.libusb_error_name.restype = C.c_char_p
        s.c = c = P(); assert u.libusb_init(C.byref(c)) == 0; u.libusb_close.argtypes = u.libusb_exit.argtypes = [P]
        end, told = time.time() + WAIT, False; find = lambda: u.libusb_open_device_with_vid_pid(c, 0x1A86, 0x55E0) or u.libusb_open_device_with_vid_pid(c, 0x4348, 0x55E0); s.h = find()
        if not s.h and len(sys.argv) > 1: ask_reboot()
        while not s.h and time.time() < end:
            if not told: print("waiting for the board: unplug it and plug it in again", flush=True); told = True
            time.sleep(.1); s.h = find()
        if not s.h: sys.exit("no chip in bootloader mode found")
        s.ok(u.libusb_claim_interface(s.h, 0), "claim")
    def close(s): s.u.libusb_close(s.h); s.u.libusb_exit(s.c)
    def ok(s, r, what):
        if r < 0: sys.exit(f"USB {what}: {s.u.libusb_error_name(r).decode()}")
    def cmd(s, op, data=b"", ms=1000):
        n = C.c_int(); p = struct.pack("<BH", op, len(data)) + data
        s.ok(s.u.libusb_bulk_transfer(s.h, 0x02, C.create_string_buffer(p, len(p)), len(p), C.byref(n), ms), "send")
        b = C.create_string_buffer(64); s.ok(s.u.libusb_bulk_transfer(s.h, 0x82, b, 64, C.byref(n), ms), "receive")
        r = b.raw[:n.value]
        if len(r) < 4 or r[0] != op: sys.exit(f"unexpected answer to {op:#x}: {r.hex()}")
        return r[4:4 + struct.unpack_from("<H", r, 2)[0]]
def talk(d):
    r = d.cmd(0xA1, b"\0\0MCU ISP & WCH.CN"); chip, kind = r[0], r[1]
    g = d.cmd(0xA7, b"\x1f\0"); cfg, ver, uid = g[2:14], g[14:18], g[18:26]
    print(f"chip id {chip:#04x}, family {kind:#04x}, bootloader {ver[1]}.{ver[2]}{ver[3]}, option bytes {cfg.hex(' ')}", flush=True)
    if kind != 0x23: sys.exit("this is not a CH32X035; nothing written")
    k = sum(uid) & 255; d.key = bytes([k] * 7 + [(k + chip) & 255]); unlock(d)
def unlock(d):
    if d.cmd(0xA3, bytes(30))[0] != sum(d.key) & 255: sys.exit("key mismatch; nothing written")
def put(d, op, a, b): return d.cmd(op, struct.pack("<IB", a, 0) + bytes(x ^ d.key[i % 8] for i, x in enumerate(b)))[0]
def load(d, path, sectors=8):
    fw = open(path, "rb").read(); fw += b"\xff" * (-len(fw) % 56)
    if not 1000 < len(fw) <= 0xF700: sys.exit("implausible firmware size")
    if d.cmd(0xA4, struct.pack("<I", max(sectors, (len(fw) + 1023) // 1024)), 5000)[0]: sys.exit("erase failed")
    for op, what in (0xA5, "write"), (0xA6, "verify"):
        for a in range(0, len(fw), 56):
            if put(d, op, a, fw[a:a + 56]): sys.exit(f"{what} failed at {a:#x}")
        if op == 0xA5: d.cmd(0xA5, struct.pack("<IB", len(fw), 0)); unlock(d)
    print(f"{path}: {len(fw)} bytes written and verified", flush=True); d.cmd(0xA2, b"\x01")
def explain(r):
    if r[:4] != b"GAID": sys.exit("no diagnostic record here")
    n = "magic boots cause epc ms pc usb_irq bus_reset suspend tok_out tok_sof tok_in tok_setup i2c_ev".split() + ["i2c_er", "pulses"]
    f = struct.unpack_from("<16I4H8B", r); print("  ".join(f"{k}={v:#x}" if k in ("magic", "cause", "epc", "pc") else f"{k}={v}" for k, v in zip(n, f)))
    print("  ".join(f"{k}={v:#x}" if k not in ("vdd", "dv", "at", "sets") else f"{k}={v}" for k, v in zip("vdd dv uctl i2c wdt udev mis last_fg at sets".split(), f[16:])))
    for i in range(f[24]): fg, st, ln, _, t, _ = struct.unpack_from("<4B2H", r, 80 + 8 * i); print(f"  event {i}: flags {fg:#04x} status {st:#04x} ({['OUT', 'SOF', 'IN', 'SETUP'][st >> 4 & 3]} ep{st & 15}{' tog' if st & 64 else ''}) len {ln} t {t}")
    for i in range(f[25]): print(f"  setup {i}: {r[400 + 8 * i:408 + 8 * i].hex(' ')}")
    print("  registers", *(f"{v:08x}" for v in struct.unpack_from("<24I", r, 464)))
def main():
    if sys.argv[1:2] == ["--decode"]: return explain(open(sys.argv[2], "rb").read())
    d = Isp(); talk(d)
    if len(sys.argv) > 1: load(d, sys.argv[1]); print("restarted")
main()
