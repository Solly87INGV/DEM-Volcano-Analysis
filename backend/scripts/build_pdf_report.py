#!/usr/bin/env python3
"""PDF report of a run (v0.6.0).

Usage: build_pdf_report.py <processId>      -> <OUTPUTS_DIR>/<processId>/report.pdf

Three A4 pages: the measured rim with its values, how they were obtained and
what they mean, the terrain maps. Nothing is detected or measured here: the
values come from run_summary.py, which reads the metrics of the run. The
definitions follow the method section of the article on MorphoVolc 2.0.
"""
import io
import math
import os
import sys
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib
import numpy as np
import rasterio
from PIL import Image
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

import run_summary
from volume_unified import _shade_relief

APP_VERSION = "0.6.0"
ENGINE_VERSION = "0.5.2"
SOURCE = f"https://github.com/Solly87INGV/DEM-Volcano-Analysis/tree/v{APP_VERSION}"

ASSETS = Path(__file__).resolve().parent.parent / "assets"
W, H = A4
M = 36.0            # side margin
CW = W - 2 * M      # width of the text
FOOT = H - 48.0     # top of the footer
PAGES = 3

INK, MUTED, LINE = HexColor("#17212B"), HexColor("#55626E"), HexColor("#D5DBE0")
APP, USER, USER_INK = HexColor("#0072B2"), HexColor("#C24E00"), HexColor("#A34100")
APP_FILL, USER_FILL, GROUND = HexColor("#B3DCF4"), HexColor("#F6C7A6"), HexColor("#D3D8DC")
USER_GROUND, DARK, YELLOW = HexColor("#FDEFE6"), HexColor("#101820"), HexColor("#FFE14D")

TYPE_LABEL = {"accepted": "Accepted.", "rejected": "Rejected.", "not_found": "Nothing found."}
NOT_MEASURABLE = "not measurable"


# ---------------------------------------------------------------- text
def register_fonts():
    for name, file in (("Barlow", "Barlow-Regular"), ("Barlow-Medium", "Barlow-Medium"),
                       ("Barlow-Bold", "Barlow-SemiBold"), ("Condensed", "BarlowCondensed-SemiBold")):
        pdfmetrics.registerFont(TTFont(name, str(ASSETS / "fonts" / f"{file}.ttf")))
    pdfmetrics.registerFontFamily("Barlow", normal="Barlow", bold="Barlow-Bold", italic="Barlow", boldItalic="Barlow-Bold")


def style(size=10.2, lead=None, color=INK, font="Barlow", align=TA_LEFT):
    return ParagraphStyle("s", fontName=font, fontSize=size, leading=lead or size * 1.36, textColor=color, alignment=align)


def decimal(v):
    """As in the interface: two decimals from 1 up, three digits below."""
    if v is None or not math.isfinite(v):
        return "—"
    if abs(v) >= 100:
        return f"{v:.1f}"
    if abs(v) >= 1:
        return f"{v:.2f}"
    if v == 0:
        return "0"
    digits = max(0, 2 - math.floor(math.log10(abs(v))))
    return f"{v:.{digits}f}"


def metres(v):
    return "—" if v is None or not math.isfinite(v) else f"{v:.0f}"


class Sheet:
    """Canvas with the origin at the top left, in points."""

    def __init__(self, path):
        self.c = Canvas(path if hasattr(path, "write") else str(path), pagesize=A4, pageCompression=1)

    def text(self, x, y, s, size=10.2, font="Barlow", color=INK, right=False):
        """One line; y is the baseline."""
        self.c.setFillColor(color)
        self.c.setFont(font, size)
        (self.c.drawRightString if right else self.c.drawString)(x, H - y, s)
        return pdfmetrics.stringWidth(s, font, size)

    def para(self, x, y, w, markup, st=None):
        """Wrapped text; y is the top. Returns the bottom."""
        p = Paragraph(markup, st or style())
        _, h = p.wrap(w, H)
        p.drawOn(self.c, x, H - y - h)
        return y + h

    def rect(self, x, y, w, h, fill=None, stroke=None, width=1, radius=0):
        if fill:
            self.c.setFillColor(fill)
        if stroke:
            self.c.setStrokeColor(stroke)
            self.c.setLineWidth(width)
        self.c.roundRect(x, H - y - h, w, h, radius, stroke=int(bool(stroke)), fill=int(bool(fill)))

    def path(self, points, stroke=None, width=1, dash=None, fill=None, close=False, cap=1):
        c = self.c
        p = c.beginPath()
        p.moveTo(points[0][0], H - points[0][1])
        for x, y in points[1:]:
            p.lineTo(x, H - y)
        if close:
            p.close()
        c.saveState()
        c.setLineJoin(1)
        c.setLineCap(cap)
        if dash:
            c.setDash(*dash)
        if stroke:
            c.setStrokeColor(stroke)
            c.setLineWidth(width)
        if fill:
            c.setFillColor(fill)
        c.drawPath(p, stroke=int(bool(stroke)), fill=int(bool(fill)))
        c.restoreState()

    def rule(self, y, x0=M, x1=W - M, color=INK, width=1.1):
        self.path([(x0, y), (x1, y)], stroke=color, width=width, cap=0)

    def clip(self, x, y, w, h):
        self.c.saveState()
        p = self.c.beginPath()
        p.rect(x, H - y - h, w, h)
        self.c.clipPath(p, stroke=0, fill=0)

    def unclip(self):
        self.c.restoreState()

    def image(self, img, x, y, w, h, quality=92):
        data = io.BytesIO()
        img.convert("RGB").save(data, "JPEG", quality=quality, subsampling=0)
        data.seek(0)
        self.c.drawImage(ImageReader(data), x, H - y - h, w, h)

    def cross(self, x, y, r=6):
        for color, width in ((INK, 3.8), (YELLOW, 1.9)):
            self.path([(x - r, y), (x + r, y)], stroke=color, width=width, cap=0)
            self.path([(x, y - r), (x, y + r)], stroke=color, width=width, cap=0)


