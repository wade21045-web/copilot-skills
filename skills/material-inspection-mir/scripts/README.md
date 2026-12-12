# 材料报验单 (MIR) 自动生成 / 统计表更新 工具

位置：`/workspace/mir_skill/`
- `gen_mir.py`      按模板生成报验单 docx + pdf + meta.json
- `update_stats.py` 更新统计表：`add`(新增行，正在进行，黄色) / `approve`(已批准，去黄色，登记扫描件)
- `mir_common.py`   共用函数（编号写法、统计表版本选择）
- `unpack_pc_zip.py` 解压从PC打包来的 zip（修正中文名并还原修改时间；“同号取最新”依赖修改时间）

## 约定
| 项 | 写法 |
|---|---|
| 报验单内部/统计表 MIR编号 | `CSCEC-MIR-MEP-PL-006`（与现有报验单、统计表一致） |
| 文件名编号 | `CSCEC-UG-MIR-PL-006 <材料名>.docx`（与现有文件名一致） |
| 专业代码 | EL 电气 / PL 给排水 / HVAC 暖通 / FF 消防 / ICT 综合布线 |
| 日期 | `YYYY-MM-DD` |
| 统计表 | `材料报验清单_YYYYMMDD.xlsx`；每次更新另存新版本（同日 `_v2`、`_v3`…），不覆盖 |

## 编号怎么定
统计表（取最新版本）里该专业最大编号 +1；同时扫描文件夹内 `CSCEC-UG-MIR-<专业>-NNN*.docx`，取两者较大者（文件夹更大时打印警告）。例：PL 现为 005 → 下一个 006。
可用 `--number` 强制指定。

## 模板怎么选
1. 在 `--root`(材料验收资料)下递归找文件名以 `CSCEC-UG-MIR-<专业>-NNN` 开头的 docx，排除含“副本/模板/.bak/格式调整”的文件；
2. 取编号最大者，同号取修改时间最新者（例：PL-005 在 `材料验料单-监理签字(1)\材料领料单-监理签字\`）；
3. 该专业一份都没有 → 回退 `CSCEC-UG-MIR-模板-材料报验单.docx`；也可 `--template` 强制指定。

## 改哪些地方（其余格式、表头、签字栏原样保留，签字栏保持空白）
- **所有出现的 MIR 编号**（表头“编号/Ref.”、汇总行“报审编号”、合并/多列表中每行的报审编号；跨 run 拆分的也处理）——顺带修正旧单里复制遗留的错误编号
- 报验日期（表头）、汇总行报审日期
- 合同编号：**默认清空**（不沿用旧单合同号），用 `--contract-no` 填写；`--keep-contract` 可沿用模板的
- 汇总行：材料名称(组名)、数量=清单行数、单位=“项”、制造商/品牌（单一品牌写品牌；多品牌写“多品牌（详见清单）/ MULTIPLE BRANDS”，此时各行品牌追加到规格列“（品牌：xx）”）、到场百分比（`--percent`，默认100%）
- 附件标题“附件：材料清单（xx）/ATTACHMENT: MATERIAL LIST (xx)”
- 附件清单行：序号(模板为自动编号的不写字) / 物资名称 / 规格型号 / 单位 / 数量；以模板中一行“干净”的数据行为样克隆，旧行全部删除；FF-001 这类拆成多张附件表的，保留第一张表，其余删除

## 材料清单输入格式（CSV，UTF-8；或 JSON 数组，键名相同）
```
材料名称,品牌,规格型号,数量,单位
```
- 必填：材料名称；其余缺则留空(不编造)；单位缺省 `PC`（`--default-unit` 可改）。
- 列名也认：名称/物资名称/name；品牌/厂家/制造商/brand；规格/型号/spec；qty/quantity；unit。
- 专业不在清单里，用 `--disc` 指定（一单一专业）。

## 命令
```bash
# 1) 生成（box 上跑；root=PC“材料验收资料”的镜像）
python3 /workspace/mir_skill/gen_mir.py --root /workspace/mir_work/材料验收资料 \
   --stats /workspace/mir_work/stats --disc PL --date 2026-12-11 \
   --list /workspace/mir_work/list.csv --out /workspace/mir_work/out \
   --group-name 水阀材料 --group-name-en "Water valves MATERIALS" [--contract-no CSCEC-KAATC-MEP-PUR-2026-0xx]
# 2) 登记到统计表（新版本，正在进行+黄色）
python3 /workspace/mir_skill/update_stats.py add --stats /workspace/mir_work/stats \
   --meta "/workspace/mir_work/out/CSCEC-UG-MIR-PL-006 水阀材料.meta.json" [--folder 材料报验单]
# 3) 签字后：登记已批准，并把扫描件按编号改名
python3 /workspace/mir_skill/update_stats.py approve --stats /workspace/mir_work/stats \
   --mir CSCEC-MIR-MEP-PL-006 --scan /workspace/mir_work/scan/xxx.pdf --scan-out-dir /workspace/mir_work/signed
```
`--folder` 是写进统计表“文件位置”的文件夹名（相对“材料验收资料”），默认 `材料报验单`（现有文件夹名）。

## 与 PC 同步（只新建文件，不改/不删/不覆盖已有文件）
**PC → box（只读取）**：需要 ① 最新统计表 xlsx ② `材料验收资料` 下各专业的 docx 与通用模板 docx（不用复制 pdf/图片）。
在 PC 上用 PowerShell 将这些 docx 打成 zip（保留修改时间，`Compress-Archive`），写到 `C:\Users\Wade\AppData\Local\Temp\<文件夹>`，用 CopyToBox 取到 box，再
`python3 unpack_pc_zip.py <zip> /workspace/mir_work/材料验收资料`。

**box → PC（新建）**：
1. CopyFromBox 把新文件(docx/pdf/新版本xlsx/改名后的扫描件)复制到 `C:\Users\Wade\AppData\Local\Temp\<文件夹>`
2. 目标已存在同名文件就停止，换名；不存在才 `Copy-Item -LiteralPath '<临时文件>' -Destination '<目标>'`
   - 报验单 → `…\材料验收资料\材料报验单\`（待确认：是否改用名为“报验单”的新文件夹）
   - 已签字扫描件 → `…\材料验收资料\已签字扫描件\`（新建文件夹，文件名 `CSCEC-UG-MIR-PL-006.pdf`）
   - 统计表新版本 → `…\材料报验及跟新\材料报验清单_YYYYMMDD[_vN].xlsx`
3. `Get-FileHash -LiteralPath … -Algorithm SHA256` 对比源和目标
4. 校验通过后删除 Temp 里自己建的文件夹
PowerShell 一律用 `-LiteralPath`，不要包在 `powershell -Command "…"` 里。

## 已知限制
- 清单是一单一专业；一单多个组（如两类材料同一张单）需要拆成两张或手工处理。
- 模板里的“附件”表是 5 列（序号/名称/规格/单位/数量），没有品牌列；多品牌时品牌并入规格列。
- 单位和数量原样写入，不换算；清单缺的信息留空。
- 模板 PL-005 在 LibreOffice 渲染下第 2 页为空白页（原模板同样如此，Word 里是否出现取决于分页）。
- “到场百分比”默认 100%，若部分到场需用 `--percent` 改。
- 统计表“支撑资料”列新行写“待补充”，需要时再人工/另行匹配。
