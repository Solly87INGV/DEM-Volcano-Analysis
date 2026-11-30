"""Data helpers for the MorphoVolc 2.0 paper figures.

Rim projection, masks and the reference ring use the frozen engine
(backend/scripts/volume_unified.py, release v0.5.2), so that what is drawn is
what was measured."""
import sys, json, glob
from pathlib import Path
import numpy as np
import yaml
import rasterio
from rasterio.warp import transform as rio_transform

import style

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
vu = None  # engine module, set by load_config()


class Config(dict):
    """figures.yaml with resolved paths."""

    def path(self, key):
        p = Path(self['paths'][key])
        return p if p.is_absolute() else REPO / p

    def run(self, name):
        return self.path('data_dir') / self['runs'][name]

    def run_file(self, name, pattern):
        hits = sorted(glob.glob(str(self.run(name) / pattern)))
        if not hits:
            raise FileNotFoundError(f'{pattern} not found in {self.run(name)}')
        return Path(hits[0])

    def rim(self, ref):
        """A rim reference: a run name (automatic rim of that run) or a GeoJSON file in benchmark/rims."""
        if str(ref).endswith('.geojson'):
            return self.path('rims') / ref
        return self.run_file(ref, 'caldera_rim_auto.geojson')

    def dem(self, run_name):
        return self.run_file(run_name, 'dem_working.tif')


def load_config(path=None, data_dir=None, out_dir=None):
    global vu
    cfg = Config(yaml.safe_load(open(path or HERE / 'figures.yaml', encoding='utf-8')))
    if data_dir:
        cfg['paths']['data_dir'] = str(Path(data_dir).resolve())
    if out_dir:
        cfg['paths']['out_dir'] = str(Path(out_dir).resolve())
    sys.path.insert(0, str(cfg.path('engine')))
    import volume_unified  # noqa: E402
    vu = volume_unified
    style.apply(cfg['style'])
    return cfg


def load_dem(path):
    with rasterio.open(path) as src:
        dem = src.read(1).astype(float)
        if src.nodata is not None:
            dem[dem == src.nodata] = np.nan
        return dem, src.transform, src.crs


def hillshade(dem, transform, azimuth=315.0, altitude=45.0):
    dx = abs(transform.a); dy = abs(transform.e)
    z = np.where(np.isfinite(dem), dem, np.nanmin(dem))
    gy, gx = np.gradient(z, dy, dx)
    slope = np.arctan(np.hypot(gx, gy)); aspect = np.arctan2(-gx, gy)
    az = np.radians(360.0 - azimuth + 90.0); alt = np.radians(altitude)
    hs = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    return np.clip(hs, 0, 1)


def rim_rc(geojson_path, transform, crs, shape):
    c = vu.load_edited_rim_contour_from_geojson(Path(geojson_path), transform, crs, shape)
    if Path(geojson_path).name == 'caldera_rim_auto.geojson':
        # The engine writes automatic rims at pixel centres (col + 0.5, row + 0.5) but its GeoJSON
        # loader reads coordinates as pixel corners: shift back by half a pixel so that the drawn rim
        # is the contour that was measured (checked: depths then match the metrics exactly).
        c = c - 0.5
    return c


def rim_mask(contour, shape):
    return vu.contour_to_mask(contour, shape)


def ring_mask(mask):
    return vu.outside_ring_mask(mask, offset_px=1, width_px=3)


def lonlat_to_rc(lon, lat, transform, crs):
    xs, ys = rio_transform('EPSG:4326', crs, [lon], [lat])
    col, row = (~transform) * (xs[0], ys[0])
    return row, col


_GVP = {}


def gvp_record(cfg, name):
    if not _GVP:
        for r in json.load(open(cfg.path('gvp'), encoding='utf-8'))['records']:
            _GVP[r['name']] = r
    return _GVP[name]


def extent_km(transform, shape):
    h, w = shape
    return [0, w * abs(transform.a) / 1000.0, h * abs(transform.e) / 1000.0, 0]


def rc_to_km(rc, transform):
    rc = np.asarray(rc, float)
    return rc[:, 1] * abs(transform.a) / 1000.0, rc[:, 0] * abs(transform.e) / 1000.0


def crop_window(contours_rc, shape, margin=0.45, min_half_px=40, half_px=None):
    """Square window around the contours, shifted (not clipped) to stay inside the tile."""
    allp = np.vstack(contours_rc)
    r0, c0 = allp.min(0); r1, c1 = allp.max(0)
    cr, cc = (r0 + r1) / 2, (c0 + c1) / 2
    half = half_px if half_px is not None else max(max(r1 - r0, c1 - c0) / 2 * (1 + margin), min_half_px)
    h, w = shape
    half = min(half, (h - 1) / 2, (w - 1) / 2)
    cr = min(max(cr, half), h - 1 - half); cc = min(max(cc, half), w - 1 - half)
    return cr - half, cr + half, cc - half, cc + half


def set_window_km(ax, win, transform):
    rmin, rmax, cmin, cmax = win
    px = abs(transform.a) / 1000.0; py = abs(transform.e) / 1000.0
    ax.set_xlim(cmin * px, cmax * px); ax.set_ylim(rmax * py, rmin * py)


def draw_rim(ax, contour, transform, kind, lw=1.1):
    x, y = rc_to_km(contour, transform)
    ax.plot(np.r_[x, x[0]], np.r_[y, y[0]], color=style.C['automatic'] if kind == 'auto' else style.C['criterion'], lw=lw,
            gid='rim')


def draw_seed(ax, cfg, gvp_name, transform, crs, ms=6):
    r = gvp_record(cfg, gvp_name)
    sr, sc = lonlat_to_rc(r['longitude'], r['latitude'], transform, crs)
    ax.plot(sc * abs(transform.a) / 1000, sr * abs(transform.e) / 1000, marker='+', ms=ms, mew=1.2,
            color=style.C['yellow'], gid='seed')
    return sr, sc


def cli_config(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--config'); ap.add_argument('--data-dir'); ap.add_argument('--out-dir')
    a = ap.parse_args(argv)
    return load_config(a.config, a.data_dir, a.out_dir)
