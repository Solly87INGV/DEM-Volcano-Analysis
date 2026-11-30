"""Fig. 4 - six representative cases and location map of the benchmark volcanoes.
Map symbols sit on the GVP coordinates; only the numbers move (leader lines when far).
Four clusters are shown enlarged in insets."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import common, style, layout
from common import load_dem, hillshade, rim_rc, extent_km, crop_window, set_window_km


def coastlines(ax, cfg):
    d = np.load(cfg.path('coastlines')); xy, lens = d['xy'], d['lens']; i0 = 0
    for n in lens:
        seg = xy[i0:i0 + n]; i0 += n
        ax.plot(seg[:, 0], seg[:, 1], color='0.6', lw=0.35, gid='background')


def symbol(kind, C):
    return {'auto': dict(marker='o', mfc=C['automatic'], mec='white', ms=5.0, mew=0.5),
            'crit': dict(marker='s', mfc=C['criterion'], mec='white', ms=4.6, mew=0.5),
            'out': dict(marker='X', mfc='black', mec='white', ms=5.0, mew=0.5),
            'outside_set': dict(marker='o', mfc='white', mec='black', ms=4.6, mew=0.8)}[kind]


def main(cfg):
    fc = cfg['figures']['fig4_cases']; C = style.C
    fig = plt.figure(figsize=style.figsize(fc))
    gs = fig.add_gridspec(3, 3, height_ratios=[1, 1, 0.95], hspace=0.28, wspace=0.10)
    check = {}
    for i, p in enumerate(fc['panels']):
        ax = fig.add_subplot(gs[i // 3, i % 3])
        dem, t, crs = load_dem(cfg.dem(p['dem']))
        ax.imshow(hillshade(dem, t, **cfg['style']['hillshade']), cmap='gray', extent=extent_km(t, dem.shape),
                  vmin=0, vmax=1, interpolation='bilinear')
        cs = []
        for ref, kind in p['rims']:
            c = rim_rc(cfg.rim(ref), t, crs, dem.shape); cs.append(c)
            common.draw_rim(ax, c, t, kind)
            check[f"{p['title']} / {ref}: area km2"] = round(common.vu.calculate_area(c, t) / 1e6, 2)
        common.draw_seed(ax, cfg, p['gvp'], t, crs)
        win = crop_window(cs, dem.shape, margin=0.45)
        set_window_km(ax, win, t)
        ax.set_xticks([]); ax.set_yticks([])
        ax.set_title(p['title'], fontsize=7, pad=2)
        layout.panel_letter(ax, p['label'])
        layout.scalebar_auto(ax, style.nice_length((win[3] - win[2]) * abs(t.a) / 1000), clearance_px=8)

    # (g) location map
    axg = fig.add_subplot(gs[2, :])
    coastlines(axg, cfg)
    axg.set_xlim(-180, 180); axg.set_ylim(-60, 75); axg.set_aspect('equal')
    ticks = list(range(-180, 181, 60))
    axg.set_xticks(ticks); axg.set_yticks([-60, -30, 0, 30, 60])
    axg.set_xticklabels([f'{abs(v)}°{"W" if v < 0 else ("E" if v > 0 else "")}' for v in ticks])
    axg.set_yticklabels([f'{abs(v)}°{"S" if v < 0 else ("N" if v > 0 else "")}' for v in [-60, -30, 0, 30, 60]])
    axg.grid(color='0.88', lw=0.3)
    layout.panel_letter(axg, 'g')
    pts = []
    for name, kind, lab, cl in fc['map']:
        r = common.gvp_record(cfg, name)
        axg.plot(r['longitude'], r['latitude'], ls='none', zorder=3, gid='symbol', **symbol(kind, C))
        pts.append((name, kind, lab, cl, r['longitude'], r['latitude']))
    # insets for clusters, with a zoom box on the map
    insets = {}
    for key, (title, x0, x1, y0, y1, px0, px1, py0, py1) in fc['insets'].items():
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; hw = max(x1 - x0, 2.2) / 2; hh = max(y1 - y0, 2.2) / 2
        zb = Rectangle((cx - hw, cy - hh), 2 * hw, 2 * hh, fill=False, ec='0.2', lw=0.6, gid='zoombox')
        axg.add_patch(zb)
        ia = axg.inset_axes([px0, py0, px1 - px0, py1 - py0], transform=axg.transData)
        coastlines(ia, cfg)
        ia.set_xlim(x0, x1); ia.set_ylim(y0, y1); ia.set_aspect('equal', adjustable='datalim')
        ia.set_xticks([]); ia.set_yticks([])
        for sp in ia.spines.values():
            sp.set_linewidth(0.6)
        insets[key] = (ia, title)
    for key, (ia, title) in insets.items():
        sel = [p for p in pts if p[3] == key]
        for name, kind, lab, cl, lon, lat in sel:
            ia.plot(lon, lat, ls='none', zorder=3, gid='symbol', **symbol(kind, C))
        layout.place_labels(ia, [(lon, lat, lab) for name, kind, lab, cl, lon, lat in sel], fontsize=5.6)
        xa, xb = ia.get_xlim(); ya, yb = ia.get_ylim()
        layout.place_labels(ia, [(xa + 0.5 * (xb - xa), yb - 0.1 * (yb - ya), title)], fontsize=5.0,
                            leader_min_pt=1e9, unambiguous=False)
    main_specs = [(lon, lat, lab) for name, kind, lab, cl, lon, lat in pts if cl is None]
    layout.place_labels(axg, main_specs, fontsize=5.6)
    h = [plt.Line2D([], [], ls='none', **symbol('auto', C), label='automatic rim'),
         plt.Line2D([], [], ls='none', **symbol('crit', C), label='criterion-based, published\nor traced rim'),
         plt.Line2D([], [], ls='none', **symbol('out', C), label='out of domain'),
         plt.Line2D([], [], ls='none', **symbol('outside_set', C), label='Raung (outside the set)')]
    axg.legend(handles=h, loc='center left', bbox_to_anchor=(1.01, 0.5), fontsize=6, frameon=False)
    fig.legend(handles=[plt.Line2D([], [], color=C['automatic'], lw=1.2, label='automatic rim'),
                        plt.Line2D([], [], color=C['criterion'], lw=1.2, label='criterion-based rim'),
                        plt.Line2D([], [], ls='none', marker='+', ms=6, mew=1.2, color=C['yellow'], label='GVP location (seed)')],
               loc='lower center', ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.905), fontsize=6.5)
    issues = layout.check_figure(fig)
    style.save(fig, common.Path(cfg.path('out_dir')), fc['file'])
    return check, issues


if __name__ == '__main__':
    print(main(common.cli_config()))
