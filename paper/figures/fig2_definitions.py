"""Fig. 3 (file Figure_3) - definitions of depth and volume on a schematic cross-section (one column)."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch
from matplotlib.transforms import offset_copy
import common, style, layout


def darrow(ax, x, y0, y1, color='black'):
    a = FancyArrowPatch((x, y0), (x, y1), arrowstyle='<|-|>', mutation_scale=6, lw=0.7, color=color,
                        shrinkA=0, shrinkB=0)
    a.set_gid('arrow'); ax.add_patch(a)


def main(cfg):
    fc = cfg['figures']['fig2_definitions']; C = style.C
    fig, ax = plt.subplots(figsize=style.figsize(fc))
    x = np.linspace(-6, 6, 1200)
    z = 300 + 40 * np.tanh((np.abs(x) - 3.0) * 4) + 40 + 25 * np.exp(-((x - 4.6) ** 2) / 0.4) \
        - 15 * np.exp(-((x + 4.4) ** 2) / 0.6) + 8 * np.sin(3 * x)
    z = z + 22 * np.exp(-((x + 3.45) ** 2) / 0.02)                                   # high point on the ring
    z = np.where(np.abs(x) < 2.9, 285 + 10 * np.sin(2.2 * x) - 45 * np.exp(-((x - 0.8) ** 2) / 0.02), z)  # pit
    z = np.convolve(z, np.ones(9) / 9, mode='same'); z[:5] = z[5]; z[-5:] = z[-6]
    inside = np.abs(x) <= 3.05
    ring = (np.abs(x) > 3.15) & (np.abs(x) < 3.65)
    zr = np.percentile(z[ring], 90); zf = np.percentile(z[inside], 5)
    zmaxr = z[ring].max(); zmin = z[inside].min()
    xmr = x[ring][np.argmax(z[ring])]; xmn = x[inside][np.argmin(z[inside])]
    ax.fill_between(x, z, zr, where=inside & (z < zr), color=C['sky'], alpha=0.45, lw=0)
    for sgn in (-1, 1):
        sel = ring & (np.sign(x) == sgn)
        ax.plot(x[sel], z[sel], color=C['orange'], lw=4, solid_capstyle='butt', gid='data')
        ax.plot([sgn * 3.05] * 2, [zmin - 20, z.max() + 25], color=C['automatic'], lw=0.8, gid='data')
    ax.plot(x, z, color='black', lw=1.0, gid='data')
    ax.plot([-6, 6], [zr, zr], color='0.2', lw=0.7, ls='--', gid='data')
    ax.plot([-6, 6], [zf, zf], color='0.2', lw=0.7, ls=':', gid='data')
    darrow(ax, 1.7, zr, zf)
    ax.plot([xmr, 5.9], [zmaxr, zmaxr], color='0.45', lw=0.5, gid='data')
    ax.plot([xmn, 5.9], [zmin, zmin], color='0.45', lw=0.5, gid='data')
    # triangles with the apex on the point (markers are centred, so shift them by half their size)
    ms = 3.5
    up = offset_copy(ax.transData, fig=fig, y=ms / 2 * 0.9, units='points')
    dn = offset_copy(ax.transData, fig=fig, y=-ms / 2 * 0.9, units='points')
    ax.plot([xmr], [zmaxr], marker='v', ms=ms, color='0.3', ls='none', transform=up, zorder=4)
    ax.plot([xmn], [zmin], marker='^', ms=ms, color='0.3', ls='none', transform=dn, zorder=4)
    darrow(ax, 5.8, zmaxr, zmin, color='0.35')
    ax.set_xlim(-6, 8.6); ax.set_ylim(zmin - 30, z.max() + 55)
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ('top', 'right'):
        ax.spines[sp].set_visible(False)
    ax.set_xlabel('distance (schematic)'); ax.set_ylabel('elevation (schematic)')
    specs = [(-1.0, zr, r'$z_{\mathrm{rim}}$ (P90 of the ring)'),
             (-1.0, zf, r'$z_{\mathrm{floor}}$ (P5 inside)'),
             (1.7, (zr + zf) / 2, r'$d_{\mathrm{p90/p05}}$'),
             (5.8, (zmaxr + zmin) / 2, r'$d_{\mathrm{max/min}}$'),
             (xmr, zmaxr, 'ring max.', [150, 135, 120, 105, 165, 180]), (xmn, zmin, 'floor min.', [-30, -15, -45, -150]),
             (-1.8, (zr + zf) / 2 + 10, r'$V_{\mathrm{c}}$'),
             (-3.05, z.max() + 25, 'rim'), (3.4, float(np.interp(3.4, x, z)), 'ring')]
    layout.place_labels(ax, specs, fontsize=5.6)
    issues = layout.check_figure(fig)
    style.save(fig, common.Path(cfg.path('out_dir')), fc['file'])
    return {}, issues


if __name__ == '__main__':
    print(main(common.cli_config()))
