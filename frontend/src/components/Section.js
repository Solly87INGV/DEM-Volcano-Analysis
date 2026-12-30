import React from 'react';
import { metres } from '../format';

const W = 340;

// Height of the ground, in the drawing, between two points of the section.
function groundAt(ground, x) {
  const i = ground.findIndex((p) => p[0] >= x);
  if (i <= 0) return ground[i === 0 ? 0 : ground.length - 1][1];
  const [[x0, y0], [x1, y1]] = [ground[i - 1], ground[i]];
  return y0 + ((x - x0) * (y1 - y0)) / (x1 - x0);
}

// West-east section through the rim in use: ground, rim, and the cavity
// between the rim elevation and the ground.
export default function Section({ section, values, byUser }) {
  if (!section) return null;
  const { distance_m: d, elevation_m: z, rim_m: rim } = section;
  const known = z.filter((v) => v !== null);
  if (known.length < 2) return null;

  const length = d[d.length - 1] - d[0];
  const top = Math.max(...known, values.rim_elevation_m || -Infinity);
  const bottom = Math.min(...known, values.floor_elevation_m ?? Infinity);
  const relief = Math.max(top - bottom, 1);
  const perUnit = length / W; // metres in one unit of the drawing
  const natural = (relief * 1.25) / perUnit;
  const height = natural >= 55 && natural <= 130 ? natural : 100;
  const enlarged = (length / W) / ((relief * 1.25) / height);
  const x = (m) => (m - d[0]) / perUnit;
  const y = (v) => height * 0.08 + ((top - v) / (relief * 1.25)) * height;

  const ground = d.map((m, i) => [x(m), z[i] === null ? null : y(z[i])]).filter((p) => p[1] !== null);
  const line = ground.map((p) => p.map((n) => n.toFixed(1)).join(' ')).join(' L');
  const measured = values.measurable;
  const zr = measured ? y(values.rim_elevation_m) : 0;
  const zf = measured ? y(values.floor_elevation_m) : 0;
  const pairs = [];
  for (let i = 0; i + 1 < rim.length; i += 2) pairs.push([x(rim[i]), x(rim[i + 1])]);
  const color = byUser ? '#C24E00' : '#0072B2';
  const widest = pairs.reduce((a, b) => (b[1] - b[0] > a[1] - a[0] ? b : a), pairs[0]);
  const mid = (widest[0] + widest[1]) / 2;

  let note = 'Lines: where the section crosses the rim.';
  if (measured) {
    note = `Dashed: rim elevation, ${metres(values.rim_elevation_m)} m. Dotted: floor elevation, ${metres(values.floor_elevation_m)} m, taken over the whole area inside the rim.`;
  }
  if (enlarged > 1.15 || enlarged < 0.87) note += ` Heights are drawn ${enlarged.toFixed(1)} times ${enlarged > 1 ? 'larger' : 'their true proportion'}.`;

  return (
    <div>
      <h2 className="block-title">{measured ? 'What is measured, west–east' : 'West–east section'}</h2>
      <svg viewBox={`0 0 ${W} ${height.toFixed(0)}`} role="img" aria-label={note} className="section">
        <path d={`M${ground[0][0].toFixed(1)} ${height} L${line} L${ground[ground.length - 1][0].toFixed(1)} ${height} Z`} fill="#D3D8DC" />
        {measured && pairs.map(([a, b]) => {
          const inside = ground.filter((p) => p[0] > a && p[0] < b);
          const cavity = [[a, groundAt(ground, a)], ...inside, [b, groundAt(ground, b)]].map((p) => `${p[0].toFixed(1)} ${Math.max(p[1], zr).toFixed(1)}`).join(' L');
          return (
            <g key={a}>
              <path d={`M${a.toFixed(1)} ${zr.toFixed(1)} L${cavity} L${b.toFixed(1)} ${zr.toFixed(1)} Z`} fill={byUser ? '#F6C7A6' : '#B3DCF4'} />
              <path d={`M${a.toFixed(1)} ${zr.toFixed(1)} H${b.toFixed(1)}`} className="section-dash" />
              <path d={`M${a.toFixed(1)} ${zf.toFixed(1)} H${b.toFixed(1)}`} className="section-dot" />
            </g>
          );
        })}
        <path d={`M${line}`} className="section-ground" />
        {measured && (
          <path
            className="section-arrow"
            d={`M${mid} ${zr + 3} V${zf - 3} M${mid - 4} ${zr + 9} L${mid} ${zr + 2} L${mid + 4} ${zr + 9} M${mid - 4} ${zf - 9} L${mid} ${zf - 2} L${mid + 4} ${zf - 9}`}
          />
        )}
        {rim.map((m) => <path key={m} d={`M${x(m).toFixed(1)} 0 V${height}`} stroke={color} strokeWidth="2.2" />)}
      </svg>
      <div className="small">{note}</div>
    </div>
  );
}
