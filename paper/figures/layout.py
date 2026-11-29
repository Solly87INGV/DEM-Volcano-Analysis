"""Automatic placement of labels, legends and scale bars, and a geometric layout check.

The check computes the display-space boxes of every text and legend and reports any
overlap with other texts, marker symbols, data lines, panel borders and legends.
Artists whose gid is in IGNORE (hillshade, coastlines, grid) are background and are
not obstacles. Figures are accepted only with zero reports."""
import numpy as np
import matplotlib as mpl
import matplotlib.text as mtext
from matplotlib.transforms import Bbox

IGNORE = {'background'}
TOL = 0.5   # px


# ------------------------------------------------------------------ geometry
def _renderer(fig):
    fig.canvas.draw()
    return fig.canvas.get_renderer()


def _shrink(bb, d=TOL):
    return Bbox([[bb.x0 + d, bb.y0 + d], [bb.x1 - d, bb.y1 - d]])


def _bb_overlap(a, b):
    return a.x0 < b.x1 and b.x0 < a.x1 and a.y0 < b.y1 and b.y0 < a.y1


def seg_hits_box(P0, P1, bb):
    """Vectorised Liang-Barsky: which segments P0->P1 (n x 2, display) intersect bbox."""
    if len(P0) == 0:
        return np.zeros(0, bool)
    dx = P1[:, 0] - P0[:, 0]; dy = P1[:, 1] - P0[:, 1]
    t0 = np.zeros(len(P0)); t1 = np.ones(len(P0)); ok = np.ones(len(P0), bool)
    for p, q in ((-dx, P0[:, 0] - bb.x0), (dx, bb.x1 - P0[:, 0]), (-dy, P0[:, 1] - bb.y0), (dy, bb.y1 - P0[:, 1])):
        par = np.abs(p) < 1e-12
        ok &= ~(par & (q < 0))
        with np.errstate(divide='ignore', invalid='ignore'):
            r = np.where(par, 0.0, q / np.where(par, 1.0, p))
        neg = (p < 0) & ~par; pos = (p > 0) & ~par
        t0 = np.where(neg, np.maximum(t0, r), t0)
        t1 = np.where(pos, np.minimum(t1, r), t1)
    return ok & (t0 <= t1)


def _text_bbox(t, r):
    if hasattr(t, 'update_positions'):      # annotations: refresh the text position first
        t.update_positions(r)
    return mtext.Text.get_window_extent(t, r)


# ------------------------------------------------------------------ obstacles
def axes_tree(fig):
    out = []
    def rec(ax):
        out.append(ax)
        for c in getattr(ax, 'child_axes', []):
            rec(c)
    for ax in fig.axes:
        if ax not in out:
            rec(ax)
    return out


def clip_segments(P0, P1, bb):
    """Clip segments to a box (Liang-Barsky); returns the visible parts."""
    if len(P0) == 0:
        return P0, P1, np.zeros(0, bool)
    d = P1 - P0
    t0 = np.zeros(len(P0)); t1 = np.ones(len(P0)); ok = np.ones(len(P0), bool)
    for p, q in ((-d[:, 0], P0[:, 0] - bb.x0), (d[:, 0], bb.x1 - P0[:, 0]), (-d[:, 1], P0[:, 1] - bb.y0), (d[:, 1], bb.y1 - P0[:, 1])):
        par = np.abs(p) < 1e-12
        ok &= ~(par & (q < 0))
        with np.errstate(divide='ignore', invalid='ignore'):
            rr = np.where(par, 0.0, q / np.where(par, 1.0, p))
        t0 = np.where((p < 0) & ~par, np.maximum(t0, rr), t0)
        t1 = np.where((p > 0) & ~par, np.minimum(t1, rr), t1)
    ok &= t0 <= t1
    return P0 + d * t0[:, None], P0 + d * t1[:, None], ok


