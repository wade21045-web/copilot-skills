# -*- coding: utf-8 -*-
"""
材料报验单(MIR)自动生成
  python3 gen_mir.py --root <材料验收资料镜像目录> --stats <统计表或其所在目录> --disc PL \
      --date 2026-12-11 --list 清单.csv --out <输出目录> [--group-name 水泵材料 --group-name-en "pump MATERIALS"] \
      [--contract-no CSCEC-KAATC-MEP-PUR-2026-0xx] [--percent 100%]

做的事：
 1. 从统计表(最新版)读取该专业最大编号 +1 （并与文件夹内已有文件名交叉检查，取较大者）
 2. 在 root 下找该专业“编号最大(同号取修改时间最新)”的 CSCEC-UG-MIR-<专业>-NNN*.docx 作为模板，
    找不到则用 CSCEC-UG-MIR-模板-材料报验单.docx
 3. 只改：编号(所有出现处)、日期、(合同编号)、材料行；其余格式、签字栏原样保留
 4. 输出 docx + (LibreOffice) pdf + meta.json(供 update_stats.py add 使用)
"""
import argparse, copy, csv, json, os, re, shutil, subprocess, sys, zipfile
from lxml import etree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mir_common import *

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
W14 = 'http://schemas.microsoft.com/office/word/2010/wordml'
XML = 'http://www.w3.org/XML/1998/namespace'
def q(t): return '{%s}%s' % (W, t)
NS = {'w': W}

GENERIC_TPL = 'CSCEC-UG-MIR-模板-材料报验单.docx'
REF_RE = re.compile(r'CSCEC-(?:UG-)?MIR-(?:MEP-)?(?:%s)-\d{3}' % DISC_RE)
FILE_RE = re.compile(r'^CSCEC-UG-MIR-(%s)-(\d{3})' % DISC_RE)


# ---------------------------------------------------------------- 输入清单
HEAD_ALIASES = {
    'name': ['材料名称', '名称', '物资名称', 'name', 'material', 'material name'],
    'brand': ['品牌', '品牌/厂家', '制造商', '厂家', '制造商/品牌', 'brand', 'manufacturer'],
    'spec': ['规格型号', '规格', '型号', 'spec', 'specification', 'model'],
    'qty': ['数量', '报验数量', 'qty', 'quantity'],
    'unit': ['单位', 'unit'],
}


