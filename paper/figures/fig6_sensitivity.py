"""Fig. 6 - sensitivity of the volume to the rim position: (a) Supplementary Table S4; (b) Long Valley,
published rim and reference ring; (c) z_rim of the published rim after a uniform outward displacement."""
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from scipy.ndimage import binary_dilation, distance_transform_edt
import common, style, layout
from common import load_dem, hillshade, rim_rc, rim_mask, ring_mask, extent_km, set_window_km

def z_rim_displaced(dem, mask, k, method):
    if k == 0:
        m = mask
    elif method in ('cityblock', 'rasterize_cityblock'):
        m = binary_dilation(mask, iterations=k)                  # 3x3 cross, as for the ring
    else:
        m = mask | (distance_transform_edt(~mask) <= k)
    return float(np.nanpercentile(dem[ring_mask(m)], 90))


def rasterized_rim(geojson_path, transform, crs, shape):
    """Published rim rasterized at its geographic position (pixel centres inside the polygon)."""
    import json
    from rasterio.features import rasterize
    from rasterio.warp import transform_geom
    g = json.load(open(geojson_path))
    geom = (g['features'][0] if 'features' in g else g)['geometry']
    return rasterize([transform_geom('EPSG:4326', crs, geom)], out_shape=shape, transform=transform).astype(bool)


def main(cfg):
    fc = cfg['figures']['fig6_sensitivity']; C = style.C; lv = fc['long_valley']
    fig = plt.figure(figsize=style.figsize(fc))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.25, 1.3, 1.0], wspace=0.42)
    fig.subplots_adjust(bottom=0.34, top=0.93)
    sym = {'crest': ('o', C['automatic']), 'foot': ('s', C['criterion']), 'fogo': ('D', C['orange'])}

    # (a)
    ax = fig.add_subplot(gs[0])
    ax.axhline(0, color='0.6', lw=0.5, gid='data'); ax.axvline(0, color='0.6', lw=0.5, gid='data')
    labs = []
    for name, tr, pos, dA, dV in fc['table_s4']:
        m, c = sym[pos]
        ax.plot([dA], [dV], marker=m, ms=5, mec=c, mew=1.0, mfc=(c if tr == 'guided' else 'white'), ls='none')
        prefer = {'Long Valley': [180, 160, 200], 'Chaitén': [0, 20, -20]}.get(name)
        labs.append((dA, dV, name if name != 'Fogo' else f'Fogo ({tr})') + ((prefer,) if prefer else ()))
    ax.set_xlim(-10, 25); ax.set_ylim(-28, 108)
    ax.set_xticks([0, 5, 10, 15, 20]); ax.set_yticks([0, 20, 40, 60, 80, 100])
    ax.set_xlabel(r'$\Delta A$ (%)'); ax.set_ylabel(r'$\Delta V_{\mathrm{c}}$ (%)')
    h = [plt.Line2D([], [], marker='o', ls='none', mfc=C['automatic'], mec=C['automatic'], label='crest or divide'),
         plt.Line2D([], [], marker='s', ls='none', mfc=C['criterion'], mec=C['criterion'], label='foot of the wall'),
         plt.Line2D([], [], marker='D', ls='none', mfc=C['orange'], mec=C['orange'], label='Fogo (~17 px)'),
         plt.Line2D([], [], marker='o', ls='none', mfc='0.3', mec='0.3', label='guided tracing'),
         plt.Line2D([], [], marker='o', ls='none', mfc='white', mec='0.3', label='independent tracing')]
    layout.legend_auto(ax, h, outside='below', below=-0.20, frameon=False, fontsize=5.6, handletextpad=0.2, ncol=2, columnspacing=0.8)
    layout.place_labels(ax, labs, fontsize=5.3)
    layout.panel_letter(ax, 'a')

    # (b) Long Valley, southern wall
    dem, t, crs = load_dem(cfg.dem('Long_Valley'))
    c = rim_rc(cfg.path('rims') / lv['rim'], t, crs, dem.shape)
    mask = rim_mask(c, dem.shape); ring = ring_mask(mask)
    z0 = float(np.nanpercentile(dem[ring], 90))
    axm = fig.add_subplot(gs[1])
    ext = extent_km(t, dem.shape)
    axm.imshow(hillshade(dem, t, **cfg['style']['hillshade']), cmap='gray', extent=ext, vmin=0, vmax=1, interpolation='bilinear')
    rgba = np.zeros(dem.shape + (4,)); rgba[ring] = mpl.colors.to_rgba(C['yellow'], 1.0)
    axm.imshow(rgba, extent=ext, interpolation='nearest')
    common.draw_rim(axm, c, t, 'crit', lw=0.9)
    rr, cc = np.nonzero(mask); c0 = float(np.median(cc))
    r_s = np.nonzero(mask[:, int(round(c0))])[0].max()
    half = lv['zoom_half_width_m'] / abs(t.a)
    set_window_km(axm, (r_s - half, r_s + half, c0 - half, c0 + half), t)
    axm.set_xticks([]); axm.set_yticks([])
    layout.scalebar_auto(axm, 2)
    layout.panel_letter(axm, 'b')
    layout.legend_auto(axm, [plt.Line2D([], [], color=C['criterion'], lw=1, label='published rim (Bailey, 1989)'),
                             mpl.patches.Patch(color=C['yellow'], label='reference ring')],
                       outside='below', below=-0.20, inside=False, frameon=False, fontsize=5.6)

    # (c) z_rim versus uniform outward displacement
    px = lv['displacement_px']
    if lv['displacement_method'] == 'given':
        zr = [lv['displacement_given'][k] for k in px]
    elif lv['displacement_method'] == 'rasterize_cityblock':
        mr = rasterized_rim(cfg.rim(lv['rim']), t, crs, dem.shape)
        zr = [z_rim_displaced(dem, mr, k, 'rasterize_cityblock') for k in px]
        exp = lv.get('displacement_expected_m') or {}
        bad = {k: (round(z, 1), exp[k]) for k, z in zip(px, zr) if k in exp and abs(z - exp[k]) > 1.0}
        assert not bad, f'displacement curve differs from the expected values: {bad}'
    else:
        zr = [z_rim_displaced(dem, mask, k, lv['displacement_method']) for k in px]
    axp = fig.add_subplot(gs[2])
    axp.plot(px, zr, color=C['criterion'], marker='o', ms=3.5, lw=1.0)
    zh = lv['z_rim_hand_m']
    axp.plot([-5, 40], [zh, zh], color=C['automatic'], lw=0.9, ls='--', gid='data')
    axp.set_xlim(-1, 26); axp.set_ylim(2620, 3000)
    specs = [(8, zh, rf'hand tracing: $z_{{\mathrm{{rim}}}}$ = {zh:.0f} m'), (12, float(np.interp(12, px, zr)), 'published rim, displaced')]
    if 17 in px:
        k17 = px.index(17); specs.append((17, zr[k17], f'17 px: +{zr[k17] - zr[0]:.0f} m'))
    layout.place_labels(axp, specs, fontsize=5.6)
    axp.set_xlabel('Uniform outward displacement (px)')
    axp.set_ylabel(r'$z_{\mathrm{rim}}$ of the published rim (m)')
    layout.panel_letter(axp, 'c')
    issues = layout.check_figure(fig)
    style.save(fig, common.Path(cfg.path('out_dir')), fc['file'])
    return {'Long Valley z_rim at 0 px (recomputed)': round(z0, 1),
            'z_rim vs displacement used': dict(zip(px, zr))}, issues


if __name__ == '__main__':
    print(main(common.cli_config()))