def obstacles(ax, r, include_children=True):
    """Marker boxes and line segments (display coords) of the data artists of ax, clipped to the axes."""
    markers, P0, P1, tags = [], [], [], []
    for ln in ax.lines:
        if not ln.get_visible() or ln.get_gid() in IGNORE:
            continue
        xy = ln.get_transform().transform(np.asarray(ln.get_xydata(), float))
        xy = xy[np.all(np.isfinite(xy), axis=1)]
        mk = ln.get_marker()
        if mk not in (None, 'None', '', ' ') and len(xy):
            s = (ln.get_markersize() + ln.get_markeredgewidth()) * r.points_to_pixels(1.0) / 2
            for x, y in xy:
                markers.append(Bbox([[x - s, y - s], [x + s, y + s]]))
        ls = ln.get_linestyle()
        if ls not in ('None', '', ' ') and len(xy) > 1:
            P0.append(xy[:-1]); P1.append(xy[1:]); tags += [ln.get_gid() or 'line'] * (len(xy) - 1)
    for col in ax.collections:
        if not col.get_visible() or col.get_gid() in IGNORE:
            continue
        if isinstance(col, mpl.collections.LineCollection):
            tr = col.get_transform()
            for seg in col.get_segments():
                s = tr.transform(np.asarray(seg, float))
                P0.append(s[:-1]); P1.append(s[1:]); tags += ['errorbar'] * (len(s) - 1)
    for p in ax.patches:
        if p.get_gid() in ('frame', 'zoombox', 'arrow'):
            for v in p.get_path().to_polygons(p.get_transform(), closed_only=False):
                if len(v) > 1:
                    P0.append(v[:-1]); P1.append(v[1:]); tags += [p.get_gid()] * (len(v) - 1)
    P0 = np.vstack(P0) if P0 else np.zeros((0, 2)); P1 = np.vstack(P1) if P1 else np.zeros((0, 2))
    tags = np.array(tags)
    axbb = ax.get_window_extent(r)
    if ax.axison or ax.get_gid() != 'free':
        A, B, ok = clip_segments(P0, P1, axbb)
        P0, P1, tags = A[ok], B[ok], tags[ok] if len(tags) else tags
        markers = [m for m in markers if _bb_overlap(m, axbb)]
    return markers, P0, P1, tags


def box_conflicts(bb, markers, P0, P1, others):
    bb = _shrink(bb)
    n = sum(_bb_overlap(bb, m) for m in markers)
    n += int(seg_hits_box(P0, P1, bb).sum())
    n += sum(_bb_overlap(bb, o) for o in others)
    return n


