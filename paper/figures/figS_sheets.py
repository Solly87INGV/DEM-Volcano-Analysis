"""Figs. S1-S24 - per-volcano sheets of the Supplementary material (Section S2).
(a) whole working tile: hillshade, edifice base recomputed with the frozen engine, automatic rim
of release v0.5.2, reference rim where it is not the automatic one, GVP location, extent of (b);
(b) detail around the reference rim (around the automatic rim for out-of-domain cases)."""
import os, math
import numpy as np
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import common, style, layout
from common import load_dem, hillshade, rim_rc, extent_km, crop_window, set_window_km, rc_to_km

ROLE = {  # legend label, colour key, line style
    'ref_auto': ('automatic rim (reference)', 'automatic', '-'),
    'auto_not_used': ('automatic rim (not used)', 'automatic', (0, (3, 1.5))),
    'auto_out': ('automatic rim (out of domain, not used)', 'automatic', (0, (3, 1.5))),
    'crit': ('criterion-based rim (reference)', 'criterion', '-'),
    'pub': ('published rim (reference)', 'criterion', '-'),
    'traced': ('rim traced by the operator (reference)', 'criterion', '-'),
}


def base_contour(cfg, run, dem, t):
    m = common.vu
    import json
    metrics = json.load(open(cfg.run_file(run, 'metrics_*.json')))
    profile = metrics['meta']['preset_selection']['base_preset']
    cache = cfg.path('out_dir') / '_cache' / f'base_{run}.npy'      # select_base_contour is slow on large tiles
    if cache.exists():
        c = np.load(cache)
    else:
        c, dbg = m.select_base_contour(dem, t, nodata=None, base_profile=profile)
        cache.parent.mkdir(parents=True, exist_ok=True); np.save(cache, c)
    a_rec = m.calculate_area(c, t) / 1e6
    a_run = None
    for k in ('A_base_m2',):
        def find(o):
            if isinstance(o, dict):
                for kk, v in o.items():
                    if kk == k:
                        return v
                    r = find(v)
                    if r is not None:
                        return r
        a_run = find(metrics)
    return c, round(a_rec, 3), round((a_run or 0) / 1e6, 3)


def draw_line(ax, contour, t, role, lw=1.0):
    lab, ck, ls = ROLE[role]
    x, y = rc_to_km(contour, t)
    ax.plot(np.r_[x, x[0]], np.r_[y, y[0]], color=style.C[ck], lw=lw, ls=ls, gid='rim')


def scalebar_below(ax, L, fontsize=6.0, lw=2.0):
    """Scale bar outside the panel, under its lower-left corner (used when no corner is free).
    Drawn in figure coordinates, so that it belongs to the figure and not to the panel."""
    fig = ax.figure
    pos = ax.get_position()
    x0, x1 = ax.get_xlim()
    frac = L / abs(x1 - x0) * pos.width
    y = pos.y0 - 0.035
    fig.add_artist(plt.Line2D([pos.x0, pos.x0 + frac], [y, y], transform=fig.transFigure, color='black', lw=lw,
                              solid_capstyle='butt', gid='scalebar'))
    lab = f'{L:g} km' if L >= 1 else f'{L * 1000:g} m'
    fig.text(pos.x0 + frac + 0.006, y, lab, ha='left', va='center', fontsize=fontsize)


