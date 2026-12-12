# -*- coding: utf-8 -*-
"""解压 Windows(Compress-Archive/tar)打包的 zip：修正中文文件名(cp437->gbk)并还原修改时间。
用法: python3 unpack_pc_zip.py 材料验收资料.zip <目标目录>
(修改时间用于“同编号取最新”的模板选择，所以必须还原)"""
import sys, os, zipfile, time
zf, dest = sys.argv[1], sys.argv[2]
z = zipfile.ZipFile(zf)
for zi in z.infolist():
    name = zi.filename
    if not (zi.flag_bits & 0x800):
        try:
            name = name.encode('cp437').decode('gbk')
        except Exception:
            pass
    name = name.replace('\\', '/')
    path = os.path.join(dest, name)
    if name.endswith('/'):
        os.makedirs(path, exist_ok=True)
        continue
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(z.read(zi))
    ts = time.mktime(zi.date_time + (0, 0, -1))
    os.utime(path, (ts, ts))
print('ok', len(z.infolist()))
