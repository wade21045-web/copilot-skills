---
name: material-inspection-mir
description: >-
  Use when the user gives a material list and asks for a 材料报验单 (MIR) to be
  generated from the project template and added to the 材料报验清单 stats table, or
  sends signed MIR scans so they can be filed and the stats row changed to 已批准.
---
# 材料报验单（MIR）生成与统计表更新

Scripts live on the box at `/workspace/mir_skill/`, with a backup in the bot store at `/cursor/stores/store-f8da42b9-90eb-4917-90c9-7f69b45ffd66/mir_skill/`. If `/workspace/mir_skill` is missing, copy it back from the store. Read `README.md` there for the full options.

## Conventions (confirmed by the user on 2026-12-11)
- Discipline codes: EL 电气 / PL 给排水 / HVAC 暖通 / FF 消防 / ICT 综合布线. One form covers one discipline; split a mixed list into several forms.
- Number inside the form and in the stats table: `CSCEC-MIR-MEP-<专业>-NNN`. File name: `CSCEC-UG-MIR-<专业>-NNN <材料名>.docx`. The next number is the higher of the stats-table max and the folder max, plus 1.
- Template: the highest-numbered docx of the same discipline, excluding names containing 副本/模板/.bak/格式调整. Fall back to `CSCEC-UG-MIR-模板-材料报验单.docx`. Keep all formatting, headers and the signature block. Change only the number (everywhere it appears), the date, the summary row and the attachment material rows.
- Contract number is empty by default, so ask for it. 到场百分比 defaults to 100%. The attachment has no brand column, so a brand goes into the spec column as “（品牌：xx）”.
- PC folders (user's PC, under `C:\Users\Wade\Desktop\材料报验及跟新\`):
  - New forms go in `材料验收资料\材料报验单\`.
  - Signed scans go in `材料验收资料\已签字扫描件\CSCEC-UG-MIR-<专业>-NNN.pdf`.
  - The stats table is `材料报验清单_YYYYMMDD[_vN].xlsx`. Every update is a NEW version, never an overwrite.
- Status rules: a new row is 正在进行 with yellow fill. Once both contractor and consultant have signed, the row is 已批准 with no fill. Write “待补充” for support docs. Never invent data.

## Steps: new forms
1. Before starting, state your understanding and plan (disciplines, number, date, group name, contract no, 到场百分比, output files), then wait for the user's confirmation.
2. Get the inputs from the PC, read-only. You need the latest stats xlsx and each discipline's MIR docx plus the generic template. On the PC, zip them with `Compress-Archive` into `C:\Users\Wade\AppData\Local\Temp\<folder>` so modification times are kept. Use CopyToBox to bring the zip over, then run `python3 unpack_pc_zip.py <zip> /workspace/mir_work/材料验收资料`. PowerShell commands must use `-LiteralPath` and must not be wrapped in `powershell -Command`.
3. Save the material list as UTF-8 CSV with the columns `材料名称,品牌,规格型号,数量,单位`. Only 材料名称 is required.
4. `python3 /workspace/mir_skill/gen_mir.py --root /workspace/mir_work/材料验收资料 --stats <stats dir> --disc <专业> --date YYYY-MM-DD --list <csv> --out <out> --group-name <中文组名> --group-name-en <英文> [--contract-no …] [--percent …]`
5. Render the PDF pages to PNG and check them against the template: the number is correct everywhere, the list is complete, and the signature block is blank and intact. Show the user the page image.
6. `python3 /workspace/mir_skill/update_stats.py add --stats <stats dir> --meta <out>/<name>.meta.json`
7. Copy the docx, the pdf and the new stats version to the PC as NEW files:
   - CopyFromBox to `C:\Users\Wade\AppData\Local\Temp\<folder>`.
   - If the target already exists, stop and pick another name. Otherwise `Copy-Item -LiteralPath`.
   - Compare SHA256, then delete the temp folder.
8. Report to the user: the numbers, the file paths and any items left blank.

## Steps: signed scans
1. Match each scan to its MIR number by reading the scan. Confirm with the user if it's unclear.
2. `python3 /workspace/mir_skill/update_stats.py approve --stats <stats dir> --mir CSCEC-MIR-MEP-<专业>-NNN --scan <scan.pdf> --scan-out-dir <signed dir>`
3. Copy the renamed scan to `已签字扫描件\` and the new stats version to the PC using the same new-file-only procedure. Report what was approved.

## Never
- Modify, overwrite or delete an existing file on the user's PC.
- Fill signatures.
- Guess a contract number, brand or quantity.