# ---------------------------------------------------------------- the run
class Run:
    def __init__(self, folder):
        self.s = run_summary.build(folder)
        if self.s["needs_measuring"]:
            raise ValueError("The rim has changed after the last measurement. Measure again, then open the report.")
        self.by_user = self.s["current"]["source"] == "user"
        self.v = self.s["current"]["values"]
        with rasterio.open(folder / "dem_working.tif") as src:
            dem = src.read(1).astype(float)
            self.cell = abs(src.transform.a)
            nodata = src.nodata
            auto = run_summary.read_json(folder / "caldera_rim_auto.geojson")
            edited = run_summary.read_json(folder / "caldera_rim_edited.geojson") if self.by_user else None
            self.auto_ring = run_summary.ring_on_grid(auto, src)
            self.user_ring = run_summary.ring_on_grid(edited, src)
            self.seed = None
            lonlat = self.s["volcano"]["location_lonlat"]
            if lonlat:
                xs, ys = rasterio.warp.transform("EPSG:4326", src.crs, [lonlat[0]], [lonlat[1]])
                self.seed = ~src.transform * (xs[0], ys[0])
        self.valid = np.isfinite(dem) & (dem > -9000)
        if nodata is not None and np.isfinite(nodata):
            self.valid &= dem != nodata
        self.dem = np.where(self.valid, dem, np.nan)
        self.relief = _shade_relief(np.where(self.valid, dem, 0.0), self.valid, (self.cell, self.cell))
        self.ring = self.user_ring if self.by_user and self.user_ring is not None else self.auto_ring
        self.color = USER if self.by_user else APP
        volcano, d = self.s["volcano"], self.s["dem"]
        self.name = volcano["name"] or Path(d["file"] or "Unnamed volcano").stem


def grey(relief, valid):
    v = np.where(valid, 38 + relief * 214, 222)
    return Image.fromarray(np.clip(v, 0, 255).astype(np.uint8), "L")


def draw_rims(sheet, run, to_page, scale=1.0):
    """Automatic rim in blue (dashed when it was replaced), user's in orange."""
    def line(ring, color, width, dash=None):
        pts = [to_page(c, r) for c, r in ring]
        sheet.path(pts, stroke=white, width=width + 2.2 * scale, close=True)
        sheet.path(pts, stroke=color, width=width, dash=dash, close=True, cap=0 if dash else 1)
    replaced = run.by_user and run.user_ring is not None
    if run.auto_ring is not None:
        if replaced:
            line(run.auto_ring, APP, 1.9 * scale, ([4.6 * scale, 3.4 * scale], 0))
        else:
            line(run.auto_ring, APP, 3.0 * scale)
    if replaced:
        line(run.user_ring, USER, 3.2 * scale)


# ---------------------------------------------------------------- page 1
def header(sheet):
    sheet.rect(0, 0, W, 54, fill=DARK)
    logo = ImageReader(str(ASSETS / "INGV_white.png"))
    w, h = logo.getSize()
    sheet.c.drawImage(logo, M, H - 45, 36 * w / h, 36, mask="auto")
    sheet.text(M + 36 * w / h + 12, 31.5, "MorphoVolc 2.0", 12.8, "Barlow-Bold", white)
    sheet.text(W - M, 31.5, "Caldera measurement report", 10.5, color=white, right=True)


def footer(sheet, run, page):
    d = run.s["dem"]
    when = ""
    try:
        t = datetime.fromisoformat(run.s["measured_at"].replace("Z", "+00:00"))
        when = f", {t.day} {t:%B %Y}"
    except (AttributeError, ValueError):
        pass
    sheet.rule(FOOT, width=0.75)
    crs = d["crs_name"] or d["crs"]
    cell = f"{d['cell_m']:.2f}".rstrip("0").rstrip(".")
    sheet.text(M, FOOT + 13, fit(f"DEM: {d['file']}, {cell} m, {crs}. Version {APP_VERSION}, detection engine {ENGINE_VERSION}.", 8.8, CW - 70), 8.8)
    sheet.text(M, FOOT + 25, f"Run {run.s['process_id']}{when}", 8.8)
    sheet.text(W - M, FOOT + 13, f"Page {page} of {PAGES}", 8.8, right=True)


def fit(s, size, width, font="Barlow"):
    if pdfmetrics.stringWidth(s, font, size) <= width:
        return s
    while s and pdfmetrics.stringWidth(s + "…", font, size) > width:
        s = s[:-1]
    return s + "…"


def map_window(run, side):
    """Square window on the grid (left, top, size in cells) around the rims."""
    rows, cols = run.dem.shape
    rings = [r for r in (run.auto_ring, run.user_ring) if r is not None]
    if not rings:
        n = max(rows, cols)
        return (cols - n) / 2, (rows - n) / 2, n
    pts = np.vstack(rings)
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    size = max(float((hi - lo).max()) * 1.32, 24.0)
    cx, cy = (lo + hi) / 2
    x, y = cx - size / 2, cy - size / 2
    # stay on the DEM where it is wide enough
    x = min(max(x, 0), cols - size) if size <= cols else (cols - size) / 2
    y = min(max(y, 0), rows - size) if size <= rows else (rows - size) / 2
    return x, y, size