def read_list(path):
    if path.lower().endswith('.json'):
        rows = json.load(open(path, encoding='utf-8'))
    else:
        with open(path, encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        low = {str(k).strip().lower(): ('' if v is None else str(v).strip()) for k, v in r.items() if k}
        item = {}
        for key, names in HEAD_ALIASES.items():
            item[key] = next((low[n.lower()] for n in names if n.lower() in low), '')
        if not item['name']:
            continue
        out.append(item)
    if not out:
        raise SystemExit('材料清单为空或缺少“材料名称”列')
    return out


# ---------------------------------------------------------------- 编号 / 模板
def stats_max(stats_xlsx, disc):
    from openpyxl import load_workbook
    ws = load_workbook(stats_xlsx, read_only=True)[STATS_SHEET]
    mx = 0
    for row in ws.iter_rows(min_row=3, max_col=2, values_only=True):
        p = parse_mir(str(row[1] or ''))
        if p and p[0] == disc:
            mx = max(mx, p[1])
    return mx


def scan_templates(root, disc):
    """返回 [(number, mtime, path)]，只取文件名以 CSCEC-UG-MIR-<disc>-NNN 开头的 docx，排除 副本/模板/bak/临时文件"""
    res = []
    for dp, dn, fn in os.walk(root):
        for f in fn:
            if not f.lower().endswith('.docx') or f.startswith('~$'):
                continue
            if any(k in f for k in ('副本', '模板', '.bak', '格式调整')):
                continue
            m = FILE_RE.match(f)
            if m and m.group(1) == disc:
                p = os.path.join(dp, f)
                res.append((int(m.group(2)), os.path.getmtime(p), p))
    return sorted(res, reverse=True)


def pick_template(root, disc, forced=None):
    if forced:
        return forced, 'forced'
    c = scan_templates(root, disc)
    if c:
        return c[0][2], 'latest-of-discipline (%s-%03d)' % (disc, c[0][0])
    for dp, dn, fn in os.walk(root):
        if GENERIC_TPL in fn:
            return os.path.join(dp, GENERIC_TPL), 'generic-template-fallback'
    raise SystemExit('找不到 %s 专业的模板，也找不到通用模板 %s' % (disc, GENERIC_TPL))


# ---------------------------------------------------------------- docx 工具
def ptext(p): return ''.join(t.text or '' for t in p.iter(q('t')))
def ctext(tc): return ''.join(t.text or '' for t in tc.iter(q('t')))


def strip_ids(el):
    for e in el.iter():
        for a in list(e.attrib):
            if a.startswith('{%s}' % W14) and a.endswith(('paraId', 'textId')):
                del e.attrib[a]


def _mkrun(p, rpr, text):
    r = etree.SubElement(p, q('r'))
    if rpr is not None:
        r.append(copy.deepcopy(rpr))
    t = etree.SubElement(r, q('t'))
    t.text = text
    t.set('{%s}space' % XML, 'preserve')
    return r


def set_par(p, text, donor_rpr=None):
    """整段文字替换：保留第一个 run 的字体格式"""
    runs = [r for r in p.iter(q('r'))]
    if not text:
        for r in runs:
            r.getparent().remove(r)
        return
    if runs:
        first = runs[0]
        for r in runs[1:]:
            r.getparent().remove(r)
        for ch in list(first):
            if ch.tag != q('rPr'):
                first.remove(ch)
        t = etree.SubElement(first, q('t'))
        t.text = text
        t.set('{%s}space' % XML, 'preserve')
    else:
        _mkrun(p, donor_rpr, text)


def set_cell(tc, text, donor_rpr=None):
    ps = tc.findall(q('p'))
    for extra in ps[1:]:
        tc.remove(extra)
    set_par(ps[0], text, donor_rpr)


def replace_in_par(p, regex, repl):
    """跨 run 的正则替换（保留匹配起点所在 run 的格式）。返回替换次数"""
    n = 0
    while True:
        ts = list(p.iter(q('t')))
        full = ''.join(t.text or '' for t in ts)
        m = regex.search(full)
        if not m or m.group(0) == repl and n:   # 防止死循环
            return n
        if m.group(0) == repl:
            return n
        s, e = m.span()
        pos = 0
        first = True
        for t in ts:
            txt = t.text or ''
            a, b = pos, pos + len(txt)
            pos = b
            if b <= s or a >= e:
                continue
            ls, le = max(s, a) - a, min(e, b) - a
            if first:
                t.text = txt[:ls] + repl + txt[le:]
                first = False
            else:
                t.text = txt[:ls] + txt[le:]
            t.set('{%s}space' % XML, 'preserve')
        n += 1


def first_rpr(el):
    r = next(el.iter(q('r')), None)
    return None if r is None else r.find(q('rPr'))


def grid_cols(tr):
    """[(grid起点, 跨列数, tc)]"""
    out, c = [], 0
    for tc in tr.findall(q('tc')):
        gs = tc.find('w:tcPr/w:gridSpan', NS)
        span = int(gs.get(q('val'))) if gs is not None else 1
        out.append((c, span, tc))
        c += span
    return out


def tc_at(tr, col):
    for c, span, tc in grid_cols(tr):
        if c == col:
            return tc
    return None


def header_cols(tr):
    """表头行 -> {关键字: (grid起点, 跨列数)}"""
    return {ctext(tc).strip(): (c, s) for c, s, tc in grid_cols(tr)}


def find_col(hdr, *keys):
    for k, v in hdr.items():
        if any(x in k for x in keys):
            return v
    return None


def pick_model_row(rows):
    """选一行作克隆模板：不含嵌套表(Excel粘贴残留)，且有内容的单元格最多"""
    best, bs = None, -1
    for i, tr in enumerate(rows):
        if tr.find('.//' + q('tbl')) is not None:
            continue
        if any(tc.find('w:tcPr/w:vMerge', NS) is not None for tc in tr.findall(q('tc'))):
            continue
        sc = sum(1 for tc in tr.findall(q('tc')) if first_rpr(tc) is not None)
        if sc > bs:
            best, bs = i, sc
    return best if best is not None else 0


def build_rows(tbl, first_data_idx, fill_fn, items):
    """用一个“干净的”数据行(副本)按 items 重新生成所有数据行；表头及之前的行不动"""
    rows = tbl.findall(q('tr'))
    data = rows[first_data_idx:]
    mi = pick_model_row(data)
    model = copy.deepcopy(data[mi])
    strip_ids(model)
    for tr in data:
        tbl.remove(tr)
    # 字体：模板行里有 run 的单元格用自身字体；空单元格借用同行“材料名称”(第2个有字的)单元格的字体
    row_donor = None
    for c, s_, tc in grid_cols(model):
        rp = first_rpr(tc)
        if rp is not None:
            row_donor = rp
            break
    donors = {}
    for c, s_, tc in grid_cols(model):
        rp = first_rpr(tc)
        donors[c] = rp if rp is not None else row_donor
    for i, it in enumerate(items, 1):
        tr = copy.deepcopy(model)
        for c, s_, tc in grid_cols(tr):
            set_cell(tc, '', None)

        def put(col, text, tr=tr):
            tc = tc_at(tr, col)
            if tc is None or text is None:
                return
            p = tc.find(q('p'))
            if p is not None and p.find('w:pPr/w:numPr', NS) is not None:
                return      # 自动编号单元格，不写文字
            set_cell(tc, text, donors.get(col, row_donor))
        fill_fn(tr, i, it, put)
        tbl.append(tr)


# ---------------------------------------------------------------- 主生成
def generate(args):
    disc = args.disc.upper()
    items = read_list(args.list)
    stats = latest_stats(args.stats)
    n_stats = stats_max(stats, disc)
    n_folder = max([x[0] for x in scan_templates(args.root, disc)] or [0])
    if n_folder > n_stats:
        print('警告：文件夹内 %s 最大编号 %03d 大于统计表 %03d，按较大者顺延' % (disc, n_folder, n_stats), file=sys.stderr)
    number = args.number or (max(n_stats, n_folder) + 1)
    ref = ref_internal(disc, number)
    fref = ref_file(disc, number)
    tpl, how = pick_template(args.root, disc, args.template)

    # ---- 汇总信息
    brands = []
    for it in items:
        b = it['brand'].strip()
        if b and b not in brands:
            brands.append(b)
    if len(brands) == 1:
        brand_sum = brands[0]
    elif brands:
        brand_sum = '多品牌（详见清单）/ MULTIPLE BRANDS'
    else:
        brand_sum = ''
    default_cn = items[0]['name'] if len(items) == 1 else DISC_CN[disc] + '材料'
    group_cn = args.group_name or default_cn
    group_en = args.group_name_en or ''
    group_txt = group_cn + (' / ' + group_en if group_en else '')
    multi_brand = len(brands) > 1

    z = zipfile.ZipFile(tpl)
    root = etree.fromstring(z.read('word/document.xml'))
    body = root.find(q('body'))

    # ---- 1) 全文编号替换（含拆分 run、表头 Ref、各行报审编号，同时修正原模板里写错的编号）
    cnt = 0
    for p in body.iter(q('p')):
        if REF_RE.search(ptext(p)):
            cnt += replace_in_par(p, REF_RE, ref)

    tables = body.findall(q('tbl'))
    # ---- 2) 表头表：合同编号、日期
    htbl = next(t for t in tables if '项目名称' in ctext(t))
    htr = htbl.find(q('tr'))
    cells = htr.findall(q('tc'))
    for i, tc in enumerate(cells):
        lab = ctext(tc)
        if '合同编号' in lab and i + 1 < len(cells):
            if args.keep_contract:
                pass
            else:
                set_cell(cells[i + 1], args.contract_no or '', first_rpr(tc))
        if '报验日期' in lab and i + 1 < len(cells):
            set_cell(cells[i + 1], args.date, first_rpr(tc))

    # ---- 3) 判断版式
    attach = [t for t in tables if ctext(t.find(q('tr'))).strip().startswith('序号/No')]
    layout = None
    if attach:
        layout = 'summary+attachment'
        summ = next(t for t in tables if '材料进场验收清单' in ctext(t.find(q('tr'))))
        srows = summ.findall(q('tr'))
        hdr_idx = next(i for i, r in enumerate(srows) if '报审编号' in ctext(r))
        hdr = header_cols(srows[hdr_idx])
        srow = srows[hdr_idx + 2]            # 汇总数据行（跳过英文副表头）
        # 汇总行
        def put(key_list, text):
            col = find_col(hdr, *key_list)
            if col is None:
                return
            tc = tc_at(srow, col[0])
            if tc is not None:
                donor = first_rpr(tc)
                if donor is None:
                    donor = first_rpr(srow)
                set_cell(tc, text, donor)
        put(['材料名称'], group_txt)
        put(['报审编号'], ref)
        put(['报审日期'], args.date)
        put(['报验数量'], str(len(items)))
        put(['单位'], '项')
        put(['制造商', '品牌'], brand_sum)
        put(['到场百分比'], args.percent)
        put(['序号'], '1')
        # 附件标题
        ps = list(body.findall(q('p')))
        for p in ps:
            t = ptext(p)
            if t.startswith('附件：材料清单'):
                set_par(p, '附件：材料清单（%s）' % group_cn)
            elif t.strip().startswith('ATTACHMENT: MATERIAL LIST'):
                set_par(p, 'ATTACHMENT: MATERIAL LIST (%s)' % (group_en or group_cn))
        # 附件表：保留第一张，删除后续表(及其间的空行)
        first = attach[0]
        if len(attach) > 1:
            kids = list(body)
            a, b = kids.index(first), kids.index(attach[-1])
            for k in kids[a + 1:b + 1]:
                body.remove(k)
        def fill(tr, i, it, setc):
            spec = it['spec']
            if multi_brand and it['brand']:
                spec = (spec + ' ' if spec else '') + '（品牌：%s）' % it['brand']
            setc(0, str(i)); setc(1, it['name']); setc(2, spec)
            setc(3, it['unit'] or args.default_unit); setc(4, it['qty'])
        build_rows(first, 1, fill, items)
    else:
        lt = next(t for t in tables if '报审编号' in ctext(t) and '序号' in ctext(t))
        rows = lt.findall(q('tr'))
        hidx = next(i for i, r in enumerate(rows) if '报审编号' in ctext(r))
        hdr = header_cols(rows[hidx])
        c_no = find_col(hdr, '序号'); c_name = find_col(hdr, '材料名称')
        c_ref = find_col(hdr, '报审编号'); c_dt = find_col(hdr, '报审日期')
        c_q = find_col(hdr, '报验数量'); c_u = find_col(hdr, '单位'); c_b = find_col(hdr, '制造商', '品牌')
        layout = 'combined-table' if c_name[1] >= 2 else 'generic-table'
        def fill(tr, i, it, setc):
            setc(c_no[0], str(i))
            if c_name[1] >= 2:
                setc(c_name[0], it['name']); setc(c_name[0] + 1, it['spec'])
            else:
                setc(c_name[0], (it['name'] + ' ' + it['spec']).strip())
            setc(c_ref[0], ref); setc(c_dt[0], args.date); setc(c_q[0], it['qty'])
            setc(c_u[0], it['unit'] or args.default_unit); setc(c_b[0], it['brand'])
        build_rows(lt, hidx + 2, fill, items)

    # ---- 4) 复核：不应再出现其他编号
    alltxt = '\n'.join(ptext(p) for p in body.iter(q('p')))
    others = sorted(set(REF_RE.findall(alltxt)) - {ref})
    n_ref = alltxt.count(ref)

    # ---- 5) 写出
    os.makedirs(args.out, exist_ok=True)
    safe = re.sub(r'[\\/:*?"<>|\r\n]+', '', group_cn).strip()
    base = '%s %s' % (fref, safe)
    out_docx = os.path.join(args.out, base + '.docx')
    data = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
    with zipfile.ZipFile(out_docx, 'w', zipfile.ZIP_DEFLATED) as zo:
        for zi in z.infolist():
            zo.writestr(zi, data if zi.filename == 'word/document.xml' else z.read(zi.filename))
    out_pdf = None
    if not args.no_pdf:
        subprocess.run(['soffice', '--headless', '--convert-to', 'pdf', '--outdir', args.out, out_docx],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        out_pdf = os.path.join(args.out, base + '.pdf')

    spec_parts = ['%s%s' % (it['name'], (' ' + it['spec']) if it['spec'] else '') for it in items[:3]]
    meta = dict(ref=ref, ref_file=fref, disc=disc, disc_cn=DISC_CN[disc], date=args.date,
                group_cn=group_cn, group_en=group_en, brand=('、'.join(brands) if brands else '未注明'),
                n_items=len(items),
                spec_summary='共%d项：%s%s' % (len(items), '；'.join(spec_parts), ' 等' if len(items) > 3 else ''),
                items=items, docx=out_docx, pdf=out_pdf, template=tpl, template_rule=how, layout=layout,
                contract_no=args.contract_no or '', stats_used=stats)
    mp = os.path.join(args.out, base + '.meta.json')
    json.dump(meta, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('编号        :', ref, '（文件名编号 %s）' % fref)
    print('编号来源    : 统计表 %s 最大 %03d；文件夹最大 %03d' % (os.path.basename(stats), n_stats, n_folder))
    print('模板        :', tpl, '[%s]' % how)
    print('版式        :', layout)
    print('编号出现次数: %d（已替换含拆分run的出现处 %d 处）' % (n_ref, cnt))
    if others:
        print('警告：仍有其他编号残留 ->', others)
    print('输出 docx   :', out_docx)
    print('输出 pdf    :', out_pdf)
    print('meta        :', mp)
    return meta


def main():
    ap = argparse.ArgumentParser(description='材料报验单(MIR)生成')
    ap.add_argument('--root', required=True, help='材料验收资料 目录(含各专业历史报验单docx、通用模板)')
    ap.add_argument('--stats', required=True, help='统计表 xlsx 或其所在目录(取最新版)')
    ap.add_argument('--disc', required=True, choices=list(DISC_CN))
    ap.add_argument('--date', required=True, help='报验日期 YYYY-MM-DD')
    ap.add_argument('--list', required=True, help='材料清单 CSV/JSON')
    ap.add_argument('--out', required=True)
    ap.add_argument('--group-name', help='汇总行/附件标题中文名，如“水泵材料”；默认：单行取材料名，多行取“<专业>材料”')
    ap.add_argument('--group-name-en', help='英文名，如 “pump MATERIALS”')
    ap.add_argument('--contract-no', help='合同编号；不给则留空（不沿用旧单的合同号）')
    ap.add_argument('--keep-contract', action='store_true', help='沿用模板里的合同编号')
    ap.add_argument('--percent', default='100%', help='“到场百分比”列(仅新版式有)，默认100%%')
    ap.add_argument('--default-unit', default='PC', help='清单未给单位时使用，默认 PC')
    ap.add_argument('--template', help='强制指定模板 docx')
    ap.add_argument('--number', type=int, help='强制指定序号(默认 统计表最大+1)')
    ap.add_argument('--no-pdf', action='store_true')
    args = ap.parse_args()
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', args.date):
        raise SystemExit('--date 需为 YYYY-MM-DD')
    generate(args)


if __name__ == '__main__':
    main()
