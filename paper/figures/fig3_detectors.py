"""Fig. 2 (file Figure_2) - what each rim detector sees: Darwin (slope-based), Fentale (elevation contour),
Puyehue (depression filling, continental). Intermediate products are recomputed with the
functions and parameters of the frozen engine (release v0.5.2)."""
import json
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from scipy.ndimage import binary_dilation, gaussian_filter, label
from skimage.morphology import reconstruction
from skimage.measure import find_contours
import common, style, layout
from common import load_dem, hillshade, rim_rc, extent_km, rc_to_km, crop_window, set_window_km


def main(cfg):
    fc = cfg['figures']['fig3_detectors']; C = style.C; vu = common.vu
    hs_cfg = cfg['style']['hillshade']
    fig, axs = plt.subplots(1, 3, figsize=style.figsize(fc))
    plt.subplots_adjust(wspace=0.16, bottom=0.25)
    check = {}

    # (a) Darwin, slope-based detector (shield preset)
    dem, t, crs = load_dem(cfg.dem('Darwin'))
    met = json.load(open(cfg.run_file('Darwin', 'metrics_*.json')))
    base_c, base_dbg = vu.select_base_contour(dem, t, nodata=None, base_profile='island')
    roi = binary_dilation(vu.contour_to_mask(base_c, dem.shape), iterations=3) & np.isfinite(dem)
    slopef = gaussian_filter(vu.calculate_slope(dem).astype(float), sigma=1.2)
    thr = float(np.percentile(slopef[roi], 93.0))
    check['Darwin slope threshold (recomputed, run)'] = (round(thr, 3), round(met['meta']['caldera_rim_detection']['threshold'], 3))
    ax = axs[0]
    ax.imshow(hillshade(dem, t, **hs_cfg), cmap='gray', extent=extent_km(t, dem.shape), vmin=0, vmax=1)
    ov = np.zeros(dem.shape + (4,)); ov[(slopef >= thr) & roi] = mpl.colors.to_rgba(C['orange'], 0.75)
    ax.imshow(ov, extent=extent_km(t, dem.shape), interpolation='nearest')
    rim = rim_rc(cfg.rim('Darwin'), t, crs, dem.shape)
    common.draw_rim(ax, rim, t, 'auto', lw=1.3)
    set_window_km(ax, crop_window([rim], dem.shape, margin=1.1), t)
    layout.scalebar_auto(ax, 2)
    ax.set_title('Darwin: slope-based detector', fontsize=7, pad=2); layout.panel_letter(ax, 'a')
    layout.legend_auto(ax, [mpl.patches.Patch(color=C['orange'], label='slope ≥ 93rd percentile of the search region'),
                       plt.Line2D([], [], color=C['automatic'], lw=1.3, label='selected rim')],
              outside='below', inside=False, fontsize=5.4, framealpha=0.85, borderpad=0.3)

    # (b) Fentale, elevation contour (continental preset)
    dem, t, crs = load_dem(cfg.dem('Fentale'))
    level = 0.80 * float(np.nanmax(dem))
    ax = axs[1]
    ax.imshow(hillshade(dem, t, **hs_cfg), cmap='gray', extent=extent_km(t, dem.shape), vmin=0, vmax=1)
    for cc in find_contours(np.nan_to_num(dem, nan=np.nanmin(dem)), level):
        if len(cc) >= 10:
            x, y = rc_to_km(cc, t); ax.plot(x, y, color='black', lw=0.6, gid='data')
    rim = rim_rc(cfg.rim('Fentale'), t, crs, dem.shape)
    common.draw_rim(ax, rim, t, 'auto', lw=1.3)
    common.draw_seed(ax, cfg, 'Fentale', t, crs, ms=7)
    set_window_km(ax, crop_window([rim], dem.shape, margin=1.0), t)
    layout.scalebar_auto(ax, 1)
    ax.set_title('Fentale: elevation contour', fontsize=7, pad=2); layout.panel_letter(ax, 'b')
    layout.legend_auto(ax, [plt.Line2D([], [], color='black', lw=0.6, label=f'isolines at 0.80 $z_{{max}}$ ({level:.0f} m)'),
                       plt.Line2D([], [], color=C['automatic'], lw=1.3, label='selected isoline (rim)'),
                       plt.Line2D([], [], ls='none', marker='+', ms=6, mew=1.2, color=C['yellow'], label='GVP seed')],
              outside='below', inside=False, fontsize=5.4, framealpha=0.85, borderpad=0.3)
    check['Fentale level (m)'] = round(level, 1)

    # (c) Puyehue: closed ring without depression, then depression filling (continental test)
    dem, t, crs = load_dem(cfg.dem('Puyehue'))
    rec = common.gvp_record(cfg, 'Puyehue-Cordon Caulle')
    seed = common.lonlat_to_rc(rec['longitude'], rec['latitude'], t, crs)
    ring_c, _ = vu._find_caldera_by_elevation(dem=dem, transform=t, nodata=None, level_ratio=0.80, dst_crs=crs, center_rc=seed)
    demf = dem.astype(float); valid = np.isfinite(demf) & (demf > 1.0)   # as in the engine
    zm = float(np.max(demf[valid])); din = np.where(valid, demf, zm)
    sd = din.copy(); sd[1:-1, 1:-1] = din.max()
    fd = reconstruction(sd, din, method='erosion') - din; fd[~valid] = 0
    lbl, _ = label((fd > 2.0) & valid)
    acc = lbl == lbl[int(round(seed[0])), int(round(seed[1]))]          # component accepted by the test
    ax = axs[2]
    ax.imshow(hillshade(dem, t, **hs_cfg), cmap='gray', extent=extent_km(t, dem.shape), vmin=0, vmax=1)
    im = ax.imshow(np.ma.masked_where(~acc, fd), cmap='viridis_r', extent=extent_km(t, dem.shape), alpha=0.85,
                   interpolation='nearest', vmin=0, vmax=float(fd[acc].max()))
    x, y = rc_to_km(ring_c, t); ax.plot(x, y, color='black', lw=0.9, ls='--', gid='data')
    rim = rim_rc(cfg.rim('Puyehue'), t, crs, dem.shape)
    common.draw_rim(ax, rim, t, 'auto', lw=1.3)
    common.draw_seed(ax, cfg, 'Puyehue-Cordon Caulle', t, crs, ms=7)
    set_window_km(ax, crop_window([rim, ring_c], dem.shape, margin=0.25), t)
    layout.scalebar_auto(ax, 1)
    ax.set_title('Puyehue: depression filling', fontsize=7, pad=2); layout.panel_letter(ax, 'c')
    layout.legend_auto(ax, [plt.Line2D([], [], color='black', ls='--', lw=0.9, label='0.80 $z_{max}$ ring, no depression'),
                       plt.Line2D([], [], color=C['automatic'], lw=1.3, label='accepted depression (rim)')],
              outside='below', inside=False, fontsize=5.4, framealpha=0.85, borderpad=0.3)
    cax = ax.inset_axes([1.03, 0.25, 0.04, 0.5])           # colour bar outside the panel
    cb = fig.colorbar(im, cax=cax, orientation='vertical')
    cb.set_label('fill depth (m)', fontsize=5.4, labelpad=1); cb.ax.tick_params(labelsize=5, length=2, pad=1)
    check['Puyehue ring area (km2)'] = round(vu.calculate_area(ring_c, t) / 1e6, 2)
    for a in axs:
        a.set_xticks([]); a.set_yticks([])
    issues = layout.check_figure(fig)
    style.save(fig, common.Path(cfg.path('out_dir')), fc['file'])
    return check, issues


if __name__ == '__main__':
    print(main(common.cli_config()))
