import React, { useRef } from 'react';
import { ToolGlyph } from './Glyphs';

const TOOLS = [
  ['move', 'Move the points', 'Start from the rim on the map'],
  ['draw', 'Draw point by point', 'Click along the rim, double-click to close'],
  ['freehand', 'Trace freehand', 'Hold the button and follow the rim'],
  ['import', 'Import a GeoJSON file', 'One polygon, longitude and latitude'],
];

export default function EditPanel({ name, hasAutomatic, hasRim, tool, onTool, onFile, ready, busy, problem, onSave, onDiscard }) {
  const input = useRef(null);
  return (
    <section className="edit-panel" aria-label="Correct the rim">
      <div>
        <h1 className="edit-title">{hasRim ? 'Correct the rim' : 'Draw the rim'}</h1>
        <div>{name}.{hasAutomatic && ' The automatic rim is kept and can be restored at any time.'}</div>
      </div>
      <div className="tools">
        {TOOLS.filter(([key]) => key !== 'move' || hasRim).map(([key, title, text]) => (
          <button
            key={key} type="button" className={`tool${tool === key ? ' is-on' : ''}`} aria-pressed={tool === key} disabled={busy}
            onClick={() => (key === 'import' ? input.current.click() : onTool(key))}
          >
            <ToolGlyph tool={key} />
            <span><strong>{title}</strong><span>{text}</span></span>
          </button>
        ))}
        <input
          ref={input} type="file" accept=".geojson,.json" hidden data-testid="rim-file"
          onChange={(e) => { const f = e.target.files[0]; e.target.value = ''; if (f) onFile(f); }}
        />
      </div>
      {tool === 'move' && (
        <div className="small">Drag a point to move it. Drag a midpoint to add one. Right-click a point to remove it.</div>
      )}
      <div className="panel-end">
        {problem && <div className="problem" role="alert">{problem}</div>}
        <button type="button" className="button is-user" disabled={!ready || busy} onClick={onSave}>
          {busy ? 'Measuring…' : hasRim ? 'Save and measure again' : 'Save and measure'}
        </button>
        <button type="button" className="button is-plain" disabled={busy} onClick={onDiscard}>Discard my changes</button>
      </div>
    </section>
  );
}
