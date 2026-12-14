#!/usr/bin/env python3
"""Extend system_a in a super metadata slot so that a GSI fits.

Usage:  build_super_meta.py super_head.bin super_meta_new.bin [--gsi-size BYTES]

Reads the shipped metadata (slot 0 at offset 12288 of the 4 MB head dump), adds a
second physical extent for system_a in the free area of `super`, recomputes all
checksums and writes the 1128-byte metadata blob (header + tables).
Also rounds the needed size up to a 1 MB boundary and verifies the result with lpdump
if available.
"""
import struct, hashlib, sys, subprocess, shutil

SLOT0, MAXSZ = 12288, 65536
DEFAULT_GSI = 2548965376   # lineage-21.0-20261109-UNOFFICIAL-arm64_bvN.img


def parse_slot(buf, base):
    m, maj, mi, hsize = struct.unpack_from("<IHHI", buf, base)
    assert m == 0x414C5030
    tables_size = struct.unpack_from("<I", buf, base + 44)[0]
    p = struct.unpack_from("<III", buf, base + 80)
    e = struct.unpack_from("<III", buf, base + 92)
    g = struct.unpack_from("<III", buf, base + 104)
    b = struct.unpack_from("<III", buf, base + 116)
    flags = struct.unpack_from("<I", buf, base + 128)[0]
    tb = base + hsize
    parts, exts, groups, bdevs = [], [], [], []
    for i in range(p[1]):
        o = tb + p[0] + i * p[2]
        name, attr, fext, next_, grp = struct.unpack_from("<36sIIII", buf, o)
        parts.append(dict(name=name, attr=attr, fext=fext, next=next_, grp=grp))
    for i in range(e[1]):
        exts.append(struct.unpack_from("<QIQI", buf, tb + e[0] + i * e[2]))
    for i in range(g[1]):
        groups.append(buf[tb + g[0] + i * g[2]: tb + g[0] + (i + 1) * g[2]])
    for i in range(b[1]):
        bdevs.append(buf[tb + b[0] + i * b[2]: tb + b[0] + (i + 1) * b[2]])
    return dict(maj=maj, mi=mi, hsize=hsize, tables_size=tables_size, flags=flags,
                parts=parts, exts=exts, groups=groups, bdevs=bdevs,
                pdesc=p, edesc=e, gdesc=g, bdesc=b)


def build_slot(m):
    pe, ee, ge, be = m["pdesc"][2], m["edesc"][2], m["gdesc"][2], m["bdesc"][2]
    p_off = 0
    e_off = p_off + len(m["parts"]) * pe
    g_off = e_off + len(m["exts"]) * ee
    b_off = g_off + len(m["groups"]) * ge
    tables = bytearray(b_off + len(m["bdevs"]) * be)
    for i, pt in enumerate(m["parts"]):
        struct.pack_into("<36sIIII", tables, p_off + i * pe,
                         pt["name"], pt["attr"], pt["fext"], pt["next"], pt["grp"])
    for i, (a, b_, c, d) in enumerate(m["exts"]):
        struct.pack_into("<QIQI", tables, e_off + i * ee, a, b_, c, d)
    for i, gb in enumerate(m["groups"]):
        tables[g_off + i * ge: g_off + i * ge + len(gb)] = gb
    for i, bb in enumerate(m["bdevs"]):
        tables[b_off + i * be: b_off + i * be + len(bb)] = bb
    hsize = m["hsize"]
    hdr = bytearray(hsize)
    struct.pack_into("<IHHI", hdr, 0, 0x414C5030, m["maj"], m["mi"], hsize)
    struct.pack_into("<I", hdr, 44, len(tables))
    struct.pack_into("<III", hdr, 80, p_off, len(m["parts"]), pe)
    struct.pack_into("<III", hdr, 92, e_off, len(m["exts"]), ee)
    struct.pack_into("<III", hdr, 104, g_off, len(m["groups"]), ge)
    struct.pack_into("<III", hdr, 116, b_off, len(m["bdevs"]), be)
    struct.pack_into("<I", hdr, 128, m["flags"])
    hdr[48:80] = hashlib.sha256(bytes(tables)).digest()      # tables checksum
    hdr[12:44] = b"\x00" * 32
    hdr[12:44] = hashlib.sha256(bytes(hdr)).digest()          # header checksum
    return bytes(hdr) + bytes(tables)


def main():
    args = sys.argv[1:]
    gsi = DEFAULT_GSI
    if "--gsi-size" in args:
        i = args.index("--gsi-size"); gsi = int(args[i + 1]); del args[i:i + 2]
    if len(args) < 2:
        print(__doc__); return 2
    head, out = args[0], args[1]
    buf = open(head, "rb").read()
    m = parse_slot(buf, SLOT0)

    # self-check: serializer must reproduce the shipped slot byte-for-byte
    orig_slot = buf[SLOT0:SLOT0 + m["tables_size"] + m["hsize"]]
    if build_slot(m) != orig_slot:
        print("ERROR: serializer does not reproduce the original metadata"); return 1
    print("self-check: round trip byte-identical")

    used_end = 0
    for nsec, ttype, tdata, tsrc in m["exts"]:
        used_end = max(used_end, tdata * 512 + nsec * 512)
    MB = 1024 * 1024
    new_start = ((used_end + MB - 1) // MB) * MB
    sys_part = [p for p in m["parts"] if p["name"].split(b"\x00")[0] == b"system_a"][0]
    sys_bytes = sum(m["exts"][sys_part["fext"] + j][0] for j in range(sys_part["next"])) * 512
    need = gsi - sys_bytes
    new_bytes = ((need + MB - 1) // MB) * MB
    # block device entry: first_logical_sector u64, alignment u32, alignment_offset u32, size u64
    super_total = struct.unpack_from("<Q", m["bdevs"][0], 16)[0]
    if new_start + new_bytes > super_total:
        new_bytes = ((super_total - new_start) // MB) * MB
    print("system_a now %.1f MB, GSI %d bytes -> add %.0f MB at %.0f MB (free %.0f MB)"
          % (sys_bytes / MB, gsi, new_bytes / MB, new_start / MB,
             (super_total - used_end) / MB))
    if sys_bytes + new_bytes < gsi:
        print("ERROR: GSI does not fit into super"); return 1

    k = sys_part["fext"]
    assert sys_part["next"] == 1
    m["exts"].insert(k + 1, (new_bytes // 512, 0, new_start // 512, 0))
    for p in m["parts"]:
        if p["fext"] > k:
            p["fext"] += 1
    sys_part["next"] = 2
    blob = build_slot(m)
    open(out, "wb").write(blob)
    print("wrote %s (%d bytes)" % (out, len(blob)))

    if shutil.which("lpdump"):
        pad = blob + b"\x00" * (MAXSZ - len(blob))
        test = "/tmp/_lpdump_test.img"
        with open(test, "wb") as f:
            f.write(buf[:SLOT0])
            f.write(pad)
        r = subprocess.run(["lpdump", test], capture_output=True, text=True)
        print("lpdump:", "OK" if r.returncode == 0 else "FAILED")
        for line in r.stdout.splitlines()[:16]:
            print("   " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
