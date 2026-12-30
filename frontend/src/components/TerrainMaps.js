import React, { useEffect, useState } from 'react';
import { getOutput } from '../api';

export default function TerrainMaps({ runId, version }) {
  const [maps, setMaps] = useState(null);
  const [index, setIndex] = useState(0);
  const [problem, setProblem] = useState('');

  useEffect(() => {
    let current = true;
    Promise.all([getOutput(runId, 'analysis_images.json'), getOutput(runId, 'volume_results.json').catch(() => null)])
      .then(([terrain, results]) => {
        if (!current) return;
        const list = terrain.images.map((m) => ({ file: m.filename, titles: m.titles, notes: m.descriptions }));
        ((results && results.images) || []).forEach((file) => {
          list.push({ file, titles: ['Base of the volcano', 'Rim'], notes: ['The outline used to search for the rim.', 'The rim in use on the elevations.'] });
        });
        setMaps(list);
      })
      .catch(() => { if (current) setProblem('The terrain maps of this run are not available.'); });
    return () => { current = false; };
  }, [runId, version]);

  if (problem) return <div className="terrain"><p className="terrain-empty">{problem}</p></div>;
  if (!maps) return <div className="terrain" />;
  const map = maps[index];
  return (
    <div className="terrain">
      <div className="terrain-tabs" role="tablist" aria-label="Terrain maps">
        {maps.map((m, i) => (
          <button key={m.file} type="button" role="tab" aria-selected={i === index} className={i === index ? 'is-on' : ''} onClick={() => setIndex(i)}>
            {m.titles.join(' and ').replace('Amplified and Smoothed Curvature and Logarithmic Amplified Gaussian Curvature', 'Curvature')}
          </button>
        ))}
      </div>
      <a href={`/outputs/${runId}/${map.file}?v=${version}`} target="_blank" rel="noreferrer" className="terrain-image" title="Open the image at full size">
        <img src={`/outputs/${runId}/${map.file}?v=${version}`} alt={map.titles.join(' and ')} />
      </a>
      <ul className="terrain-notes">
        {map.titles.map((t, i) => <li key={t}><strong>{t}.</strong> {map.notes[i]}</li>)}
      </ul>
    </div>
  );
}