def scale_bar(sheet, x, y, points_per_m, longest):
    """Round length, not longer than `longest` points; (x, y) is the bottom left."""
    target = longest / points_per_m
    unit = 10 ** math.floor(math.log10(target))
    length = max(k * unit for k in (1, 2, 5) if k * unit <= target)
    label = f"{length / 1000:g} km" if length >= 1000 else f"{length:g} m"
    bar = length * points_per_m
    text = pdfmetrics.stringWidth(label, "Barlow-Bold", 9.6)
    sheet.rect(x, y - 17, bar + text + 18, 17, fill=white)
    sheet.rect(x + 6, y - 10.2, bar, 3.4, fill=INK)
    sheet.text(x + 6 + bar + 6, y - 5.2, label, 9.6, "Barlow-Bold")


def big_map(sheet, run, x, y, side):
    left, top, size = map_window(run, side)
    k = side / size
    rows, cols = run.dem.shape
    c0, r0 = max(0, int(math.floor(left))), max(0, int(math.floor(top)))
    c1, r1 = min(cols, int(math.ceil(left + size))), min(rows, int(math.ceil(top + size)))
    img = grey(run.relief[r0:r1, c0:c1], run.valid[r0:r1, c0:c1])
    zoom = min(8.0, max(1.0, 1100 / max(img.size))) if max(img.size) < 1100 else 1100 / max(img.size)
    img = img.resize((max(1, round(img.width * zoom)), max(1, round(img.height * zoom))), Image.BICUBIC)

    def to_page(c, r):
        return x + (c - left) * k, y + (r - top) * k

    sheet.rect(x, y, side, side, fill=HexColor("#DEE2E5"))
    sheet.clip(x, y, side, side)
    ix, iy = to_page(c0, r0)
    sheet.image(img, ix, iy, (c1 - c0) * k, (r1 - r0) * k)
    draw_rims(sheet, run, to_page)
    if run.seed:
        sheet.cross(*to_page(*run.seed))
    if run.s["section"]:
        # where the section runs: a mark on each side of the map
        sy = to_page(0, math.floor(run_summary.centroid(run.ring)[1]) + 0.5)[1]
        for px, d in ((x, 9), (x + side, -9)):
            sheet.path([(px, sy - 5.5), (px + d, sy), (px, sy + 5.5)], stroke=white, width=1.2, fill=INK, close=True)
    sheet.unclip()
    scale_bar(sheet, x + 10, y + side - 10, k / run.cell, side * 0.26)
    inside = run.seed is not None and left <= run.seed[0] <= left + size and top <= run.seed[1] <= top + size
    return inside


def legend(sheet, run, x, y, seed_inside):
    items = []
    if run.by_user:
        items.append(("user", "Final rim, supplied by the user"))
    if run.auto_ring is not None:
        items.append(("auto-dash" if run.by_user else "auto", "Automatic rim"))
    if run.seed is not None:
        items.append(("seed", "GVP location") if seed_inside else ("", "GVP location: outside this map"))
    for kind, label in items:
        if kind == "seed":
            sheet.cross(x + 7, y, 4.5)
            x += 18
        elif kind:
            color = USER if kind == "user" else APP
            sheet.path([(x, y), (x + 19, y)], stroke=color, width=2.6 if kind != "auto-dash" else 2,
                       dash=([4, 3], 0) if kind == "auto-dash" else None, cap=0)
            x += 25
        x += sheet.text(x, y + 3.4, label, 9.6) + 15


def big_value(sheet, x, y, w, title, value, unit, note=""):
    sheet.rule(y, x, x + w)
    sheet.text(x, y + 17, title, 11.2, "Barlow-Bold")
    if unit:
        n = sheet.text(x, y + 46, value, 31.5, "Condensed")
        sheet.text(x + n + 6, y + 46, unit, 13.5, "Barlow-Medium")
    else:
        sheet.text(x, y + 40, value, 14.5, "Barlow-Medium", MUTED)
    if note:
        sheet.para(x, y + 51, w, note, style(9.3, 11.8, MUTED))


def notice(sheet, run, y):
    """Warning across the page, when the values are not a measurement."""
    if run.v["measurable"]:
        return y
    if run.v["rim_found"]:
        title = "This rim does not enclose a measurable depression"
        text = "Do not use it as a caldera measurement. Check it on the relief, correct it in the app and measure again."
    else:
        title, text = "The app found no rim", "Draw it or import it in the app, then measure."
    sheet.rect(M, y, CW, 40, fill=USER_GROUND, stroke=USER_INK, width=1.1, radius=4)
    sheet.path([(M + 21, y + 11), (M + 31, y + 28), (M + 11, y + 28)], fill=USER_INK, close=True)
    sheet.path([(M + 21, y + 17), (M + 21, y + 22)], stroke=white, width=1.7)
    sheet.path([(M + 21, y + 25), (M + 21, y + 25.2)], stroke=white, width=1.7)
    sheet.text(M + 42, y + 17, title, 12, "Barlow-Bold")
    sheet.text(M + 42, y + 31, text, 10)
    return y + 52


