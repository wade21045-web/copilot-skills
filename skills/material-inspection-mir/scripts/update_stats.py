# -*- coding: utf-8 -*-
"""
更新《材料报验清单》统计表（永远另存为新版本，不覆盖旧文件）

新增（生成报验单后）:
  python3 update_stats.py add --stats <统计表或目录> --meta "<…>.meta.json" [--meta ...] \
        [--folder 材料报验单] [--out-dir <目录>] [--date YYYYMMDD]
  -> 新增一行：报验单状态=正在进行，状态格黄色填充，插在“以下支撑资料未找到对应报验单”分隔行之前

签字归档后:
  python3 update_stats.py approve --stats <统计表或目录> --mir CSCEC-MIR-MEP-PL-006 \
        --scan "<已签字扫描件文件>" [--scan-out-dir <目录>] [--folder 已签字扫描件]
  -> 状态=已批准，去掉黄色填充，文件位置追加签字扫描件路径，缺项里“监理签字扫描件”一条划掉；
     若给了 --scan-out-dir，会把扫描件按“CSCEC-UG-MIR-<专业>-NNN.<原扩展名>”改名复制过去。
"""
import argparse, copy, datetime, json, os, re, shutil, sys
from openpyxl import load_workbook
from openpyxl.styles import PatternFill
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mir_common import *

YELLOW = PatternFill(fill_type='solid', start_color='FFFFFF00', end_color='FFFFFF00')
NOFILL = PatternFill(fill_type=None)
COL = dict(no=1, mir=2, disc=3, name=4, brand=5, spec=6, date=7, status=8, support=9, missing=10, loc=11, note=12)
NOTE1 = ('1. 状态判定：报验单由承包商和监理双方签字的算“已批准”；已编制但没有签字件的算“正在进行”，并标黄。'
         '各报验单的状态以“报验单状态”列为准。')


def find_rows(ws):
    """返回 (MIR数据行列表, 分隔行号)"""
    mir_rows, sep = [], None
    for r in range(3, ws.max_row + 1):
        v = ws.cell(r, COL['mir']).value
        if parse_mir(str(v or '')):
            mir_rows.append(r)
        a = ws.cell(r, 1).value
        if sep is None and isinstance(a, str) and a.startswith('以下支撑资料未找到对应报验单'):
            sep = r
    return mir_rows, sep


def shift_merges(ws, from_row, n):
    ranges = [copy.copy(m) for m in ws.merged_cells.ranges]
    for m in ranges:
        ws.unmerge_cells(str(m))
    ws.insert_rows(from_row, n)
    for m in ranges:
        if m.min_row >= from_row:
            m.shift(row_shift=n)
        ws.merge_cells(str(m))


def save_new_version(wb, stats_path, out_dir, date8):
    """新文件名 材料报验清单_YYYYMMDD[_vN].xlsx：版本号一定大于来源文件，且不覆盖输出目录里已有文件"""
    out_dir = out_dir or os.path.dirname(os.path.abspath(stats_path))
    os.makedirs(out_dir, exist_ok=True)
    m = STATS_RE.search(os.path.basename(stats_path))
    ver = 1
    if m and m.group(1) == date8:
        ver = int(m.group(2) or 1) + 1
    while True:
        name = '材料报验清单_%s%s.xlsx' % (date8, '' if ver == 1 else '_v%d' % ver)
        if not os.path.exists(os.path.join(out_dir, name)):
            break
        ver += 1
    path = os.path.join(out_dir, name)
    wb.save(path)
    return path


def renumber(ws, mir_rows, sep):
    """MIR 行序号 1..n，分隔行之后的“未找到对应报验单”行接着编号"""
    n = 0
    for r in range(3, ws.max_row + 1):
        v = ws.cell(r, COL['mir']).value
        if parse_mir(str(v or '')) or (sep and r > sep and ws.cell(r, COL['mir']).value == '未找到对应报验单'):
            n += 1
            ws.cell(r, 1).value = str(n)


def fix_note(ws):
    for r in range(1, ws.max_row + 1):
        v = ws.cell(r, 1).value
        if isinstance(v, str) and v.startswith('1. 状态判定'):
            ws.cell(r, 1).value = NOTE1


