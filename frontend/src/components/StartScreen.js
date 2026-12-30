import React, { useEffect, useRef, useState } from 'react';
import { getVolcano, searchVolcanoes } from '../api';
import { DetectorGlyph } from './Glyphs';

const NAMES = {
  slope: 'Slope-based detector',
  contour: 'Elevation contour',
  filling: 'Depression filling',
  adaptive: 'Adaptive contour',
};
// Order in which volume_unified.py uses the detectors of each rim preset
const ORDER = {
  shield: ['slope', 'filling', 'adaptive'],
  continental: ['contour', 'filling'],
  island: ['slope'],
};

// Outline of the crater on the photo of Etna (1500 x 911 px)
const CRATER = 'M643 440 L652 461 L672 474 L702 479 L745 483 L775 486 L805 487 L838 484 L870 477 L893 467 L908 450 L917 430 L918 412 L910 400 L895 392 L860 388 L820 386 L780 385 L740 385 L712 388 L685 396 L662 412 L648 427 Z';

function FileField({ file, onFile, disabled }) {
  const input = useRef(null);
  const [over, setOver] = useState(false);
  const [problem, setProblem] = useState('');

  const take = (chosen) => {
    if (!chosen) return;
    if (!/\.(tiff?|dem)$/i.test(chosen.name)) {
      setProblem(`“${chosen.name}” is not a GeoTIFF. Choose a .tif file.`);
      return;
    }
    setProblem('');
    onFile(chosen);
  };
  const size = file && (file.size > 1e6 ? `${(file.size / 1e6).toFixed(1)} MB` : `${Math.ceil(file.size / 1e3)} kB`);

  return (
    <div
      className="field"
      onDragOver={(e) => { e.preventDefault(); if (!disabled) setOver(true); }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); if (!disabled) take(e.dataTransfer.files[0]); }}
    >
      <div className="field-title">Elevation model</div>
      <input
        ref={input} type="file" accept=".tif,.tiff,.dem" hidden data-testid="dem-file"
        onChange={(e) => { take(e.target.files[0]); e.target.value = ''; }}
      />
      {file ? (
        <div className={`file-card${over ? ' is-over' : ''}`}>
          <svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true" className="glyph">
            <path d="M1 30 L11 9 L15 17 L20 17 L24 7 L33 30 Z" fill="#CBD2D8" stroke="#17212B" strokeWidth="1.6" strokeLinejoin="round" />
          </svg>
          <div className="file-name">
            <strong>{file.name}</strong>
            <span className="muted">GeoTIFF, {size}</span>
          </div>
          {!disabled && <button type="button" className="text-button" onClick={() => input.current.click()}>Change file</button>}
        </div>
      ) : (
        <button type="button" className={`drop${over ? ' is-over' : ''}`} onClick={() => input.current.click()}>
          <strong>Choose a GeoTIFF</strong>
          <span>or drop it here</span>
        </button>
      )}
      {problem && <div className="problem" role="alert">{problem}</div>}
      <div className="hint">Center the tile on the caldera and make it about twice as wide. Tested on 20–31 m grids such as Copernicus GLO-30.</div>
    </div>
  );
}

function VolcanoField({ volcano, onVolcano, disabled }) {
  const [text, setText] = useState(volcano ? volcano.name : '');
  const [found, setFound] = useState(null); // null: not searched yet
  const [active, setActive] = useState(0);
  const [open, setOpen] = useState(false);
  const [problem, setProblem] = useState('');

  useEffect(() => {
    if (!open || text.trim().length < 2) { setFound(null); return undefined; }
    let current = true;
    const timer = setTimeout(() => {
      searchVolcanoes(text)
        .then((list) => {
          if (!current) return;
          setFound(list); setActive(0); setProblem('');
          // a number outside the list is still written in the run record
          if (!list.length && /^\d{6}$/.test(text.trim())) onVolcano({ vnum: text.trim(), unlisted: true });
        })
        .catch((e) => { if (current) setProblem(e.message); });
    }, 160);
    return () => { current = false; clearTimeout(timer); };
    // onVolcano only sets state in the parent
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text, open]);

  const choose = (record) => {
    setText(record.name);
    setOpen(false);
    // the preset comes from the server, which keeps the table of the engine
    getVolcano(record.vnum).then(onVolcano).catch((e) => setProblem(e.message));
  };
  const onKey = (e) => {
    if (e.key === 'Enter') e.preventDefault(); // never starts the run from here
    if (!open || !found || !found.length) return;
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((active + 1) % found.length); }
    if (e.key === 'ArrowUp') { e.preventDefault(); setActive((active + found.length - 1) % found.length); }
    if (e.key === 'Enter') choose(found[active]);
    if (e.key === 'Escape') setOpen(false);
  };

  return (
    <div className="field">
      <label className="field-title" htmlFor="volcano">Volcano <span className="advice">strongly recommended</span></label>
      <div className="search">
        <input
          id="volcano" type="text" className="input" value={text} disabled={disabled} autoComplete="off"
          placeholder="Name or GVP number" role="combobox" aria-expanded={open && !!found}
          aria-controls="volcano-list" aria-autocomplete="list"
          onChange={(e) => { setText(e.target.value); setOpen(true); onVolcano(null); }}
          onFocus={() => { if (!volcano) setOpen(true); }}
          onBlur={() => setOpen(false)}
          onKeyDown={onKey}
        />
        {open && found && (
          <ul className="search-list" id="volcano-list" role="listbox">
            {found.map((r, i) => (
              <li
                key={r.vnum} role="option" aria-selected={i === active} className={i === active ? 'is-active' : ''}
                onMouseDown={(e) => { e.preventDefault(); choose(r); }} onMouseEnter={() => setActive(i)}
              >
                <strong>{r.name}</strong>
                <span className="muted">{r.primary_volcano_type}, {r.country}, {r.vnum}</span>
              </li>
            ))}
            {!found.length && <li className="muted">No volcano with this name or number.</li>}
          </ul>
        )}
      </div>
      {problem && <div className="problem" role="alert">{problem}</div>}
      {volcano && volcano.unlisted ? (
        <div className="hint">{volcano.vnum} is not in the GVP list of the app. It is recorded, but type and location stay unknown.</div>
      ) : volcano ? (
        <div className="volcano-line">
          <strong>{volcano.primary_volcano_type}</strong>
          <span className="muted">{volcano.region}</span>
          <span className="muted">GVP {volcano.vnum}</span>
        </div>
      ) : (
        <div className="hint">The type chooses the detectors, the location tells them where to look.</div>
      )}
    </div>
  );
}

