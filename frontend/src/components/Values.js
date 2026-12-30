import React from 'react';
import { decimal, metres } from '../format';

const ROWS = [
  ['Area', 'km²', '', (v) => decimal(v.area_km2)],
  ['Equivalent diameter', 'km', '', (v) => decimal(v.equivalent_diameter_km)],
  ['Depth', 'm', 'rim P90 to floor P5', (v) => metres(v.depth_m), true],
  ['Maximum depth', 'm', 'highest to lowest', (v) => metres(v.depth_max_min_m), true],
  ['Caldera volume', 'km³', 'below the rim elevation', (v) => decimal(v.volume_km3), true],
];

function Cell({ values, read, needsDepression, unit, dim }) {
  if (!values.rim_found) return <td className="value is-missing">no rim</td>;
  if (needsDepression && !values.measurable) return <td className="value is-missing">not measurable</td>;
  return <td className={`value${dim ? ' is-dim' : ''}`}>{read(values)}{unit && <span> {unit}</span>}</td>;
}

export default function Values({ current, automatic }) {
  const compare = current.source === 'user' && automatic;
  const showSpill = !compare && current.values.volume_to_spill_km3;
  return (
    <table className={`values${compare ? ' is-comparison' : ''}`}>
      <thead>
        <tr>
          <th scope="col">{compare ? 'Before and after' : 'Values'}</th>
          {compare && <th scope="col" className="app-ink">Automatic</th>}
          <th scope="col" className={current.source === 'user' ? 'user-ink' : 'app-ink'}>
            {current.source === 'user' ? 'Your rim' : 'Automatic rim'}
          </th>
        </tr>
      </thead>
      <tbody>
        {ROWS.map(([title, unit, note, read, needsDepression]) => (
          <tr key={title}>
            <th scope="row">
              {title}
              {(note || compare) && <span>{compare ? unit : ''}{compare && note ? ', ' : ''}{note}</span>}
            </th>
            {compare && <Cell values={automatic} read={read} needsDepression={needsDepression} dim />}
            <Cell values={current.values} read={read} needsDepression={needsDepression} unit={compare ? '' : unit} />
          </tr>
        ))}
        {showSpill && (
          <tr>
            <th scope="row">Volume to the outlet<span>up to the lowest point of the rim</span></th>
            <td className="value">{decimal(current.values.volume_to_spill_km3)}<span> km³</span></td>
          </tr>
        )}
      </tbody>
    </table>
  );
}
