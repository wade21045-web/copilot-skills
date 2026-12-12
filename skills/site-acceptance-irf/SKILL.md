---
name: 现场验收
description: >-
  Use when the user says 做验收单 / 现场验收 / asks to create new site inspection
  request (IRF) forms such as 桥架和管线验收, 消防打压, 给水打压, 空调水打压, 风管漏烟, 绝缘测试 for given
  MEP numbers, zones, floors and time, by copying the latest precedent forms;
  also for filing signed IRF scans and updating the acceptance statistics.
---
# 做验收单（现场验收 IRF）流程

回复用户用中文。用户会给：验收编号（如 MEP-103）、区域（Zone A/B/C/D）、楼层、验收内容、验收时间。缺验收时间才问，其余尽量从旧单推断。

## 1. 找样板（只读）
- 验收资料根目录（用户电脑）：`C:\Users\Wade\Desktop\现场进度及验收跟进\现场验收`（如用户给了别的路径，以用户为准）。
- 用 Shell + machineId 只读列出目录，找到**同类型、编号最新**的旧单作样板：
  - 桥架和管线验收：1 份 IRF 表 `CSCEC IRF - MEPxxx.xlsx` + `INSPECTION CHECKLIST CABLE TRAY INSTALLATION WORK-MEP-EL-xxx.docx` + `INSPECTION CHECKLIST FOR MECHANICAL-MEP-ME -xxx.docx`（参考过 MEP097）。
  - 消防打压：1 份 IRF 表 + `INSPECTION CHECKLIST -MEP-FF-xxx.docx`（参考过 MEP096）。
  - 其他类型（给水/空调水打压、风管漏烟、绝缘测试等）同理找最新同类单。
- 再看**整体最新**一份单（任何类型）的日期、区域写法，作为格式基准（如 `13th November. 2026`、`Zone A B D`）。
- 用 CopyToBox 把样板复制到盒子 `/workspace/acceptance/new_<编号范围>/` 处理。

## 2. 只改必须改的内容（原文件内替换，保留字体、版式、logo、表格、勾选框）
- 用 openpyxl / python-docx 在原文件上按 run 替换文字，不要重新生成文档。
- IRF 表 xlsx：编号 MEP-xxx；Item description（照样板句式，如 `pipework/ductwork/cable tray installation of 1F Zone A B D`、`FireFighting system pressure test on the 1st floor of Zone A D`）；Area；Date；Time。提交/接收日期一般是公式引用 Date，会自动跟随。提交人、接收人、勾选项保持样板不变（不同区提交人可能不同，需提醒用户确认）。
- 检查表 docx：Form 编号、Location（如 `1F ZONE A B D`、`ZONE A D 1st floor`）、Date（dd/mm/yyyy）。顺带修正样板中明显错误的日期。
- 删除样板中属于旧验收的现场照片/压力表照片，保留照片格子。设计压力等原本空白的栏保持空白。
- 楼层写法：旧单中“一层”= 1F / 1st floor，GF 单独计；不确定时按 1F 写并提醒用户。
- Drawing No 等样板为“/”的保持不变。

## 3. 校验
- 把每个文件渲染成 PDF/PNG（LibreOffice），与样板逐张对比版式一致。

## 4. 放回用户电脑
- 每个验收新建一个文件夹，命名：`CSCEC IRF - MEPxxx <区域> <楼层><验收内容>`（用用户原话的中文描述，如 `CSCEC IRF - MEP103 A B D区 一层桥架和管线验收`）。
- 先确认目标位置无同名文件夹；只新建，绝不修改、覆盖、删除已有文件。用 CopyFromBox 复制到验收根目录下，复制后列目录确认。

## 5. 汇报
- 列出新建文件夹和文件、参照的样板编号、每类文件改了哪些字段。
- 列出需用户确认的点：楼层写法（1F 还是 GF）、提交人、编号是否连续、照片待补等。

## 6. 签字版归档与统计（用户发来已签字扫描件时）
- 扫描件按 IRF 拆分：每份 = IRF 封面 + 对应检查清单（桥架单：IRF→EL→ME）+ 照片页；放入 `现场验收\CSCEC IRF - MEPxxx …\` 对应文件夹，文件名 `MEP-xxx.pdf`（如 MEP-0101.pdf），先查重名。
- **审批判定规则（Wade 2026-11-18 确认）：承包方和监理双方都已签字的 IRF，即使“The works are / Approved”栏未勾选，也算“已批准”。** 统计表状态写“已批准”，不再列为存疑。
- 统计表：不改原 `验收完成情况统计.xlsx`，另存 `验收完成情况统计_更新YYYYMMDD.xlsx`；同步更新“已完成验收清单”（新增行+记录数公式）、“楼层×验收项”矩阵（✓ MEP-xxx，复制原✓单元格样式）、“待确认-存疑”。跨页公式页名加引号，设置打开时重算，用 LibreOffice 重算检查无错误值。
