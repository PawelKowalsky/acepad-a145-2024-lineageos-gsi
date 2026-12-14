#!/usr/bin/env python3
"""Parse the liblp metadata of a super partition head dump (first 4 MB).

Usage:  parse_super_meta.py <super_head.bin>

Prints geometry, metadata version and all logical partitions with their physical
extents and free space. Standard library only.
"""
import struct, sys

GEO = 4096          # geometry (and its copy 4096 bytes later)
SLOT0 = 12288       # first metadata slot = GEO + 2*4096


def parse_slot(buf, base):
    magic, maj, mi, hsize = struct.unpack_from("<IHHI", buf, base)
    if magic != 0x414C5030:
        return None
    tables_size = struct.unpack_from("<I", buf, base + 44)[0]
    p_off, p_num, p_es = struct.unpack_from("<III", buf, base + 80)
    e_off, e_num, e_es = struct.unpack_from("<III", buf, base + 92)
    g_off, g_num, g_es = struct.unpack_from("<III", buf, base + 104)
    b_off, b_num, b_es = struct.unpack_from("<III", buf, base + 116)
    flags = struct.unpack_from("<I", buf, base + 128)[0]
    tbase = base + hsize
    parts = []
    for i in range(p_num):
        o = tbase + p_off + i * p_es
        name, attr, fext, next_, grp = struct.unpack_from("<36sIIII", buf, o)
        secs = 0
        start = None
        for k in range(next_):
            eo = tbase + e_off + (fext + k) * e_es
            nsec, ttype, tdata, tsrc = struct.unpack_from("<QIQI", buf, eo)
            secs += nsec
            if start is None and ttype == 0:
                start = tdata * 512
        parts.append((name.split(b"\x00")[0].decode(errors="replace"), secs * 512, start, attr))
    bdevs = []
    for i in range(b_num):
        o = tbase + b_off + i * b_es
        fls, align, aoff, bsize, pname, bflags = struct.unpack_from("<QIIQ36sI", buf, o)
        bdevs.append((pname.split(b"\x00")[0].decode(errors="replace"), bsize))
    return dict(ver=(maj, mi), hsize=hsize, tables=tables_size, flags=flags,
                parts=parts, bdevs=bdevs)


def main():
    fn = sys.argv[1] if len(sys.argv) > 1 else "super_head.bin"
    buf = open(fn, "rb").read()
    magic, struct_size = struct.unpack_from("<II", buf, GEO)
    print("Geometry magic 0x%08x struct_size=%d" % (magic, struct_size))
    max_size, slot_count, lbs = struct.unpack_from("<III", buf, GEO + 40)
    print("metadata_max_size=%d slots=%d logical_block_size=%d" % (max_size, slot_count, lbs))
    slot = parse_slot(buf, SLOT0)
    if not slot:
        print("no valid metadata slot at %d" % SLOT0)
        return 1
    print("\nSlot 0: v%d.%d header_size=%d tables=%d flags=0x%x"
          % (slot["ver"][0], slot["ver"][1], slot["hsize"], slot["tables"], slot["flags"]))
    for nm, sz in slot["bdevs"]:
        print("  Blockdev %s: %.1f MB" % (nm, sz / 1048576))
    print("\n%-16s %12s %14s  %s" % ("Partition", "Size", "physical start", "attr"))
    used_end = 0
    for nm, size, start, attr in sorted(slot["parts"], key=lambda x: (x[2] or 0)):
        print("%-16s %9.1f MB %11.1f MB  0x%x"
              % (nm, size / 1048576, (start or 0) / 1048576, attr))
        if start is not None:
            used_end = max(used_end, start + size)
    total = slot["bdevs"][0][1] if slot["bdevs"] else 0
    if total:
        print("\nused up to %.2f MB of %.0f MB -> free %.1f MB from %.2f MB"
              % (used_end / 1048576, total / 1048576,
                 (total - used_end) / 1048576, used_end / 1048576))
    return 0


if __name__ == "__main__":
    sys.exit(main())