def origin_text(run):
    s = run.s
    det = s["detection"]
    parts = []
    if run.by_user:
        rim = s["current"]["rim"]
        if rim:
            parts.append(f'<font name="Barlow-Bold" color="#A34100">Supplied by the user.</font> {escape(rim["text"])}, {rim["points"]} points.')
        else:
            parts.append('<font name="Barlow-Bold" color="#A34100">Supplied by the user.</font>')
    if det:
        lead = "Automatic attempt." if run.by_user else "Automatic rim, not changed by the user."
        if not run.v["rim_found"]:
            lead = "No automatic rim."
        steps = " ".join(f'{t["name"]}: {TYPE_LABEL[t["verdict"]].lower()[:-1]}. {escape(t["text"])}' for t in det["steps"])
        parts.append(f'<font name="Barlow-Bold" color="#0072B2">{lead}</font> {steps}')
    elif run.by_user:
        parts.append("The automatic result was not kept by the earlier version that corrected this run.")
    return parts


def small_table(sheet, x, y, w, head, rows, cols, size=10.2, row_h=19.5):
    """cols: right edge of each value column, as a fraction of w."""
    if any(h for h, _ in head):
        for (label, color), f in zip(head, cols):
            sheet.text(x + w * f, y + 9, label, size, "Barlow-Bold", color, right=True)
        y += 14
    sheet.rule(y, x, x + w)
    for title, *values in rows:
        base = y + row_h * 0.68
        sheet.text(x, base, title, size, "Barlow-Medium")
        for i, (value, f) in enumerate(zip(values, cols)):
            last = i == len(values) - 1
            missing = value in (NOT_MEASURABLE, "no rim")
            sheet.text(x + w * f, base, value, size, "Barlow-Bold" if last and not missing else "Barlow",
                       INK if last and not missing else MUTED, right=True)
        y += row_h
        sheet.rule(y, x, x + w, LINE, 0.75)
    return y


def cell_values(v):
    """Area, depth and volume of one rim, ready to print."""
    if not v["rim_found"]:
        return ["no rim"] * 3
    if not v["measurable"]:
        return [f"{decimal(v['area_km2'])} km²", NOT_MEASURABLE, NOT_MEASURABLE]
    return [f"{decimal(v['area_km2'])} km²", f"{metres(v['depth_m'])} m", f"{decimal(v['volume_km3'])} km³"]


def section(sheet, run, y, bottom):
    s = run.s["section"]
    v = run.v
    measured = v["measurable"]
    sheet.text(M, y + 10, "What was measured, west–east section" if measured else "West–east section", 12.8, "Barlow-Bold")
    y += 18
    caption_h = 38
    room = bottom - caption_h - y
    d, z = s["distance_m"], s["elevation_m"]
    known = [q for q in z if q is not None]
    if len(known) < 2:
        return
    top = max(known + ([v["rim_elevation_m"]] if measured else []))
    low = min(known + ([v["floor_elevation_m"]] if measured else []))
    span = max(top - low, 1.0) * 1.25
    length = d[-1] - d[0]
    per_pt = length / CW
    natural = span / per_pt
    height = natural if 62 <= natural <= room else max(62.0, min(room, 105.0 if natural < 62 else room))
    enlarged = height / natural

    def px(m):
        return M + (m - d[0]) / per_pt

    def py(e):
        return y + height * 0.08 + (top - e) / span * height

    ground = [(px(m), py(e)) for m, e in zip(d, z) if e is not None]
    base = y + height
    color, fill = (USER, USER_FILL) if run.by_user else (APP, APP_FILL)
    sheet.clip(M, y, CW, height)
    sheet.path([(ground[0][0], base)] + ground + [(ground[-1][0], base)], fill=GROUND, close=True)
    rim = s["rim_m"]
    pairs = [(px(rim[i]), px(rim[i + 1])) for i in range(0, len(rim) - 1, 2)]
    if measured:
        zr, zf = py(v["rim_elevation_m"]), py(v["floor_elevation_m"])
        for a, b in pairs:
            gx, gy = np.array(ground).T
            xs = np.concatenate([[a], gx[(gx > a) & (gx < b)], [b]])
            cavity = [(q, max(g, zr)) for q, g in zip(xs, np.interp(xs, gx, gy))]
            sheet.path([(a, zr)] + cavity + [(b, zr)], fill=fill, close=True)
    sheet.path(ground, stroke=INK, width=1.4)
    if measured:
        for a, b in pairs:
            sheet.path([(a, zr), (b, zr)], stroke=INK, width=0.9, dash=([3.8, 3], 0), cap=0)
            sheet.path([(a, zf), (b, zf)], stroke=INK, width=0.9, dash=([1.2, 2.2], 0), cap=0)
        a, b = max(pairs, key=lambda q: q[1] - q[0])
        mid = (a + b) / 2
        if zf - zr > 16:
            sheet.path([(mid, zr + 2), (mid, zf - 2)], stroke=INK, width=1.2)
            sheet.path([(mid - 3, zr + 7), (mid, zr + 2), (mid + 3, zr + 7)], stroke=INK, width=1.2)
            sheet.path([(mid - 3, zf - 7), (mid, zf - 2), (mid + 3, zf - 7)], stroke=INK, width=1.2)
    for m in rim:
        sheet.path([(px(m), y), (px(m), base)], stroke=color, width=1.8, cap=0)
    sheet.unclip()

    who = "Orange" if run.by_user else "Blue"
    note = f"{who} lines: rim in use. "
    if measured:
        note += (f"Dashed: rim elevation, {metres(v['rim_elevation_m'])} m. Dotted: floor elevation, {metres(v['floor_elevation_m'])} m; "
                 "both are taken over the whole rim, not on this section alone. Shaded: measured cavity. ")
    if enlarged > 1.15 or enlarged < 0.87:
        note += f"Heights are drawn {enlarged:.1f} times their true proportion. "
    else:
        note += "Same scale for heights and distances. "
    note += "The two black marks on the map show where the section runs."
    sheet.para(M, base + 4, CW, note, style(9.3, 11.9, MUTED))