def sheet(cfg, fc, no, title, run, gvp, rims):
    dem, t, crs = load_dem(cfg.dem(run))
    hs = hillshade(dem, t, **cfg['style']['hillshade'])
    base, a_rec, a_run = base_contour(cfg, run, dem, t)
    cons = []
    for ref, role in rims:
        c = rim_rc(cfg.rim(run if ref == 'auto' else ref), t, crs, dem.shape)
        cons.append((c, role))
    check = {'base area recomputed / run (km2)': (a_rec, a_run)}
    for c, role in cons:
        check[f'{role} area (km2)'] = round(common.vu.calculate_area(c, t) / 1e6, 3)

    focus = [c for c, role in cons if role in ('ref_auto', 'crit', 'pub', 'traced')] or [c for c, _ in cons]
    if no == 4:   # Ambrym: detail on the outer caldera, which contains the inner depression
        focus = [c for c, role in cons if role == 'crit']
    win = crop_window(focus, dem.shape, margin=0.6, min_half_px=25)
    h, w = dem.shape
    # a detail panel is drawn only when it is a real enlargement (window side < 70% of the tile side)
    two = max((win[1] - win[0]) / h, (win[3] - win[2]) / w) < 0.7
    fig = plt.figure(figsize=style.figsize(fc))
    if two:
        gs = fig.add_gridspec(1, 2, wspace=0.12, left=0.03, right=0.99, top=0.93, bottom=0.20)
        panels = ((fig.add_subplot(gs[0]), True), (fig.add_subplot(gs[1]), False))
    else:
        gs = fig.add_gridspec(1, 1, left=0.25, right=0.75, top=0.93, bottom=0.20)
        panels = ((fig.add_subplot(gs[0]), True),)
    check['detail panel'] = bool(two)
    seed_in = None
    for ax, full in panels:
        ax.imshow(hs, cmap='gray', extent=extent_km(t, dem.shape), vmin=0, vmax=1, interpolation='bilinear')
        step = max(1, math.ceil(len(base) / 600))      # drawing only: <= ~600 vertices, invisible at this scale
        bx, by = rc_to_km(base[::step], t)
        ax.plot(np.r_[bx, bx[0]], np.r_[by, by[0]], color='0.15', lw=0.7, ls=(0, (1, 1.2)), gid='data')
        for c, role in cons:
            draw_line(ax, c, t, role, lw=0.9 if full else 1.2)
        sr, sc = common.lonlat_to_rc(common.gvp_record(cfg, gvp)['longitude'], common.gvp_record(cfg, gvp)['latitude'], t, crs)
        seed_in = (0 <= sr <= h - 1) and (0 <= sc <= w - 1)
        if seed_in:
            ax.plot(sc * abs(t.a) / 1000, sr * abs(t.e) / 1000, marker='+', ms=6 if full else 7, mew=1.2, color=style.C['yellow'],
                    gid='seed', path_effects=[pe.withStroke(linewidth=2.6, foreground='black')])
        ax.set_xticks([]); ax.set_yticks([])
        if full:
            ax.set_xlim(0, w * abs(t.a) / 1000); ax.set_ylim(h * abs(t.e) / 1000, 0)
            px = abs(t.a) / 1000
            if two:
                ax.add_patch(Rectangle((win[2] * px, win[0] * px), (win[3] - win[2]) * px, (win[1] - win[0]) * px,
                                       fill=False, ec='black', lw=0.8, gid='zoombox'))
            ax.set_title(f'working tile, {w * abs(t.a) / 1000:.1f} × {h * abs(t.e) / 1000:.1f} km', fontsize=7, pad=2)
            span = w * abs(t.a) / 1000
        else:
            set_window_km(ax, win, t)
            ax.set_title('detail', fontsize=7, pad=2)
            span = (win[3] - win[2]) * abs(t.a) / 1000
        ax.set_aspect('equal')
        if two:
            layout.panel_letter(ax, 'a' if full else 'b')
        L = style.nice_length(span)
        r = layout._renderer(fig); markers, P0, P1, _ = layout.obstacles(ax, r)
        if not any(layout._try_scalebar(ax, r, l, 6.0, 2.0, 0.05, 6, markers, P0, P1) for l in (L, L / 2)):
            scalebar_below(ax, L)          # no free corner: below the panel rather than a bar shorter than L/2
            check[f'scale bar of ({"a" if full else "b"}) placed below the panel'] = True
    check['GVP location inside the tile'] = bool(seed_in)
    roles = []
    for _, role in cons:
        if role not in roles:
            roles.append(role)
    hd = [plt.Line2D([], [], color='0.15', lw=0.7, ls=(0, (1, 1.2)), label='edifice base')]
    hd += [plt.Line2D([], [], color=style.C[ROLE[r][1]], lw=1.2, ls=ROLE[r][2], label=ROLE[r][0]) for r in roles]
    if seed_in:
        hd.append(plt.Line2D([], [], ls='none', marker='+', ms=6, mew=1.2, color=style.C['yellow'], label='GVP location',
                             path_effects=[pe.withStroke(linewidth=2.6, foreground='black')]))
    if two:
        hd.append(plt.Line2D([], [], color='black', lw=0.8, label='extent of (b)'))
    fig.legend(handles=hd, loc='lower center', bbox_to_anchor=(0.5, 0.0), ncol=3, frameon=False, fontsize=6.5)
    issues = layout.check_figure(fig, f'S{no}')
    style.save(fig, cfg.path('out_dir'), f'Figure_S{no}')
    return check, issues


def main(cfg):
    fc = cfg['figures']['figS_sheets']
    checks, issues = {}, []
    only = {int(x) for x in os.environ.get('SHEETS', '').split(',') if x.strip()}
    for no, title, run, gvp, rims in fc['sheets']:
        if only and no not in only:
            continue
        c, i = sheet(cfg, fc, no, title, run, gvp, rims)
        checks[f'S{no} {title}'] = c
        issues += [f'S{no}: {x}' for x in i]
    return checks, issues


if __name__ == '__main__':
    cfg = common.cli_config()
    c, i = main(cfg)
    for k, v in c.items():
        print(k, v)
    print('layout conflicts:', len(i))
    for x in i:
        print('  -', x)
