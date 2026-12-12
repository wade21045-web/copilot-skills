---
name: 质量管理汇报更新skill
description: >-
  Use when the user asks to update the monthly MEP quality/progress reporting
  set: the 质量整改通知单 (new photos + descriptions, signatures, PDF), the 现场进度及验收跟进
  PPT (质量管理情况 page and 整改台账 page), and the 月报 docx 机电验收进展 table.
---
# 质量管理汇报更新

Updates three linked monthly files for a construction MEP project: (A) 质量整改通知单, (B) 月报 docx 机电验收进展 table, (C) 现场进度及验收跟进 PPT. Reply to the user in Chinese.

## Ground rules (always)
- Before editing, send the user a short plan (what changes, which photos go where, open questions) and wait for confirmation when they ask for that, or when photo pairing / data is ambiguous.
- Only add/update; never change formatting (fonts, sizes, borders, column widths, layout). Replace text inside existing runs; swap pictures inside the same shapes; crop photos to the frame ratio, never stretch.
- Never invent data (dates, floors, zones, counts). Unknown values: keep the old value or use a clearly marked placeholder and tell the user.
- Work on the box on copies; always save NEW versioned files (_v2, _v3 …, or a dated name). On the user's PC only create new files/folders; never overwrite, modify or delete existing ones (check the target folder first; add a suffix if the name exists).
- Render every output (soffice → PDF → pdftoppm) and look at the render before delivering; send the file plus a preview image.
- Heavy work goes to a background worker; keep the chat short.

## A. 质量整改通知单 (docx, 1 page A4)
Layout: title; table with header 检查质量问题照片 | 整改后照片; per group one photo row + one row 问题描述：… | 整改措施：…; a spare empty row; bottom line 检查人： / 整改负责人：.
1. Get the latest notice docx and the month's site photos from the user.
2. Pair photos into groups (problem → after, same scene). Propose pairing + draft descriptions in the established style; confirm.
3. Replace the photos (same picture boxes, cropped to box ratio, subject visible) and the description texts; keep the 问题描述：/整改措施： prefixes; keep 1 page.
4. Save as 整改通知单_<YYYY年M月>.docx.
5. Signatures: if the user sends a signature image, crop only the handwritten parts (no printed labels), make the white background transparent, place each after its label (~1–1.2 cm high, vertically centred), save *_签字.docx and export *_签字.pdf to the folder the user names (default for this user: D:\工作文件\质量\整改通知单).

## B. 月报 docx — （2）机电验收进展 table
1. Source of truth: the site acceptance (IRF / MEP-xxx) folders and the user's stats rules (both-side signed IRF = 已通过验收/已批准; prepared but unsigned = 正在进行; user-stated completions count as done).
2. Append one row per IRF (never merge), Chinese only, by deep-copying the last existing row so height/borders/widths/宋体 9pt/centring stay identical; continue 序号.
3. Reconcile 序号 vs MEP numbers when asked; report gaps/duplicates instead of guessing. Fix typos only with evidence (IRF xlsx/dates) and report before/after.
4. If 序号 wraps (3 digits), reduce that column's left/right cell margins rather than widening it.
5. Apply user edits (delete rows, change status) as a new version; render the table end.

## C. PPT 现场进度及验收跟进
- 六、质量管理情况 page: put the month's 整改销项 facts at the front of the 整改销项 text (e.g. 'X月下发质量整改通知单N份、问题M项……已全部整改闭合，销项率100%'), keep the original sentence; update the footnote source note. Leave 质量活动 (例会/交底 etc.) unchanged unless the user gives new numbers.
- 质量整改台账及整改通知单示例 page: add one row per new issue (copy existing row format; 时间 as YYYY.MM; 状态 已闭环; 部位 from the notice — ask if unknown), update the 本期亮点 cumulative count (e.g. 6—N月累计X项全部闭环), and swap the example image for the latest signed notice render (cropped to the notice content, same shape).
- Acceptance ledger slides: append new acceptance rows only if they fit; if overflow, propose a fix (e.g. shorter date format) and wait for approval.
- Keep everything on-slide (check overlap/overflow in the render).

## Delivery
- Copy new files to the user's working folder (this user: C:\Users\Wade\Desktop\现场进度及验收跟进\) and, when asked, the monthly-report folder (C:\Users\Wade\Desktop\项目各种汇报\项目经理月报\).
- Tell the user: what changed (before/after), what was left unchanged and why, placeholders needing their input, and where files are saved.