def cmd_add(a):
    stats = latest_stats(a.stats)
    wb = load_workbook(stats)
    ws = wb[STATS_SHEET]
    mir_rows, sep = find_rows(ws)
    existing = {ws.cell(r, COL['mir']).value for r in mir_rows}
    metas = [json.load(open(m, encoding='utf-8')) for m in a.meta]
    metas = [m for m in metas if m['ref'] not in existing] if not a.allow_duplicate else metas
    if not metas:
        raise SystemExit('这些 MIR 编号已在统计表中，未做任何更改')
    if sep is None:
        raise SystemExit('未找到“以下支撑资料未找到对应报验单”分隔行，请检查统计表格式')
    n = len(metas)
    style_row = mir_rows[-1]
    shift_merges(ws, sep, n)
    for i, m in enumerate(metas):
        r = sep + i
        for c in range(1, 13):
            ws.cell(r, c)._style = copy.copy(ws.cell(style_row, c)._style)
        base = os.path.basename(m['docx'])
        loc = ['%s\\%s' % (a.folder, base)]
        if m.get('pdf'):
            loc.append('%s\\%s' % (a.folder, os.path.basename(m['pdf'])))
        vals = {
            'mir': m['ref'], 'disc': m['disc_cn'],
            'name': m['group_cn'] + ('\n' + m['group_en'] if m.get('group_en') else ''),
            'brand': m['brand'], 'spec': m['spec_summary'], 'date': m['date'],
            'status': '正在进行',
            'support': '待补充（测试报告/合格证/认证）',
            'missing': '1. 监理签字的报验单扫描件\n2. 支撑资料待补充',
            'loc': '\n'.join(loc),
            'note': '已按模板生成，待签字。' + ('合同编号：%s。' % m['contract_no'] if m.get('contract_no') else ''),
        }
        for k, v in vals.items():
            ws.cell(r, COL[k]).value = v
        ws.cell(r, COL['status']).fill = copy.copy(YELLOW)
    mir_rows, sep = find_rows(ws)
    renumber(ws, mir_rows, sep)
    fix_note(ws)
    date8 = a.date or datetime.date.today().strftime('%Y%m%d')
    out = save_new_version(wb, stats, a.out_dir, date8)
    print('旧版本:', stats)
    print('新版本:', out, '（新增 %d 行：%s）' % (n, '、'.join(m['ref'] for m in metas)))
    return out


def cmd_approve(a):
    stats = latest_stats(a.stats)
    wb = load_workbook(stats)
    ws = wb[STATS_SHEET]
    want = parse_mir(a.mir)
    if not want:
        raise SystemExit('无法识别 MIR 编号: ' + a.mir)
    mir_rows, sep = find_rows(ws)
    row = next((r for r in mir_rows if parse_mir(str(ws.cell(r, COL['mir']).value)) == want), None)
    if row is None:
        raise SystemExit('统计表中没有 %s-%03d' % want)
    disc, n = want
    ext = os.path.splitext(a.scan)[1] or '.pdf'
    scan_name = '%s%s' % (ref_file(disc, n), ext)
    if a.scan_out_dir:
        os.makedirs(a.scan_out_dir, exist_ok=True)
        shutil.copy2(a.scan, os.path.join(a.scan_out_dir, scan_name))
        print('扫描件已复制并按编号改名:', os.path.join(a.scan_out_dir, scan_name))
    rec = '%s\\%s' % (a.folder, scan_name)
    ws.cell(row, COL['status']).value = '已批准'
    ws.cell(row, COL['status']).fill = copy.copy(NOFILL)
    loc = ws.cell(row, COL['loc']).value or ''
    if rec not in loc:
        ws.cell(row, COL['loc']).value = (loc + '\n' if loc else '') + rec
    # 缺项：删掉“监理签字的报验单扫描件”，其余重新编号
    miss = [re.sub(r'^\s*\d+\.\s*', '', x) for x in str(ws.cell(row, COL['missing']).value or '').split('\n') if x.strip()]
    miss = [x for x in miss if '监理签字' not in x]
    ws.cell(row, COL['missing']).value = '\n'.join('%d. %s' % (i, x) for i, x in enumerate(miss, 1)) if miss else '无'
    today = datetime.date.today().strftime('%Y-%m-%d')
    note = str(ws.cell(row, COL['note']).value or '')
    note = note.replace('已按模板生成，待签字。', '')
    ws.cell(row, COL['note']).value = (note.strip() + '\n' if note.strip() else '') + '承包商、监理双方已签字，扫描件于%s归档。' % (a.signed_on or today)
    fix_note(ws)
    date8 = a.date or datetime.date.today().strftime('%Y%m%d')
    out = save_new_version(wb, stats, a.out_dir, date8)
    print('旧版本:', stats)
    print('新版本:', out, '（%s 已批准）' % ref_internal(disc, n))
    return out


def main():
    ap = argparse.ArgumentParser(description='更新材料报验清单统计表(另存新版本)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('add', 'approve'):
        s = sub.add_parser(name)
        s.add_argument('--stats', required=True, help='统计表 xlsx 或所在目录(取最新版本)')
        s.add_argument('--out-dir', help='新版本输出目录，默认与旧版本同目录')
        s.add_argument('--date', help='新版本文件名日期 YYYYMMDD，默认今天')
        if name == 'add':
            s.add_argument('--meta', action='append', required=True, help='gen_mir.py 输出的 .meta.json，可多次给')
            s.add_argument('--folder', default='材料报验单', help='“文件位置”里报验单所在文件夹名(相对 材料验收资料)')
            s.add_argument('--allow-duplicate', action='store_true')
        else:
            s.add_argument('--mir', required=True)
            s.add_argument('--scan', required=True, help='已签字扫描件(box上的路径)')
            s.add_argument('--scan-out-dir', help='把扫描件按编号改名复制到此目录(box上)')
            s.add_argument('--folder', default='已签字扫描件', help='“文件位置”里扫描件所在文件夹名')
            s.add_argument('--signed-on', help='签字/归档日期 YYYY-MM-DD，默认今天')
    a = ap.parse_args()
    {'add': cmd_add, 'approve': cmd_approve}[a.cmd](a)


if __name__ == '__main__':
    main()