def page_result(sheet, run):
    s, v = run.s, run.v
    header(sheet)
    volcano = s["volcano"]
    right = [t for t in (", ".join(filter(None, (volcano["type"], volcano["region"]))),
                         f"GVP {volcano['gvp_number']}" if volcano["gvp_number"] else
                         (f"GVP number {s['gvp_number_unknown']}, not in the list" if s["gvp_number_unknown"] else "No volcano number given")) if t]
    side_w = max(pdfmetrics.stringWidth(t, "Barlow", 10.5) for t in right)
    size = 34.5
    while size > 17 and pdfmetrics.stringWidth(run.name, "Barlow-Bold", size) > CW - side_w - 18:
        size -= 0.5
    y = 98
    sheet.text(M, y, fit(run.name, size, CW - side_w - 18, "Barlow-Bold"), size, "Barlow-Bold")
    for i, t in enumerate(reversed(right)):
        sheet.text(W - M, y - i * 14, t, 10.5, right=True)
    y = notice(sheet, run, y + 14)

    warned = not v["measurable"]
    side = 312.0 if warned else 346.0
    inside = big_map(sheet, run, M, y, side)
    legend(sheet, run, M, y + side + 12, inside)

    x, w = M + side + 18, CW - side - 18
    step = side / 4 + (2 if warned else 3)
    if v["rim_found"]:
        area, diameter = (decimal(v["area_km2"]), "km²"), (decimal(v["equivalent_diameter_km"]), "km")
    else:
        area = diameter = ("no rim", "")
    depth = (metres(v["depth_m"]), "m") if v["measurable"] else (NOT_MEASURABLE if v["rim_found"] else "no rim", "")
    volume = (decimal(v["volume_km3"]), "km³") if v["measurable"] else (NOT_MEASURABLE if v["rim_found"] else "no rim", "")
    big_value(sheet, x, y, w, "Area", *area)
    big_value(sheet, x, y + step - 9, w, "Equivalent diameter", *diameter)
    big_value(sheet, x, y + 2 * step - 18, w, "Depth", *depth,
              note=f"Rim (P90) to floor (P5). Highest to lowest point: {metres(v['depth_max_min_m'])} m" if v["measurable"] else "")
    big_value(sheet, x, y + 3 * step - 14, w, "Caldera volume", *volume,
              note="Present cavity below the rim elevation. Not a collapse or erupted volume." if v["measurable"] else "")
    y += side + 32

    # where the rim comes from, and the comparison or the elevations used
    compare = run.by_user and s["automatic"]
    tw = 236.0 if compare else 206.0
    lw = CW - tw - 24 if compare or v["measurable"] else CW
    sheet.text(M, y + 10, "Where this rim comes from", 12.8, "Barlow-Bold")
    left = y + 18
    for part in origin_text(run):
        left = sheet.para(M, left, lw, part, style(10.2, 13.4)) + 4
    tx = W - M - tw
    if compare:
        sheet.text(tx, y + 10, "Before and after the correction", 12.8, "Barlow-Bold")
        rows = list(zip(("Area", "Depth", "Volume"), cell_values(s["automatic"]), cell_values(v)))
        end = small_table(sheet, tx, y + 18, tw, [("Automatic", APP), ("Final", USER_INK)], rows, (0.66, 1.0))
    elif v["measurable"]:
        sheet.text(tx, y + 10, "Elevations used", 12.8, "Barlow-Bold")
        end = small_table(sheet, tx, y + 18, tw, [("", INK)], [
            ("Rim (P90)", f"{metres(v['rim_elevation_m'])} m"), ("Floor (P5)", f"{metres(v['floor_elevation_m'])} m")], (1.0,))
        end = sheet.para(tx, end + 5, tw, "Compare the rim with the relief before using the values: only the user can tell whether it is the right one.",
                         style(9.3, 11.8, MUTED))
    else:
        end = y
    y = max(left, end) + 12
    if s["section"]:
        section(sheet, run, y, FOOT - 6)
    footer(sheet, run, 1)
    sheet.c.showPage()


# ---------------------------------------------------------------- page 2
def detector_glyph(sheet, x, y, key, k=0.8):
    def p(points):
        return [(x + a * k, y + b * k) for a, b in points]
    if key == "filling":
        sheet.path(p([(18.5, 7), (22, 20), (34, 20), (37.5, 7)]), fill=APP, close=True)
    body = p([(2, 30), (18, 5), (22, 20), (34, 20), (38, 5), (54, 30)])
    sheet.path(body, fill=GROUND, stroke=INK, width=1.1, close=True)
    if key == "slope":
        for line in ([(17, 4), (21.6, 21)], [(39, 4), (34.4, 21)]):
            sheet.path(p(line), stroke=APP, width=2.7)
    elif key in ("contour", "adaptive"):
        sheet.path(p([(1, 10), (55, 10)]), stroke=APP, width=2.3, cap=0)


