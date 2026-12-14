#!/usr/bin/env python3
"""Read the used area of `super` from the device in resumable 256 MB chunks.

Usage (run on the PC connected to the tablet):
  dump_super.py --spd /path/to/spd_dump --fdl1 fdl1-dl.bin --fdl2 fdl2-dl.bin \
                --out superdump [--end 3008364544] [--chunk 268435456]

Every time the BootROM appears (power off, hold Volume Down, plug USB) the script
reads the next chunk, then sends `reset`. State is kept in <out>/state.json so a
reboot or a failed transfer resumes where it stopped.

Notes:
* spd_dump writes files under their basename in its OWN working directory; we create a
  small work dir next to the output that holds custom_exec_no_verify_4ee8.bin.
* Requires the exploit shellcode file in that work dir (see docs/04).
"""
import argparse, glob, json, os, shutil, subprocess, time


def bcd():
    for d in glob.glob("/sys/bus/usb/devices/*/"):
        try:
            if open(d + "idVendor").read().strip() != "1782": continue
            if open(d + "idProduct").read().strip() != "4d00": continue
            return open(d + "bcdDevice").read().strip()
        except Exception:
            continue
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spd", required=True)
    ap.add_argument("--fdl1", required=True)
    ap.add_argument("--fdl2", required=True)
    ap.add_argument("--shellcode", default="custom_exec_no_verify_4ee8.bin")
    ap.add_argument("--out", default="superdump")
    ap.add_argument("--end", type=int, default=3008364544)
    ap.add_argument("--chunk", type=int, default=268435456)
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    work = os.path.abspath(a.spd + "_work")
    os.makedirs(work, exist_ok=True)
    if os.path.exists(a.shellcode):
        shutil.copy(a.shellcode, work)
    state_file = os.path.join(a.out, "state.json")
    st = json.load(open(state_file)) if os.path.exists(state_file) else {"off": 0}

    base_cmd = ["sudo", "-n", a.spd, "--wait", "300", "--verbose", "1",
                "exec_addr", "0x4ee8", "fdl", os.path.abspath(a.fdl1), "0x5000",
                "fdl", os.path.abspath(a.fdl2), "0x9efffe00", "exec", "blk_size", "65535"]

    print("resuming at %d MB of %d MB" % (st["off"] // 1048576, a.end // 1048576))
    armed = False
    while st["off"] < a.end:
        d = bcd()
        if d is None:
            armed = True; time.sleep(0.2); continue
        if d != "0202" or not armed:
            time.sleep(0.2); continue
        armed = False
        time.sleep(2)
        off = st["off"]
        size = min(a.chunk, a.end - off)
        fn = "chunk_%012d.bin" % off
        cmd = base_cmd + ["read_part", "super", str(off), str(size), os.path.join(a.out, fn), "reset"]
        pr = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=1500)
        p = os.path.join(a.out, fn)
        src = os.path.join(work, fn)
        if os.path.exists(src) and not os.path.exists(p):
            os.rename(src, p)
        got = os.path.getsize(p) if os.path.exists(p) else 0
        if got > 8 * 1024 * 1024:
            st["off"] = off + got
            json.dump(st, open(state_file, "w"))
            print("+%d MB -> %d of %d MB" % (got // 1048576, st["off"] // 1048576, a.end // 1048576))
        else:
            print("no progress for chunk at %d (got %d bytes)" % (off, got))
            if os.path.exists(p): os.remove(p)
    print("done")


if __name__ == "__main__":
    main()
