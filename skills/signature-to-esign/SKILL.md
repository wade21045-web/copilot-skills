---
name: signature-to-esign
description: >-
  Use when the user wants a scanned or photographed handwritten signature turned
  into an electronic signature (转化为电子签 / 电子签名), including removing ruled lines
  or underlines, transparent PNG output.
---
# signature-to-esign

## When to use
- The user has a scanned handwritten signature (on plain or ruled paper) and wants an
  electronic signature to paste into Word / Excel / PDF sign-off boxes.
- Outputs per input: `<name>_透明.png` (RGBA, black ink, transparent background) and
  `<name>_白底.png` (black ink on white), plus one `预览.png` showing all transparent
  results on light gray.

## Pipeline (scripts/signature_to_esign.py)
1. **Load**: flatten any alpha onto white, convert to grayscale.
2. **Ink alpha**: `alpha = clip((white - gray) / (white - black), 0, 1)` with white≈235,
   black≈60. Keeps anti-aliased stroke edges. Work at 4× upscale (cubic) for smooth edges.
3. **Ruled-line detection**: Hough probabilistic lines, keep near-horizontal segments
   (|slope| ≤ 0.08), cluster by intercept, then keep only lines whose dark-pixel coverage
   along the line is ≥ 0.55 of the width. This avoids mistaking near-horizontal letter
   strokes for ruled lines. Refine sub-pixel with a weighted centroid of dark pixels in
   columns that have no signature stroke nearby.
4. **Remove the line and rebuild crossings** (choose per image, check visually):
   - `directional` (default): inside a band around the line (±2 px original), probe just
     outside the band on both sides along directions up to ±70° from the line normal. If
     both sides show a stroke *centered* on that direction, fill the pixel as a crossing
     stroke; otherwise clear it. Best when strokes cross the line roughly across it.
   - `connect`: clear the band, skeletonize the strokes outside it, find stroke ends near
     the band, pair ends on opposite sides by distance and tangent direction, and join
     each pair with a cubic Bézier of the local stroke width. Use when a stroke runs
     *along* the line (e.g. the bottom of a loop sitting just under an underline), where
     `directional` tends to fill the loop into a blob.
5. **Specks**: drop connected components smaller than ~3 original px² unless protected
   with `--keep x0,y0,x1,y1`. Remove a specific dirt spot with `--drop x,y`. Always look at
   small isolated marks first: dots, dashes, and pen flicks can be part of the signature.
6. **Export**: downscale to the requested `--scale` (default 2× original), crop to ink
   bounding box, add `--margin` (default 10 output px), padding if the scan edge is
   closer. Transparent: RGB = 0, alpha = ink. White: 255 − alpha.
7. **Preview**: composite the transparent versions on light gray (#EBEBEB) side by side.

## Run
The script lives next to this file at `scripts/signature_to_esign.py` (skills folder `signature-to-esign`).
```
python3 scripts/signature_to_esign.py in1.png in2.png --outdir out --scale 2 --margin 10
python3 scripts/signature_to_esign.py ruled.png --outdir out --method connect --drop 174,96
```
Dependencies: numpy, opencv-python, Pillow, scikit-image. Reads inputs, writes only to
`--outdir`. No network access, no deletion.

## Visual checks before delivering
- Ruled line gone along its whole length, including inside loops.
- Strokes continuous where they crossed the line; no blobs, no thick/lumpy connectors.
- Intentional small marks (dots, dashes) kept; dirt specks gone.
- Composite the transparent PNG on a colored background (e.g. blue) to confirm there is
  no gray/white halo and the ink is pure black.
- Margins ≈ 10 px on all sides.

## Known limitations
- Loops whose bottom curve runs just under the underline are the hard case: directional
  filling can blob them; endpoint connectors keep the outline but can leave a small step
  or a thicker segment at the join. Inspect at high zoom and report any such spot.
- Only near-horizontal ruled lines are handled (vertical rulings are not).
- Very low-resolution scans limit how sharp the result can be.

## Related GitHub projects (none repairs crossings)
- fchaussin/signature-remove-bg (MIT): background removal web service; its line cleaning
  subtracts detected ruled lines, which breaks strokes at crossings.
- yatrinn/PNG_signature_extractor: its README says ruled/grid paper is not supported.
- BlackhatShiftey/InkDrop (MIT): skill with background removal by hard threshold, crop,
  smooth alpha, fixed canvas. Safe, but no ruled-line removal.