HOW = {
    "slope": "Looks for the wall of the caldera: the steepest cells near the summit, joined into one region.",
    "contour": "Takes the contour at 80% of the highest elevation of the DEM. Among several, the one closest to the GVP location.",
    "filling": "Fills the closed depressions of the DEM. The one that contains the GVP location must pass tests on depth, area and shape.",
    "filling-shield": "Fills the closed depressions of the DEM. The one that contains the GVP location, or the largest one near it, must be wide and deep enough.",
    "adaptive": "Scans the contours between 80% and 96% of the highest elevation and takes a compact one near the GVP location.",
}
ORDER = {"shield": ("slope", "filling", "adaptive"), "island": ("slope",), "continental": ("contour", "filling")}


def heading(sheet, y, text):
    sheet.text(M, y + 11, text, 13.5, "Barlow-Bold")
    return y + 19


def table_head(sheet, y, cells):
    for x, label, color, right in cells:
        sheet.text(x, y + 8, label, 9.3, "Barlow-Bold", color, right=right)
    sheet.rule(y + 13)
    return y + 13


def page_method(sheet, run, k=1.0):
    """k reduces the text a little when a run has more to say. Returns the
    bottom of the text; the caller closes the page."""
    s, v = run.s, run.v
    det = s["detection"]
    small, note = style(9.4 * k, 11.9 * k), style(9.4 * k, 11.9 * k, MUTED)
    sheet.text(M, 52, "How it was measured", 25, "Barlow-Bold")
    y = sheet.para(M, 62, CW, "The app proposes a rim on the DEM. The user checks it on the relief and corrects it where it is wrong. "
                   "Every rim, automatic or not, is measured with the same definitions.", style(10.8, 14.4)) + 10

    y = heading(sheet, y, "The search for the rim")
    if det:
        kind = s["volcano"]["type"]
        source = f"the GVP type, {escape(kind)}, selects the detectors" if det["from_gvp_type"] and kind else \
            "no type of volcano with settings of its own was available, so the general settings were used"
        y = sheet.para(M, y, CW, f"In this run {source}. "
                       "Tests on the DEM decide whether an outline is accepted or the next detector is tried.", small) + 5
        x1, x2 = M + 56, M + 306
        y = table_head(sheet, y, [(x1, "Detector", INK, False), (x2, "In this run", INK, False)])
        done = {t["detector"]: t for t in det["steps"]}
        order = [k for k in ORDER.get(det["preset"], tuple(done))]
        order += [k for k in done if k not in order]
        for key in order:
            t = done.get(key)
            how = HOW["filling-shield" if key == "filling" and det["preset"] == "shield" else key]
            detector_glyph(sheet, M, y + 7, key)
            a = sheet.para(x1, y + 5, x2 - x1 - 18, f'<font name="Barlow-Bold" size="10.2">{run_summary.NAMES[key]}</font><br/>{how}', small)
            if t:
                color = "#00583F" if t["verdict"] == "accepted" else "#17212B"
                b = sheet.para(x2, y + 5, W - M - x2, f'<font name="Barlow-Bold" color="{color}">{TYPE_LABEL[t["verdict"]]}</font> {escape(t["text"])}', small)
            else:
                b = sheet.para(x2, y + 5, W - M - x2, "Not needed." if any(q["verdict"] == "accepted" for q in det["steps"]) else "Not tried.", note)
            y = max(a, b, y + 36) + 6
            sheet.rule(y, color=LINE, width=0.75)
        y = sheet.para(M, y + 5, CW, escape(det["outcome"]) + (" The user then supplied the final rim." if run.by_user else ""), small) + 12
    else:
        y = sheet.para(M, y, CW, "This run was corrected with an earlier version, which did not keep the automatic result.", small) + 12

    y = heading(sheet, y, "Values and definitions")
    auto = s["automatic"] if run.by_user else None
    xd, x_auto, x_now = M + 116, W - M - 74, W - M
    cells = [(M, "Quantity", INK, False), (xd, "Definition", INK, False),
             (x_now, "Final rim" if run.by_user else "Automatic rim", USER_INK if run.by_user else APP, True)]
    if auto:
        cells.append((x_auto, "Automatic", APP, True))
    y = table_head(sheet, y, cells)

    def show(values, key, unit, form, need):
        if values is None:
            return ""
        if not values["rim_found"]:
            return "no rim"
        if need and not values["measurable"]:
            return "n.m."
        q = values.get(key)
        return f"{form(q)} {unit}" if q is not None else "—"

    rows = [
        ("Area", "Area of the rim polygon on the projected grid.", "area_km2", "km²", decimal, False),
        ("Equivalent diameter", "Diameter of the circle with the same area.", "equivalent_diameter_km", "km", decimal, False),
        ("Rim elevation", "90th percentile of the elevations in a ring three cells wide, just outside the rim.", "rim_elevation_m", "m", metres, True),
        ("Floor elevation", "5th percentile of the elevations inside the rim.", "floor_elevation_m", "m", metres, True),
        ("Depth", "Rim elevation minus floor elevation. The one to compare volcanoes measured with MorphoVolc.", "depth_m", "m", metres, True),
        ("Maximum depth", "Highest cell of the ring minus lowest cell inside the rim. The one to compare with published depths, "
         "which often use these two points.", "depth_max_min_m", "m", metres, True),
        ("Caldera volume", "Space between the ground and the horizontal plane at the rim elevation, inside the rim.", "volume_km3", "km³", decimal, True),
    ]
    if v.get("volume_to_spill_km3") or (auto or {}).get("volume_to_spill_km3"):
        rows.append(("Volume to the outlet", "Space of the filled depression, up to its lowest outlet: what it could hold before it overflows.",
                     "volume_to_spill_km3", "km³", decimal, True))
    limit = (x_auto - 58 if auto else x_now - 74) - xd
    for title, text, key, unit, form, need in rows:
        end = sheet.para(xd, y + 3.5, limit, text, small)
        sheet.text(M, y + 13, title, 9.8, "Barlow-Bold")
        value = show(v, key, unit, form, need)
        sheet.text(x_now, y + 13, value, 10.2, "Barlow-Bold" if value not in ("n.m.", "no rim", "—") else "Barlow", right=True)
        if auto:
            sheet.text(x_auto, y + 13, show(auto, key, unit, form, need), 10.2, color=MUTED, right=True)
        y = end + 4.5
        sheet.rule(y, color=LINE, width=0.75)
    if not v["measurable"] and v["rim_found"] or (auto and auto["rim_found"] and not auto["measurable"]):
        y = sheet.para(M, y + 4, CW, "n.m.: not measurable, because the rim encloses no depression below its own elevation.", note)
    e = s["edifice"]
    if e["reliable"]:
        whole = (f'<font name="Barlow-Bold">The whole volcano.</font> Base area {decimal(e["base_area_km2"])} km², height {metres(e["height_m"])} m, '
                 f'volume about {decimal(e["volume_km3"])} km³. A first-order estimate: a truncated cone between the base and the rim, with the height '
                 "taken from the 5th to the 99th percentile of the elevations inside the base.")
    else:
        whole = ('<font name="Barlow-Bold">The whole volcano.</font> Not given: no closed base was found in this DEM.')
    y = sheet.para(M, y + 5, CW, whole, small) + 12

    y = heading(sheet, y, "Before using these values")
    cell = s["dem"]["cell_m"]
    points = [
        "The volume is the present cavity. It leaves out what fills the caldera, such as lavas, domes, sediments or water, and it is neither a "
        "collapse nor an erupted volume. Where the caldera is open, the plane lies above the breach, so the volume is not one it could hold.",
        "The rim is an interpretation, and it weighs on the volume more than on the area. State how it was obtained, and which volume is given.",
    ]
    if 20 <= round(cell, 1) <= 31:
        points.append(f"The search was tuned on grids of 20–31 m and on 23 volcanoes. This DEM ({cell:g} m) is within that range; on other volcanoes the search is untested.")
    else:
        points.append(f"The search was tuned on grids of 20–31 m. This DEM ({cell:g} m) is outside that range, where the automatic rim is untested. "
                      "A rim supplied by the user can still be measured.")
    across = (v.get("equivalent_diameter_km") or 0) * 1000 / cell
    if 0 < across < 20:
        points.append(f"This rim is only {across:.0f} cells across, close to the limit of what the DEM can resolve.")
    points.append("A DEM shows the ground at the time it was acquired. Compare that date with the eruptive history. In surface models such as "
                  "Copernicus GLO-30, vegetation and ice are part of the elevations and lakes are flat.")
    for p in points:
        sheet.path([(M, y + 7.2), (M + 5, y + 7.2)], stroke=INK, width=1.3, cap=0)
        y = sheet.para(M + 13, y, CW - 13, p, small) + 3.5

    y = heading(sheet, y + 8, "How to cite")
    y = sheet.para(M, y, CW, "Solinas, M., Gentili, C., Musacchio, M., Silvestri, M., Buongiorno, M.F., Falcone, S., 2026. MorphoVolc: an open-source "
               "workflow for DEM-based morphometry and volume estimation of volcanic edifices. Applied Computing and Geosciences 31, 100399. "
               '<link href="https://doi.org/10.1016/j.acags.2026.100399" color="#005A8E">https://doi.org/10.1016/j.acags.2026.100399</link><br/>'
               "The article describes the first version. Give also the version used, whose method is summarized on this page: "
               f'MorphoVolc 2.0, version {APP_VERSION}, <link href="{SOURCE}" color="#005A8E">{SOURCE.replace("https://", "")}</link>', small)
    footer(sheet, run, 2)
    return y