# ------------------------------------------------------------------ placement
def place_labels(ax, specs, fontsize=5.8, extra_boxes=(), keep_inside=True, leader_min_pt=9, color='black',
                 unambiguous=True):
    """Greedy placement. specs: list of (x, y, text). Candidates on rings around the anchor;
    the first position without conflict (markers, lines, placed labels, extra boxes, axes border)
    is kept; a leader line is drawn when the label is farther than leader_min_pt."""
    fig = ax.figure; r = _renderer(fig)
    markers, P0, P1, _ = obstacles(ax, r)
    placed = list(extra_boxes)
    placed += [_text_bbox(t, r) for t in ax.texts if t.get_visible() and t.get_text().strip()]   # labels already there
    for c in getattr(ax, 'child_axes', []):
        placed.append(c.get_window_extent(r))
    lg = ax.get_legend()
    if lg is not None:
        placed.append(lg.get_window_extent(r))
    axbb = ax.get_window_extent(r)
    out = []
    LP0, LP1 = [], []          # leader segments already drawn (display)
    radii = [4, 6, 8, 10, 13, 16, 20, 25, 30, 36, 44, 52, 62, 74, 88, 104]
    angles = np.radians([0, 180, 30, 150, -30, -150, 60, 120, -60, -120, 90, -90, 15, 165, -15, -165, 45, 135, -45, -135, 75, 105, -75, -105])
    mcent = np.array([[(m.x0 + m.x1) / 2, (m.y0 + m.y1) / 2] for m in markers]).reshape(-1, 2)

    def _dist(bb, pts):
        cx = np.clip(pts[:, 0], bb.x0, bb.x1); cy = np.clip(pts[:, 1], bb.y0, bb.y1)
        return np.hypot(pts[:, 0] - cx, pts[:, 1] - cy)

    for spec in specs:
        x, y, s = spec[:3]
        prefer = spec[3] if len(spec) > 3 else None
        phases = [angles] if prefer is None else [np.radians(prefer), angles]   # preferred directions first, at all radii
        best = None
        t = ax.annotate(s, (x, y), xytext=(0, 0), textcoords='offset points', fontsize=fontsize, color=color,
                        ha='center', va='center', annotation_clip=False)
        anc = ax.transData.transform((x, y))
        for rad, a in [(rad, a) for angs in phases for rad in radii for a in angs]:
            if True:
                dx, dy = rad * np.cos(a), rad * np.sin(a)
                ha = 'left' if np.cos(a) > 0.3 else ('right' if np.cos(a) < -0.3 else 'center')
                t.set_position((dx, dy)); t.set_ha(ha)
                bb = _text_bbox(t, r)
                inside = (bb.x0 >= axbb.x0 + 1 and bb.x1 <= axbb.x1 - 1 and bb.y0 >= axbb.y0 + 1 and bb.y1 <= axbb.y1 - 1)
                if keep_inside and not inside:
                    continue
                LA = np.array(LP0).reshape(-1, 2); LB = np.array(LP1).reshape(-1, 2)
                if box_conflicts(bb, markers, np.vstack([P0, LA]), np.vstack([P1, LB]), placed) != 0:
                    continue
                if unambiguous and len(mcent):
                    own = _dist(bb, np.array([anc]))[0]
                    others = mcent[np.hypot(mcent[:, 0] - anc[0], mcent[:, 1] - anc[1]) > 2.0]
                    dmin = _dist(bb, others).min() if len(others) else np.inf
                    if np.hypot(dx, dy) <= leader_min_pt:
                        if dmin < own + r.points_to_pixels(3):   # no leader: own symbol clearly the nearest
                            continue
                    else:                                 # leader: visible, and the label clear of other symbols
                        if own < r.points_to_pixels(8) or dmin < r.points_to_pixels(10):
                            continue
                if np.hypot(dx, dy) > leader_min_pt:      # own leader must not cross placed labels
                    cx, cy = (bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2     # arrow runs from the text centre
                    seg0 = np.array([anc]); seg1 = np.array([[cx, cy]])
                    if any(seg_hits_box(seg0, seg1, _shrink(pb, -1.0))[0] for pb in placed):
                        continue
                best = (dx, dy, ha, bb); break
            if best:
                break
        if best is None:
            t.set_position((6, 6)); t.set_ha('left'); bb = _text_bbox(t, r); best = (6, 6, 'left', bb)
        dx, dy, ha, bb = best
        if np.hypot(dx, dy) > leader_min_pt:
            t.remove()
            t = ax.annotate(s, (x, y), xytext=(dx, dy), textcoords='offset points', fontsize=fontsize, color=color,
                            ha=ha, va='center', annotation_clip=False,
                            arrowprops=dict(arrowstyle='-', lw=0.4, color='0.35', shrinkA=0, shrinkB=2))
        placed.append(bb)
        if np.hypot(dx, dy) > leader_min_pt:
            LP0.append(anc); LP1.append([(bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2])
        out.append(t)
    return out


def legend_auto(ax, handles, outside='right', inside=True, below=-0.08, **kw):
    """Inside the axes if a location is free of data and texts (and inside=True), otherwise outside."""
    fig = ax.figure
    for loc in () if not inside else ('upper left', 'upper right', 'lower right', 'lower left', 'center left', 'center right',
                'upper center', 'lower center'):
        lg = ax.legend(handles=handles, loc=loc, **kw)
        r = _renderer(fig)
        markers, P0, P1, _ = obstacles(ax, r)
        texts = [_text_bbox(t, r) for t in ax.texts if t.get_visible() and t.get_text()]
        if box_conflicts(lg.get_window_extent(r), markers, P0, P1, texts) == 0:
            return lg
        lg.remove()
    anchor = {'right': ('center left', (1.02, 0.5)), 'below': ('upper center', (0.5, below)),
              'above': ('lower center', (0.5, 1.02))}[outside]
    return ax.legend(handles=handles, loc=anchor[0], bbox_to_anchor=anchor[1], **kw)


def scalebar_auto(ax, length_km, fontsize=6.0, lw=2.0, margin=0.05, clearance_px=6):
    """Scale bar in the first corner whose bar and label avoid every rim, data line and marker.
    Label above the bar, with a white halo."""
    import matplotlib.patheffects as pe
    fig = ax.figure; r = _renderer(fig)
    markers, P0, P1, tags = obstacles(ax, r)
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    for L in (length_km, length_km / 2, length_km / 4):
        res = _try_scalebar(ax, r, L, fontsize, lw, margin, clearance_px, markers, P0, P1)
        if res:
            return res
    raise RuntimeError(f'no free corner for the scale bar in {ax.get_title()!r}')


def _try_scalebar(ax, r, length_km, fontsize, lw, margin, clearance_px, markers, P0, P1):
    import matplotlib.patheffects as pe
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    lab = f'{length_km:g} km' if length_km >= 1 else f'{length_km * 1000:g} m'
    for fx, fy in ((margin, margin), (1 - margin, margin), (margin, 1 - margin - 0.08), (1 - margin, 1 - margin - 0.08)):
        xa = x0 + fx * (x1 - x0) - (length_km if fx > 0.5 else 0)
        ya = y0 + fy * (y1 - y0)
        line, = ax.plot([xa, xa + length_km], [ya, ya], color='black', lw=lw, solid_capstyle='butt', gid='scalebar',
                        path_effects=[pe.withStroke(linewidth=lw + 1.6, foreground='white')])
        txt = ax.annotate(lab, (xa + length_km / 2, ya), xytext=(0, 2.5), textcoords='offset points', ha='center',
                          va='bottom', fontsize=fontsize, path_effects=[pe.withStroke(linewidth=2.2, foreground='white')])
        bb = Bbox.union([line.get_window_extent(r), _text_bbox(txt, r)])
        bb = Bbox([[bb.x0 - clearance_px, bb.y0 - clearance_px], [bb.x1 + clearance_px, bb.y1 + clearance_px]])
        axbb = ax.get_window_extent(r)
        inside = (bb.x0 >= axbb.x0 - clearance_px and bb.x1 <= axbb.x1 + clearance_px
                  and bb.y0 >= axbb.y0 - clearance_px and bb.y1 <= axbb.y1 + clearance_px)
        if inside and box_conflicts(bb, markers, P0, P1, []) == 0:
            return line, txt
        line.remove(); txt.remove()
    return None


def panel_letter(ax, s, fontsize=8):
    """Panel letter outside the axes, top-left, never over the data."""
    return ax.annotate(s, (0, 1), xycoords='axes fraction', xytext=(-2, 3), textcoords='offset points',
                       ha='right', va='bottom', fontsize=fontsize, fontweight='bold', gid='panel_letter')


# ------------------------------------------------------------------ check
def check_figure(fig, name=''):
    """Return a list of human-readable conflicts (empty list = layout accepted)."""
    r = _renderer(fig)
    issues = []
    figbb = fig.bbox
    axes = axes_tree(fig)
    items = []   # (label, bbox, owner_ax, kind)
    for ax in axes:
        for t in ax.texts:
            if t.get_visible() and t.get_text().strip():
                items.append((f'text "{t.get_text()}"', _text_bbox(t, r), ax, 'text', t))
        axb = ax.get_window_extent(r)
        ticks = [t for t in ax.get_xticklabels() if axb.x0 - 2 <= (_text_bbox(t, r).x0 + _text_bbox(t, r).x1) / 2 <= axb.x1 + 2]
        ticks += [t for t in ax.get_yticklabels() if axb.y0 - 2 <= (_text_bbox(t, r).y0 + _text_bbox(t, r).y1) / 2 <= axb.y1 + 2]
        for t in [ax.title, ax.xaxis.label, ax.yaxis.label] + ticks:     # tick labels inside the view only
            if t.get_visible() and t.get_text().strip():
                items.append((f'axis text "{t.get_text()}"', _text_bbox(t, r), ax, 'axistext', t))
        lg = ax.get_legend()
        if lg is not None:
            items.append(('legend', lg.get_window_extent(r), ax, 'legend', lg))
    for t in fig.texts:
        if t.get_visible() and t.get_text().strip():
            items.append((f'figure text "{t.get_text()}"', _text_bbox(t, r), None, 'text', t))
    for lg in fig.legends:
        items.append(('figure legend', lg.get_window_extent(r), None, 'legend', lg))
    # 1 text/legend vs text/legend
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if _bb_overlap(_shrink(a[1]), _shrink(b[1])):
                issues.append(f'{a[0]} overlaps {b[0]}')
    # 2 texts and legends vs markers and data lines of every axes
    obs = {ax: obstacles(ax, r) for ax in axes}
    for lab, bb, owner, kind, art in items:
        if kind == 'axistext':
            continue
        own_arrow = getattr(art, 'arrow_patch', None)
        for ax, (markers, P0, P1, tags) in obs.items():
            sb = _shrink(bb)
            for m in markers:
                if _bb_overlap(sb, m):
                    issues.append(f'{lab} covers a symbol'); break
            hit = seg_hits_box(P0, P1, sb)
            if hit.any():
                issues.append(f'{lab} crosses line(s) {sorted(set(map(str, tags[hit])))}')
        # 3 inside its panel (texts placed in a panel) / inside the figure
        if kind == 'text' and owner is not None and art.get_gid() != 'panel_letter' and not getattr(art, '_outside_ok', False):
            axbb = owner.get_window_extent(r)
            if bb.x0 < axbb.x0 - TOL or bb.x1 > axbb.x1 + TOL or bb.y0 < axbb.y0 - TOL or bb.y1 > axbb.y1 + TOL:
                issues.append(f'{lab} extends beyond its panel border')
        if bb.x0 < figbb.x0 - 1 or bb.x1 > figbb.x1 + 1 or bb.y0 < figbb.y0 - 1 or bb.y1 > figbb.y1 + 1:
            issues.append(f'{lab} extends beyond the figure')
    # 4 leader lines vs other texts
    for lab, bb, owner, kind, art in items:
        ap = getattr(art, 'arrow_patch', None)
        if ap is None:
            continue
        for v in ap.get_path().to_polygons(ap.get_transform(), closed_only=False):
            for lab2, bb2, _, kind2, art2 in items:
                if art2 is art or kind2 == 'axistext':
                    continue
                if len(v) > 1 and seg_hits_box(v[:-1], v[1:], _shrink(bb2, 1.0)).any():
                    issues.append(f'leader of {lab} crosses {lab2}')
    # 5 scale bars vs rims and data
    for ax in axes:
        markers, P0, P1, tags = obs[ax]
        for ln in ax.lines:
            if ln.get_gid() == 'scalebar':
                bb = ln.get_window_extent(r)
                sel = tags != 'scalebar'
                if seg_hits_box(P0[sel], P1[sel], Bbox([[bb.x0 - 2, bb.y0 - 2], [bb.x1 + 2, bb.y1 + 2]])).any():
                    issues.append(f'scale bar in "{ax.get_title()}" touches a rim or data line')
    return sorted(set(issues))
