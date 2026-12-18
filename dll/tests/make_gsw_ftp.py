"""Makes a synthetic Mundart patch for the offline test: same target and range as the given patch, but its result
is the original bytes (one copy op), so the test can tell it from the default patch.
Usage: make_gsw_ftp.py <default .ftp> <out -gsw.ftp>"""
import struct
import sys

src = open(sys.argv[1], "rb").read()
off, length, crc_orig = struct.unpack_from("<QQI", src, 8)
name_len = struct.unpack_from("<H", src, 36)[0]
head = src[:8] + src[8:24] + struct.pack("<II", crc_orig, crc_orig) + struct.pack("<IH", 1, name_len) + src[38:38 + name_len]
open(sys.argv[2], "wb").write(head + struct.pack("<BII", 1, length, 0))