# ---------------------------------------------------------------- page 3
def local_std(z):
    """Standard deviation in 3 x 3 cells."""
    from scipy.ndimage import uniform_filter
    q = z - z.mean()
    return np.sqrt(np.clip(uniform_filter(q * q, 3) - uniform_filter(q, 3) ** 2, 0, None))


def terrain(run):
    from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter, label
    z = run.dem
    if not run.valid.all():
        idx = distance_transform_edt(~run.valid, return_distances=False, return_indices=True)
        z = z[tuple(idx)]
    # the reprojection sets to zero the cells outside the original tile: they
    # are drawn, but do not stretch the colours of the others
    zero, _ = label(z == 0)
    edge = np.unique(np.concatenate([zero[0], zero[-1], zero[:, 0], zero[:, -1]]))
    use = run.valid & ~binary_dilation(np.isin(zero, edge[edge > 0]), iterations=4)
    if use.sum() < 0.2 * use.size:
        use = run.valid

    def limit(a, q):
        return float(np.percentile(a[use], q))

    south, east = np.gradient(z, run.cell)
    slope = np.degrees(np.arctan(np.hypot(south, east)))
    aspect = np.degrees(np.arctan2(-east, south)) % 360
    smooth = gaussian_filter(z, 1)
    a, b = np.gradient(smooth, run.cell)
    curvature = (np.gradient(a, run.cell, axis=0) + np.gradient(b, run.cell, axis=1)) * 1000
    c = max(limit(np.abs(curvature), 98), 1e-6)
    rough = local_std(z)
    return [
        ("Elevation", "Height above sea level.", z, "terrain", limit(z, 0), limit(z, 100), "m"),
        ("Hillshade", "Light from the northwest, 45° above the horizon.", run.relief, "gray", 0, 1, ""),
        ("Slope", "Steepness of the ground.", slope, "plasma", 0, limit(slope, 99.8), "°"),
        ("Aspect", "Direction the slope faces, clockwise from north.", aspect, "twilight", 0, 360, "°"),
        ("Roughness", "Standard deviation of the elevations in 3 × 3 cells.", rough, "viridis", 0, limit(rough, 99.8), "m"),
        ("Curvature", "Blue: convex (a crest). Red: concave (a wall foot).", curvature, "RdBu_r", -c, c, "m/km²"),
    ]


