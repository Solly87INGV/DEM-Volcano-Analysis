// Validation of a rim polygon imported from a local GeoJSON file (v0.5.3).
//
// The accepted format is the one the rim editor writes and volume_unified.py
// reads through RIM_PATH: a single Polygon in lon/lat (EPSG:4326, GeoJSON axis
// order [lon, lat]), outer ring only. The geometry is returned unchanged
// (no rounding, no pass through Leaflet), so the engine receives exactly the
// coordinates stored in the file.
//
// previewBounds = dem_preview.json "bounds" of the run: [[south, west], [north, east]],
// i.e. the lon/lat envelope of the run DEM (dem_working.tif).

const EPSG4326_NAME = /CRS84|EPSG:{1,2}4326\b/i;

export function validateImportedRim(payload, previewBounds) {
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    throw new Error('The file is not a GeoJSON object.');
  }

  let feature = null;
  if (payload.type === 'Feature') {
    feature = payload;
  } else if (payload.type === 'FeatureCollection') {
    const n = Array.isArray(payload.features) ? payload.features.length : 0;
    if (n !== 1) {
      throw new Error(`The FeatureCollection contains ${n} features: exactly one polygon is required.`);
    }
    feature = payload.features[0];
  } else if (payload.type === 'Polygon' || payload.type === 'MultiPolygon') {
    throw new Error('The file contains a bare geometry: wrap the polygon in a GeoJSON Feature.');
  } else {
    throw new Error('GeoJSON must be a Feature or a FeatureCollection with one Feature.');
  }

  if (!feature || feature.type !== 'Feature' || !feature.geometry) {
    throw new Error('The file does not contain a valid GeoJSON Feature with a geometry.');
  }

  const geom = feature.geometry;
  if (geom.type === 'MultiPolygon') {
    throw new Error('The geometry is a MultiPolygon: export the caldera rim as a single Polygon.');
  }
  if (geom.type !== 'Polygon') {
    throw new Error(`The geometry is a ${geom.type}: a Polygon is required.`);
  }

  const rings = geom.coordinates;
  if (!Array.isArray(rings) || rings.length < 1) {
    throw new Error('The polygon has no coordinates.');
  }
  if (rings.length > 1) {
    throw new Error(`The polygon has ${rings.length - 1} hole(s): the rim must be a single ring without holes.`);
  }

  const ring = rings[0];
  if (!Array.isArray(ring) || ring.length < 4) {
    throw new Error('The polygon ring has fewer than 4 points.');
  }
  for (const pt of ring) {
    if (!Array.isArray(pt) || pt.length < 2 ||
        !Number.isFinite(Number(pt[0])) || !Number.isFinite(Number(pt[1]))) {
      throw new Error('The polygon contains an invalid coordinate.');
    }
  }
  const first = ring[0];
  const last = ring[ring.length - 1];
  if (Number(first[0]) !== Number(last[0]) || Number(first[1]) !== Number(last[1])) {
    throw new Error('The polygon ring is not closed (first and last point differ).');
  }

  // CRS: GeoJSON (RFC 7946) is lon/lat WGS 84. An old-style "crs" member naming
  // another system means the coordinates are projected.
  if (payload.crs || feature.crs) {
    const c = payload.crs || feature.crs;
    const name = String((c && c.properties && c.properties.name) || '');
    if (!EPSG4326_NAME.test(name)) {
      throw new Error(`The file declares CRS "${name || 'unknown'}": export the polygon in EPSG:4326 (lon/lat).`);
    }
  }
  for (const pt of ring) {
    if (Math.abs(Number(pt[0])) > 180 || Math.abs(Number(pt[1])) > 90) {
      throw new Error('The coordinates are not longitude/latitude degrees (projected CRS such as UTM?): export the polygon in EPSG:4326.');
    }
  }

  // Extent of the run DEM.
  if (!Array.isArray(previewBounds) || previewBounds.length !== 2) {
    throw new Error('DEM extent of this run is not available: cannot check the imported polygon.');
  }
  const south = Number(previewBounds[0][0]);
  const west = Number(previewBounds[0][1]);
  const north = Number(previewBounds[1][0]);
  const east = Number(previewBounds[1][1]);
  let outside = 0;
  for (const pt of ring) {
    const lon = Number(pt[0]);
    const lat = Number(pt[1]);
    if (lon < west || lon > east || lat < south || lat > north) outside += 1;
  }
  if (outside > 0) {
    throw new Error(
      `${outside} of ${ring.length} vertices fall outside the DEM extent of this run ` +
      `(lon ${west.toFixed(4)}…${east.toFixed(4)}, lat ${south.toFixed(4)}…${north.toFixed(4)}). ` +
      'Check that the file is in EPSG:4326 with [lon, lat] order and that it belongs to this volcano/run.'
    );
  }

  return feature;
}
