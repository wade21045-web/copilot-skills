---
name: diagram-design
description: >-
  Use when the user asks to draw a professional diagram (flowchart, phased
  process, swimlane, timeline, Gantt, schedule network, fishbone, architecture,
  etc.) as HTML/SVG/PNG, e.g. "用 diagram-design 画一张……的图".
---
# diagram-design

Wrapper for the open-source MIT skill https://github.com/cathrynlavery/diagram-design (v2.6, commit 915911e, safety-checked 2026-12-10: no file deletion, no data upload; only optional `report_issue.py --submit` touches the network).

## Setup (once per box)
1. If `/home/box/skills-src/diagram-design` is missing: `git clone --depth 1 https://github.com/cathrynlavery/diagram-design /home/box/skills-src/diagram-design`.
2. The real skill lives in `/home/box/skills-src/diagram-design/skills/diagram-design/` (SKILL.md, `references/`, `assets/` templates, `scripts/`).
3. PNG export needs Playwright: a venv at `/home/box/pwenv` with playwright, using the box Chrome. For CJK text, make sure Noto CJK fonts are installed and add Noto Sans SC to the font link.

## Steps
1. Read the upstream SKILL.md, then the matching `references/type-*.md`, `style-guide.md` and `layout-budget.md`.
2. Gather the real content first (user files, notes, other assistants' transcripts if the user asked). Don't invent facts, and mark any generic fill-in.
3. Pick the diagram type, use the default palette unless the user names one, and keep within the layout budget (group into zones if more than about 9 nodes).
4. Build the HTML from `assets/template*.html` into a new folder under `/workspace/diagrams/<name>/`.
5. Run `scripts/self_check.py` and `scripts/verify_geometry.py`, and fix any findings.
6. Export a 2x PNG of the full page including the title. The upstream `export_png.py` captures only the SVG, so use a full-page Playwright screenshot when the title is needed. Open the PNG and check text renders, nothing overlaps and nothing is clipped.
7. Deliver both the HTML and the PNG. Never run `report_issue.py --submit` without the user's approval.
