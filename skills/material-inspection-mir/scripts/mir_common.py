# -*- coding: utf-8 -*-
"""材料报验单(MIR) 工具共用函数"""
import re, glob, os
DISC_CN = {'EL': '电气', 'PL': '给排水', 'HVAC': '暖通', 'FF': '消防', 'ICT': '综合布线'}
DISC_RE = '|'.join(DISC_CN)
STATS_RE = re.compile(r'材料报验清单_(\d{8})(?:_v(\d+))?\.xlsx$')
MIR_RE = re.compile(r'(?:CSCEC-)?(?:UG-)?MIR-(?:MEP-)?(' + DISC_RE + r')-(\d{3})')
STATS_SHEET = '材料报验清单'


def ref_internal(disc, n):
    """报验单内部/清单使用的编号，沿用现有报验单写法"""
    return 'CSCEC-MIR-MEP-%s-%03d' % (disc, n)


def ref_file(disc, n):
    """文件名使用的编号，沿用现有文件名写法"""
    return 'CSCEC-UG-MIR-%s-%03d' % (disc, n)


def parse_mir(s):
    """从任意写法 (CSCEC-MIR-MEP-PL-006 / CSCEC-UG-MIR-PL-006 / PL-006) 解析 (disc, n)"""
    m = MIR_RE.search(s or '')
    if m:
        return m.group(1), int(m.group(2))
    m = re.fullmatch(r'\s*(' + DISC_RE + r')-(\d{1,3})\s*', s or '')
    if m:
        return m.group(1), int(m.group(2))
    return None


def latest_stats(path):
    """path 可以是 xlsx 文件，也可以是目录(取最新版本 材料报验清单_YYYYMMDD[_vN].xlsx)"""
    if os.path.isfile(path):
        return path
    best = None
    for f in glob.glob(os.path.join(path, '材料报验清单_*.xlsx')):
        m = STATS_RE.search(os.path.basename(f))
        if not m:
            continue
        key = (m.group(1), int(m.group(2) or 1))
        if best is None or key > best[0]:
            best = (key, f)
    if not best:
        raise SystemExit('在 %s 未找到 材料报验清单_YYYYMMDD.xlsx' % path)
    return best[1]


def next_stats_name(path_dir, date8):
    """新版本文件名：材料报验清单_YYYYMMDD.xlsx，已存在则 _v2、_v3..."""
    n = 1
    while True:
        name = '材料报验清单_%s%s.xlsx' % (date8, '' if n == 1 else '_v%d' % n)
        if not os.path.exists(os.path.join(path_dir, name)):
            return name
        n += 1