function Plan({ volcano }) {
  if (!volcano || volcano.unlisted) {
    return (
      <div className="field">
        <div className="field-title">What the app will try</div>
        <div className="hint">
          Without a known volcano the app tries only an elevation contour: depression filling needs the location.
        </div>
      </div>
    );
  }
  const preset = volcano.preset_hint || {};
  const order = ORDER[preset.matched ? preset.rim_preset : 'continental'] || ORDER.continental;
  return (
    <div className="field">
      <div className="field-title">What the app will try</div>
      <div className="plan">
        {order.map((d, i) => (
          <React.Fragment key={d}>
            {i > 0 && (
              <svg width="20" height="12" viewBox="0 0 20 12" aria-hidden="true" className="glyph">
                <path d="M0 6 H17 M12 1.5 L18 6 L12 10.5" fill="none" stroke="#55626E" strokeWidth="1.6" />
              </svg>
            )}
            <div className={`plan-step${order.length > 2 ? ' is-narrow' : ''}`}><DetectorGlyph detector={d} /><span>{NAMES[d]}</span></div>
          </React.Fragment>
        ))}
      </div>
      <div className="hint">
        {order.length > 1 && 'Each one runs only if the one before it is rejected.'}
        {!preset.matched && ' This type has no settings of its own: those of stratovolcanoes and calderas are used.'}
      </div>
    </div>
  );
}

export default function StartScreen({ onStart, onEdit, busy, error }) {
  const [file, setFile] = useState(null);
  const [volcano, setVolcano] = useState(null);
  const known = volcano && !volcano.unlisted;

  return (
    <main className="main">
      <form
        className="start-panel" aria-label="New measurement"
        onSubmit={(e) => { e.preventDefault(); if (file && !busy) onStart(file, volcano); }}
      >
        <h2 className="panel-title">New measurement</h2>
        <FileField file={file} onFile={(f) => { setFile(f); onEdit(); }} disabled={!!busy} />
        <VolcanoField volcano={volcano} onVolcano={setVolcano} disabled={!!busy} />
        <Plan volcano={volcano} />
        <div className="start-action">
          {error && <div className="problem" role="alert">{error}</div>}
          <button type="submit" className={`button ${known || !file ? 'is-app' : 'is-plain'} is-large`} disabled={!file || !!busy}>
            {busy ? 'Working…' : known || !file ? 'Find the rim' : 'Find the rim without a known volcano'}
          </button>
        </div>
      </form>

      <section className="hero">
        <img src="/images/ingv_Etna.jpg" alt="Summit craters of Mount Etna, with a steaming open crater in the foreground" />
        <svg viewBox="0 0 1500 911" preserveAspectRatio="xMidYMid slice" aria-hidden="true" className={busy ? 'is-tracing' : ''}>
          <path d={CRATER} pathLength="100" className="crater-halo" />
          <path d={CRATER} pathLength="100" className="crater-line" />
        </svg>
        <div className="hero-text">
          {busy ? (
            <div role="status">
              <h1>{busy.title}</h1>
              <p className="hero-wait">{busy.text}</p>
            </div>
          ) : (
            <>
              <h1>The app proposes a rim.<br />You have the last word.</h1>
              <div className="hero-steps">
                <div className="by-app"><strong>The app finds the rim</strong><br />and measures the depression inside it.</div>
                <div className="by-user"><strong>You check it on the relief</strong><br />and redraw it where it is wrong.</div>
                <div className="by-app"><strong>The app measures again</strong><br />with the same definitions.</div>
              </div>
            </>
          )}
        </div>
      </section>
    </main>
  );
}