def tick(v, span):
    return f"{v:.0f}" if span >= 10 else f"{v:.1f}" if span >= 1 else f"{v:.2g}"


def page_maps(sheet, run):
    sheet.text(M, 52, "Terrain maps", 25, "Barlow-Bold")
    whose = "the final rim in orange and the automatic one in dashed blue" if run.by_user else "the rim in blue"
    if run.by_user and run.auto_ring is None:
        whose = "the final rim in orange"
    text = f"The whole DEM of this run, north up, with {whose}." if run.ring is not None else "The whole DEM of this run, north up."
    top = sheet.para(M, 62, CW, text + " More maps are in the app.", style(10.8, 14.4)) + 10
    rows, cols = run.dem.shape
    gap, below = 21.0, 38.0
    cw = (CW - gap) / 2
    ch = (FOOT - 8 - top) / 3 - below
    k = min(cw / cols, ch / rows)
    mw, mh = cols * k, rows * k
    zoom = 760 / max(rows, cols)
    for i, (title, note, data, cmap, lo, hi, unit) in enumerate(terrain(run)):
        x = M if i % 2 == 0 else W - M - max(mw, 180.0)
        y = top + (i // 2) * (ch + below)
        colors = matplotlib.colormaps[cmap]
        rgb = (colors(np.clip((data - lo) / max(hi - lo, 1e-9), 0, 1))[..., :3] * 255).astype(np.uint8)
        rgb[~run.valid] = 222
        img = Image.fromarray(rgb, "RGB")
        img = img.resize((max(1, round(cols * zoom)), max(1, round(rows * zoom))), Image.NEAREST if zoom > 1 else Image.BOX)
        sheet.image(img, x, y, mw, mh, 88)
        sheet.clip(x, y, mw, mh)
        draw_rims(sheet, run, lambda c, r: (x + c * k, y + r * k), 0.42)
        sheet.unclip()
        if i == 0:
            scale_bar(sheet, x + 6, y + mh - 6, k / run.cell, mw * 0.3)
        # colour bar, beside the map when there is room, below it otherwise
        base = y + mh + 12
        n = sheet.text(x, base, title, 10.6, "Barlow-Bold")
        if unit:
            bar = 66.0
            bx = x + mw - bar if mw > 200 else x + max(n + 60, mw - bar)
            strip = Image.fromarray((colors(np.linspace(0, 1, 128))[None, :, :3] * 255).astype(np.uint8), "RGB").resize((128, 8))
            right = f"{tick(hi, hi - lo)} {unit}" if unit != "°" else f"{tick(hi, hi - lo)}°"
            rw = pdfmetrics.stringWidth(right, "Barlow", 8.8)
            bx = max(bx - rw - 4, x + n + 34)
            sheet.image(strip, bx, base - 7, bar, 7, 95)
            sheet.text(bx - 4, base, tick(lo, hi - lo), 8.8, color=MUTED, right=True)
            sheet.text(bx + bar + 4, base, right, 8.8, color=MUTED)
        sheet.para(x, base + 3, max(mw, 180.0), note, style(8.9, 11, MUTED))
    footer(sheet, run, 3)
    sheet.c.showPage()


# ---------------------------------------------------------------- file
def build(folder):
    folder = Path(folder)
    run = Run(folder)
    register_fonts()
    out, tmp = folder / "report.pdf", folder / f"report.{os.getpid()}.tmp"
    sheet = Sheet(tmp)
    sheet.c.setTitle(f"{run.name}: caldera measurement, MorphoVolc 2.0")
    sheet.c.setAuthor("MorphoVolc 2.0, INGV")
    sheet.c.setSubject(f"Run {run.s['process_id']}")
    page_result(sheet, run)
    k = next((q for q in (1.0, 0.96, 0.92, 0.88) if page_method(Sheet(io.BytesIO()), run, q) < FOOT - 8), 0.84)
    page_method(sheet, run, k)
    sheet.c.showPage()
    page_maps(sheet, run)
    sheet.c.save()
    os.replace(tmp, out)
    return out


def main():
    if len(sys.argv) < 2:
        print("usage: build_pdf_report.py <processId>", file=sys.stderr)
        return 2
    outputs = Path(os.environ.get("OUTPUTS_DIR") or Path(__file__).resolve().parent.parent / "outputs")
    try:
        print(build(outputs / sys.argv[1]))
    except (FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
