import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import '@geoman-io/leaflet-geoman-free';
import '@geoman-io/leaflet-geoman-free/dist/leaflet-geoman.css';

const APP = '#0072B2';
const USER = '#C24E00';
const EDITED = { color: USER, weight: 4, opacity: 1, fill: false };
const FREEHAND_STEP = 5; // pixels of the screen between two points

const toLine = (feature, style) => L.geoJSON(feature, { interactive: false, pmIgnore: true, style: { fill: false, lineJoin: 'round', ...style } });

function drawRim(group, feature, { color, weight, dash }) {
  toLine(feature, { color: '#FFFFFF', weight: weight + 3, opacity: 0.95 }).addTo(group);
  toLine(feature, { color, weight, dashArray: dash, opacity: 1 }).addTo(group);
}

const countPoints = (layer) => {
  const rings = layer.getLatLngs();
  return (Array.isArray(rings[0]) ? rings[0] : rings).length;
};

function toFeature(layer, method, extra = {}) {
  const { geometry } = layer.toGeoJSON();
  return { type: 'Feature', properties: { rim_edit_method: method, ...extra }, geometry };
}

// The relief with the rims on it. `tool` is null when the user only looks,
// otherwise move | draw | freehand | import. A finished polygon is handed over
// with onDraft({ feature, points }); onDraft(null) means that there is none yet.
export default function RimMap({ image, bounds, automatic, user, seed, tool, imported, onDraft, onPoints }) {
  const box = useRef(null);
  const mapRef = useRef(null);
  const stillRef = useRef(null);
  const callbacks = useRef({});
  callbacks.current = { onDraft, onPoints };

  // the map lives as long as the run is on screen
  useEffect(() => {
    const map = L.map(box.current, {
      zoomControl: false, attributionControl: false, zoomSnap: 0.25, zoomDelta: 0.5, wheelPxPerZoomLevel: 90, maxZoom: 20,
    });
    L.control.zoom({ position: 'topright' }).addTo(map);
    L.control.scale({ position: 'bottomleft', imperial: false, maxWidth: 160 }).addTo(map);
    map.createPane('relief').style.zIndex = 200;
    L.imageOverlay(image, bounds, { pane: 'relief', alt: 'Shaded relief' }).addTo(map);
    stillRef.current = L.layerGroup().addTo(map);
    map.setMaxBounds(L.latLngBounds(bounds).pad(0.6));

    const focus = user || automatic;
    const area = focus ? L.geoJSON(focus).getBounds().pad(0.22) : L.latLngBounds(bounds);
    map.fitBounds(area, { animate: false });
    mapRef.current = map;

    const watcher = new ResizeObserver(() => map.invalidateSize({ animate: false }));
    watcher.observe(box.current);
    return () => { watcher.disconnect(); map.remove(); mapRef.current = null; };
    // a new image means a new run; rims are drawn by the next effect
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [image]);

  // lines that are only shown
  useEffect(() => {
    const group = stillRef.current;
    if (!group) return;
    group.clearLayers();
    const second = !!user || !!tool; // the automatic rim is then the background
    if (automatic) {
      drawRim(group, automatic, second ? { color: APP, weight: 2.6, dash: '7 6' } : { color: APP, weight: 4 });
    }
    if (user && !tool) drawRim(group, user, { color: USER, weight: 4.4 });
    if (tool === 'import' && imported) drawRim(group, imported, { color: USER, weight: 4.4 });
    if (seed && !tool) {
      L.marker([seed[1], seed[0]], {
        interactive: false, pmIgnore: true, keyboard: false,
        icon: L.divIcon({
          className: 'seed', iconSize: [22, 22],
          html: '<svg width="22" height="22" viewBox="0 0 22 22"><path d="M11 2 V20 M2 11 H20" stroke="#17212B" stroke-width="6"/><path d="M11 3 V19 M3 11 H19" stroke="#FFE14D" stroke-width="3"/></svg>',
        }),
      }).addTo(group);
    }
  }, [image, automatic, user, seed, tool, imported]);

  // the tool in use
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !tool || tool === 'import') return undefined;
    const work = L.layerGroup().addTo(map);
    const tell = (layer, method, extra) => {
      const points = countPoints(layer);
      callbacks.current.onDraft({ feature: toFeature(layer, method, extra), points });
      callbacks.current.onPoints(points);
    };
    let stop = () => {};

    if (tool === 'move') {
      const start = user || automatic;
      if (start) {
        L.geoJSON(start, { style: EDITED }).eachLayer((l) => work.addLayer(l));
        const [layer] = work.getLayers();
        layer.pm.enable({ allowSelfIntersection: false, snappable: false });
        callbacks.current.onPoints(countPoints(layer));
        const changed = () => tell(layer, 'vertex_edit', { started_from: user ? 'user' : 'automatic' });
        layer.on('pm:markerdragend pm:vertexadded pm:vertexremoved', changed);
        stop = () => { layer.off(); layer.pm.disable(); };
      }
    }

    if (tool === 'draw') {
      const begin = () => {
        map.pm.enableDraw('Polygon', {
          allowSelfIntersection: false, snappable: false, finishOn: 'dblclick', tooltips: false,
          templineStyle: { color: USER, weight: 3 },
          hintlineStyle: { color: USER, weight: 2.4, dashArray: '6 5' },
          pathOptions: EDITED,
        });
      };
      const started = ({ workingLayer }) => {
        callbacks.current.onPoints(0);
        workingLayer.on('pm:vertexadded', () => callbacks.current.onPoints(countPoints(workingLayer)));
      };
      const created = ({ layer }) => {
        map.removeLayer(layer);
        const polygon = L.polygon(layer.getLatLngs(), EDITED);
        work.clearLayers();
        work.addLayer(polygon);
        tell(polygon, 'manual_vertex_draw');
      };
      map.on('pm:drawstart', started);
      map.on('pm:create', created);
      begin();
      stop = () => { map.off('pm:drawstart', started); map.off('pm:create', created); map.pm.disableDraw(); };
    }

    if (tool === 'freehand') {
      let line = null;
      let points = [];
      map.dragging.disable();
      const down = (e) => {
        points = [e.latlng];
        work.clearLayers();
        callbacks.current.onDraft(null);
        line = L.polyline(points, { ...EDITED, interactive: false, pmIgnore: true }).addTo(work);
      };
      const move = (e) => {
        if (!line) return;
        const last = map.latLngToContainerPoint(points[points.length - 1]);
        if (last.distanceTo(map.latLngToContainerPoint(e.latlng)) < FREEHAND_STEP) return;
        points.push(e.latlng);
        line.setLatLngs(points);
        callbacks.current.onPoints(points.length);
      };
      const up = () => {
        if (!line) return;
        line = null;
        work.clearLayers();
        if (points.length < 3) { callbacks.current.onPoints(0); return; }
        const polygon = L.polygon(points, EDITED);
        work.addLayer(polygon);
        tell(polygon, 'manual_freehand');
      };
      map.on('mousedown', down);
      map.on('mousemove', move);
      map.on('mouseup mouseout', up);
      map.getContainer().classList.add('is-drawing');
      stop = () => {
        map.off('mousedown', down);
        map.off('mousemove', move);
        map.off('mouseup mouseout', up);
        map.dragging.enable();
        map.getContainer().classList.remove('is-drawing');
      };
    }

    return () => { stop(); work.remove(); };
  }, [image, tool, automatic, user]);

  return <div ref={box} className="map" />;
}
