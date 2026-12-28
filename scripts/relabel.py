"""relabel.py <library> <old> <new>: renames a symbol version a library asks for, in place.

Fedora's Qt marks its private functions Qt_6.11_PRIVATE_API and PyPI's marks the same ones
Qt_6_PRIVATE_API, so a KDE library built on one refuses to load into the other. Only right when both
are the same Qt minor version, which package.sh checks.
"""

import struct
import sys


def elf_hash(name):
    h = 0
    for c in name:
        h = (h << 4) + c
        g = h & 0xF0000000
        h = (h ^ (g >> 24)) & ~g & 0xFFFFFFFF
    return h


file, old, new = sys.argv[1], sys.argv[2].encode(), sys.argv[3].encode()
if len(new) > len(old):
    sys.exit("The new name must fit in the old one's place.")
data = bytearray(open(file, "rb").read())
table, = struct.unpack_from("<Q", data, 40)
size, count = struct.unpack_from("<HH", data, 58)
sections = [struct.unpack_from("<IIQQQQIIQQ", data, table + i * size) for i in range(count)]
need = next(s for s in sections if s[1] == 0x6FFFFFFE)  # .gnu.version_r
names = sections[need[6]][4]
found, entry = 0, need[4]
while True:
    _, versions, _, aux, following = struct.unpack_from("<HHIII", data, entry)
    at = entry + aux
    for _ in range(versions):
        _, flags, other, name, step = struct.unpack_from("<IHHII", data, at)
        start = names + name
        text = bytes(data[start : data.index(0, start)])
        if text in (old, new):  # libraries share the string, so it may be renamed already
            data[start : start + len(old)] = new.ljust(len(old), b"\0")
            struct.pack_into("<I", data, at, elf_hash(new))
            found += 1
        at += step
    if not following:
        break
    entry += following
if not found:
    sys.exit(f"{file} doesn't ask for {old.decode()}")
open(file, "wb").write(data)
