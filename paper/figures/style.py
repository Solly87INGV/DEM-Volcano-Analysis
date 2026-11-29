"""Graphic style of the MorphoVolc 2.0 paper figures: palette, fonts, sizes and
small drawing helpers (scale bar, panel label, square map windows, saving)."""
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe

MM = 1 / 25.4
C = {}          # colours, filled by apply()
CFG = {}        # style section of figures.yaml


def apply(style_cfg):
    """Set rcParams and colours from the 'style' section of figures.yaml."""
    CFG.clear(); CFG.update(style_cfg)
    C.clear(); C.update(style_cfg['colors'])
    fs = style_cfg.get('font_size', 7)
    mpl.rcParams.update({
        'font.family': style_cfg.get('font_family', 'DejaVu Sans'), 'font.size': fs,
        'axes.titlesize': fs + 0.5, 'axes.labelsize': fs, 'xtick.labelsize': fs - 0.5,
        'ytick.labelsize': fs - 0.5, 'legend.fontsize': fs - 0.5, 'axes.linewidth': 0.6,
        'lines.linewidth': 1.0, 'savefig.dpi': style_cfg.get('dpi', 300),
        'pdf.fonttype': 42, 'ps.fonttype': 42,
    })


def figsize(fig_cfg):
    w = CFG['full_width_mm'] if fig_cfg.get('width', 'full') == 'full' else CFG['single_width_mm']
    return (w * MM, fig_cfg['height_mm'] * MM)


def halo(width=2.2):
    return [pe.withStroke(linewidth=width, foreground='white')]


def scalebar(ax, length_km, loc=(0.05, 0.06), lw=2.0, fontsize=6.5):
    """Black bar with a white halo; label to the right of the bar."""
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    xa = x0 + loc[0] * (x1 - x0); ya = y0 + loc[1] * (y1 - y0)
    ax.plot([xa, xa + length_km], [ya, ya], color='black', lw=lw, solid_capstyle='butt',
            path_effects=[pe.withStroke(linewidth=lw + 1.6, foreground='white')])
    lab = f'{length_km:g} km' if length_km >= 1 else f'{length_km * 1000:g} m'
    ax.text(xa + length_km + 0.02 * (x1 - x0), ya, lab, ha='left', va='center', color='black',
            fontsize=fontsize, path_effects=halo())


def nice_length(span_km):
    for v in (0.1, 0.2, 0.25, 0.5, 1, 2, 2.5, 5, 10, 20):
        if v >= span_km / 5:
            return v
    return 20


def panel_label(ax, s, bg=True):
    ax.text(0.02, 0.98, s, transform=ax.transAxes, ha='left', va='top', fontsize=8, fontweight='bold',
            bbox=dict(boxstyle='square,pad=0.15', fc='white', ec='none', alpha=0.8) if bg else None)


def save(fig, out_dir, name):
    out_dir.mkdir(parents=True, exist_ok=True)
    for ext in CFG.get('formats', ['png', 'pdf']):
        fig.savefig(out_dir / f'{name}.{ext}', dpi=CFG.get('dpi', 300), bbox_inches='tight', pad_inches=0.02)
    plt.close(fig)


def marker_style(kind, scale=1.0):
    if kind == 'auto':
        return dict(marker='o', ms=4.5 * scale, mfc=C['automatic'], mec=C['automatic'], mew=0.8, color=C['automatic'])
    return dict(marker='s', ms=4.2 * scale, mfc='white', mec=C['criterion'], mew=1.0, color=C['criterion'])
