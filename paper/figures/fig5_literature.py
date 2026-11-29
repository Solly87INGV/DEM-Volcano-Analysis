"""Fig. 5 - measured versus published (a) equivalent diameter and (b) depth d_max/min."""
import math
import numpy as np
import matplotlib.pyplot as plt
import common, style, layout
from style import marker_style

def published_km(v):
    if isinstance(v, str) and v.startswith('area:'):
        a = float(v[5:]); return 2 * math.sqrt(a / math.pi)
    if isinstance(v, str) and v.startswith('ellipse:'):
        a, b = (float(u) for u in v[8:].split('x')); return math.sqrt(a * b)
    return v


def errbar(ax, x, xlo, xhi, y, color):
    ax.errorbar([x], [y], xerr=[[x - xlo], [xhi - x]], fmt='none', ecolor=color, elinewidth=1.3,
                capsize=3.0, capthick=1.2, zorder=4)


def draw_depth(ax, rows, scale=1.0, small_names=()):
    pairs = {}
    for name, meas, pub, plo, phi, kind, src in rows:
        st = marker_style(kind, 0.5 if name in small_names else scale)
        if pub is not None:
            ax.plot([pub], [meas], ls='none', zorder=3, **st); xa = pub
        else:
            xa = (plo + phi) / 2
            ax.plot([xa], [meas], ls='none', zorder=3, **st)
            errbar(ax, xa, plo, phi, meas, st['color'])
        pairs.setdefault(name, []).append((xa, meas))
    for pts in pairs.values():
        if len(pts) > 1:
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=style.C['automatic'], lw=0.5, ls=':', zorder=2,
                    gid='data')


def main(cfg):
    fc = cfg['figures']['fig5_literature']
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=style.figsize(fc))
    fig.subplots_adjust(wspace=0.32, left=0.07, right=0.97)

    # (a) equivalent diameter, log axes
    lo, hi = 0.3, 40
    labels_a = []
    ax1.plot([lo, hi], [lo, hi], color='0.35', lw=0.7, zorder=1, gid='data')
    for name, meas, pub, plo, phi, kind in fc['diameter_km']:
        st = marker_style(kind)
        pub = published_km(pub)
        if pub is not None:
            ax1.plot([pub], [meas], ls='none', zorder=3, **st); xa = pub
        elif phi is not None and name == 'Okmok':          # two published values, joined
            ax1.plot([plo, phi], [meas, meas], color=st['color'], lw=0.6, zorder=2)
            ax1.plot([plo, phi], [meas, meas], ls='none', zorder=3, **st); xa = phi
        elif phi is not None:                              # published range
            xa = math.sqrt(plo * phi); errbar(ax1, xa, plo, phi, meas, st['color'])
            ax1.plot([xa], [meas], ls='none', zorder=3, **st)
        else:                                              # lower bound
            ax1.annotate('', xy=(plo * 1.45, meas), xytext=(plo, meas),
                         arrowprops=dict(arrowstyle='->', color=st['color'], lw=0.9), zorder=2)
            ax1.plot([plo], [meas], ls='none', zorder=3, **st); xa = plo
        labels_a.append((xa if name != 'Okmok' else (plo * phi) ** 0.5, meas, name))
    ax1.set_xscale('log'); ax1.set_yscale('log'); ax1.set_xlim(lo, hi); ax1.set_ylim(lo, hi); ax1.set_aspect('equal')
    tk = [0.5, 1, 2, 5, 10, 20]
    ax1.set_xticks(tk); ax1.set_xticklabels([f'{v:g}' for v in tk]); ax1.set_yticks(tk); ax1.set_yticklabels([f'{v:g}' for v in tk])
    ax1.minorticks_off()
    ax1.set_xlabel('Published diameter (km)'); ax1.set_ylabel(r'Measured $D_{\mathrm{eq}}$ (km)')
    layout.panel_letter(ax1, 'a')

    # (b) depth, linear axes, with an inset for 80-480 m
    rows = fc['depth_m']
    ax2.plot([0, 1200], [0, 1200], color='0.35', lw=0.7, zorder=1, gid='data')
    draw_depth(ax2, rows, 0.9, small_names={'Dolomieu'})
    ax2.add_patch(plt.Rectangle((80, 80), 400, 400, fill=False, ec='0.5', lw=0.5, ls='--', gid='zoombox'))
    ax2.set_xlim(0, 1200); ax2.set_ylim(0, 1200); ax2.set_aspect('equal')
    ax2.set_xlabel('Published depth (m)'); ax2.set_ylabel(r'Measured $d_{\mathrm{max/min}}$ (m)')
    layout.panel_letter(ax2, 'b')
    axi = ax2.inset_axes([0.52, 0.04, 0.46, 0.46])
    axi.plot([0, 500], [0, 500], color='0.35', lw=0.7, zorder=1, gid='data')
    draw_depth(axi, rows, 1.0)
    axi.set_xlim(80, 480); axi.set_ylim(80, 480); axi.set_aspect('equal')
    axi.tick_params(labelsize=5, length=2, pad=1)
    for sp in axi.spines.values():
        sp.set_edgecolor('0.5'); sp.set_linewidth(0.5)
    big = [(r[2] if r[2] is not None else (r[3] + r[4]) / 2, r[1], r) for r in rows]
    main_lab, inset_lab = [], []
    for xa, meas, r in big:
        name, src = r[0], r[6]
        in_inset = xa <= 480 and meas <= 480
        if name == 'Darwin':                       # pair inside the inset: one label per point
            inset_lab.append((xa, meas, f'Darwin ({src})'))
        elif src:                                  # pair in the main panel: source tag below each point
            main_lab.append((xa, meas, src, [-90, -60, -120]))
        else:
            (inset_lab if in_inset else main_lab).append((xa, meas, name))
    main_lab.append((935, 897, 'Fernandina', [90, 120, 60]))   # name above the pair
    main_lab.append((600, 710, 'Okmok', [90]))
    layout.place_labels(axi, inset_lab, fontsize=4.8)
    leg = layout.legend_auto(ax2, [plt.Line2D([], [], ls='none', **marker_style('auto'), label='automatic rim'),
                                   plt.Line2D([], [], ls='none', **marker_style('crit'), label='criterion-based rim'),
                                   plt.Line2D([], [], color='0.35', lw=0.7, label='1:1')], outside='right', frameon=False)
    layout.place_labels(ax2, main_lab, fontsize=5.2)
    layout.place_labels(ax1, labels_a, fontsize=5.6)
    issues = layout.check_figure(fig)
    style.save(fig, common.Path(cfg.path('out_dir')), fc['file'])
    return {}, issues


if __name__ == '__main__':
    main(common.cli_config())
