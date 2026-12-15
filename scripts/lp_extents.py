#!/usr/bin/env python3
"""List or extend the liblp metadata of a super partition head (first 4 MB).

Usage:
  lp_extents.py HEAD                      show geometry, partitions, extents
  lp_extents.py HEAD --extend-to BYTES --out NEW_HEAD
                                          add a new extent to system_a so that it can
                                          hold an image of BYTES bytes, rebuild the
                                          slot (SHA-256 checksums) and write it into
                                          all metadata slots of NEW_HEAD

The head file is the first 4,194,304 bytes of the `super` partition (or a backup of
it). Layout (liblp 10.2): geometry at 4096, metadata slots at 12288 + i * 65536.
Standard library only.
"""
import argparse
import hashlib
import struct

GEO = 4096
SLOT0 = 12288


def parse_slot(buf, base):
    m, maj, mi, hsize = struct.unpack_from("<IHHI", buf, base)
    assert m == 0x414C5030, "no liblp header at %d" % base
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
        exts.append(list(struct.unpack_from("<QIQI", buf, tb + e[0] + i * e[2])))
    for i in range(g[1]):
        groups.append(bytes(buf[tb + g[0] + i * g[2]: tb + g[0] + (i + 1) * g[2]]))
    for i in range(b[1]):
        bdevs.append(bytes(buf[tb + b[0] + i * b[2]: tb + b[0] + (i + 1) * b[2]]))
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
    hdr[48:80] = hashlib.sha256(bytes(tables)).digest()   # tables checksum
    hdr[12:44] = b"\x00" * 32
    hdr[12:44] = hashlib.sha256(bytes(hdr)).digest()      # header checksum
    return bytes(hdr) + bytes(tables)


def dump(m):
    print("Slot v%d.%d hsize=%d tables=%d flags=0x%x parts=%d exts=%d"
          % (m["maj"], m["mi"], m["hsize"], m["tables_size"], m["flags"],
             len(m["parts"]), len(m["exts"])))
    for pt in m["parts"]:
        nm = pt["name"].split(b"\x00")[0].decode(errors="replace")
        ex = []
        for j in range(pt["next"]):
            nsec, ttype, tdata, tsrc = m["exts"][pt["fext"] + j]
            ex.append("[%d] @%d len=%d" % (ttype, tdata * 512, nsec * 512))
        print("  %-16s fext=%2d n=%d %s" % (nm, pt["fext"], pt["next"], " | ".join(ex)))


def slot_count(buf):
    return struct.unpack_from("<I", buf, GEO + 44)[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("head")
    ap.add_argument("--extend-to", type=int, metavar="BYTES",
                    help="add an extent to system_a so it can hold BYTES")
    ap.add_argument("--out", help="output head file (with --extend-to)")
    a = ap.parse_args()

    buf = bytearray(open(a.head, "rb").read())
    m = parse_slot(buf, SLOT0)
    dump(m)

    if not a.extend_to:
        return 0
    if not a.out:
        ap.error("--extend-to needs --out")

    orig = bytes(buf[SLOT0:SLOT0 + m["tables_size"] + m["hsize"]])
    assert build_slot(m) == orig, "serializer does not reproduce the slot"

    sc = slot_count(buf)
    maxsize = struct.unpack_from("<I", buf, GEO + 40)[0]
    slots = [SLOT0 + i * maxsize for i in range(sc)]
    print("slots:", slots, "metadata_max_size:", maxsize)

    used_end = max(tdata * 512 + nsec * 512 for nsec, ttype, tdata, tsrc in m["exts"])
    super_total = struct.unpack_from("<Q", m["bdevs"][0], 16)[0]
    sysp = [p for p in m["parts"]
            if p["name"].split(b"\x00")[0] == b"system_a"][0]
    cur = sum(m["exts"][sysp["fext"] + j][0] for j in range(sysp["next"])) * 512
    delta = a.extend_to - cur
    print("used_end=%d super_total=%d system_a=%d need=%d delta=%d"
          % (used_end, super_total, cur, a.extend_to, delta))
    if delta <= 0:
        print("system_a is already large enough")
        return 0
    start = ((used_end + 4095) // 4096) * 4096
    nsec = (delta + 4095) // 4096 * 8        # round up to a 4096-byte multiple
    assert start + nsec * 512 <= super_total, "does not fit into super"

    k = sysp["fext"] + sysp["next"]
    m["exts"].insert(k, [nsec, 0, start // 512, 0])
    for p in m["parts"]:
        if p is not sysp and p["fext"] >= k:
            p["fext"] += 1
    sysp["next"] += 1

    blob = build_slot(m)
    assert len(blob) <= maxsize
    pad = blob + b"\x00" * (maxsize - len(blob))
    out = bytearray(buf)
    for s in slots:
        out[s:s + maxsize] = pad
    open(a.out, "wb").write(out)
    print("wrote %s (%d bytes), slot md5 %s"
          % (a.out, len(out), hashlib.md5(pad).hexdigest()))
    dump(parse_slot(out, SLOT0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
