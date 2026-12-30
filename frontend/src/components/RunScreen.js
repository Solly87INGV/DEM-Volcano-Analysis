import React, { useCallback, useEffect, useState } from 'react';
import { getOutput, getSummary, measure, removeRim, saveRim } from '../api';
import { decimal, metres } from '../format';
import { validateImportedRim } from '../rimImport';
import { DetectorGlyph, WarningGlyph } from './Glyphs';
import EditPanel from './EditPanel';
import RimMap from './RimMap';
import Section from './Section';
import TerrainMaps from './TerrainMaps';
import Values from './Values';

const VERDICT = { accepted: 'Accepted', rejected: 'Rejected', not_found: 'Nothing found' };

const missing = (promise) => promise.catch((e) => { if (e.status === 404) return null; throw e; });

async function loadRun(id) {
  const [summary, preview] = await Promise.all([getSummary(id), getOutput(id, 'dem_preview.json')]);
  const mayHaveUserRim = summary.current.source === 'user' || summary.needs_measuring;
  const [automatic, user] = await Promise.all([
    missing(getOutput(id, 'caldera_rim_auto.geojson')),
    mayHaveUserRim ? missing(getOutput(id, 'caldera_rim_edited.geojson')) : null,
  ]);
  return { summary, bounds: preview.bounds, automatic, user };
}

function Detection({ detection, unlisted }) {
  if (!detection) {
    return <div className="small">This run was corrected with an earlier version, which did not keep the automatic result.</div>;
  }
  return (
    <>
      {detection.steps.map((s) => (
        <div className="detector" key={s.detector}>
          <DetectorGlyph detector={s.detector} />
          <div>
            <strong>{s.name}</strong>
            <div className="small">
              <strong className={s.verdict === 'accepted' ? 'is-accepted' : ''}>{VERDICT[s.verdict]}.</strong> {s.text}
            </div>
          </div>
        </div>
      ))}
      <div className="outcome">{detection.outcome}</div>
      {!detection.from_gvp_type && (
        <div className="small">
          {unlisted ? `The number ${unlisted} is not in the GVP list of the app: ` : 'No type of volcano was available: '}general settings were used.
        </div>
      )}
    </>
  );
}

function Notice({ values, byUser }) {
  if (!values.rim_found) {
    return (
      <div className="warning" role="alert">
        <WarningGlyph />
        <div><strong>The app found no rim</strong>Draw it on the relief or import it, then measure.</div>
      </div>
    );
  }
  if (!values.measurable) {
    return (
      <div className="warning" role="alert">
        <WarningGlyph />
        <div>
          <strong>This rim does not enclose a measurable depression</strong>
          Do not use it as a caldera measurement. {byUser ? 'Check where it runs' : 'Correct the rim'} and measure again.
        </div>
      </div>
    );
  }
  if (byUser) return null;
  return (
    <div className="notice">
      <strong>{values.partial_rim ? 'Only part of the wall was found' : 'The rim encloses a depression'}</strong>
      {values.partial_rim ? 'Check this rim with particular care.' : 'This alone does not make it the right one. Only you can tell, on the relief.'}
    </div>
  );
}

function Edifice({ edifice }) {
  return (
    <details className="edifice">
      <summary>{edifice.reliable ? 'The whole volcano' : 'The whole volcano: not reliable in this tile'}</summary>
      {edifice.reliable ? (
        <dl>
          <div><dt>Base area</dt><dd>{decimal(edifice.base_area_km2)} km²</dd></div>
          <div><dt>Height</dt><dd>{metres(edifice.height_m)} m</dd></div>
          <div><dt>Volume, about</dt><dd>{decimal(edifice.volume_km3)} km³</dd></div>
          <p className="small">A first-order estimate: a truncated cone between the base and the rim.</p>
        </dl>
      ) : (
        <p className="small">No closed base was found, so base area and volume of the volcano are not shown.</p>
      )}
    </details>
  );
}

export default function RunScreen({ runId }) {
  const [run, setRun] = useState(null);
  const [version, setVersion] = useState(0); // grows after each measurement
  const [problem, setProblem] = useState('');
  const [view, setView] = useState('relief');
  const [tool, setTool] = useState(null); // null: not editing
  const [draft, setDraft] = useState(null);
  const [points, setPoints] = useState(0);
  const [busy, setBusy] = useState(false);
  const [kept, setKept] = useState(false);

  const load = useCallback(async () => {
    const next = await loadRun(runId);
    setRun(next);
    setVersion(Date.now());
  }, [runId]);

  useEffect(() => {
    let current = true;
    loadRun(runId)
      .then((next) => { if (current) { setRun(next); setVersion(Date.now()); } })
      .catch((e) => { if (current) setProblem(e.message); });
    return () => { current = false; };
  }, [runId]);

  if (!run) {
    return (
      <main className="main is-empty">
        {problem ? <div className="problem" role="alert">{problem}</div> : <div role="status">Opening the run…</div>}
      </main>
    );
  }

  const { summary, automatic, user, bounds } = run;
  const { volcano, dem, current } = summary;
  const byUser = current.source === 'user';
  const name = volcano.name || (dem.file || 'Unnamed volcano').replace(/\.(tiff?|dem)$/i, '');
  const editing = tool !== null;

  const edit = () => {
    setProblem(''); setDraft(null); setPoints(0); setView('relief');
    setTool('draw');
  };
  const pickTool = (next) => { setProblem(''); setDraft(null); setPoints(0); setTool(next); };
  const discard = () => { setTool(null); setDraft(null); setProblem(''); };

  const importFile = async (file) => {
    try {
      let content;
      try { content = JSON.parse(await file.text()); } catch { throw new Error('The file is not valid JSON.'); }
      const feature = validateImportedRim(content, bounds);
      // the coordinates go to the engine as they are in the file
      pickTool('import');
      setPoints(feature.geometry.coordinates[0].length - 1);
      setDraft({
        points: feature.geometry.coordinates[0].length - 1,
        feature: {
          type: 'Feature',
          geometry: feature.geometry,
          properties: { ...(feature.properties || {}), rim_edit_method: undefined, import_method: 'geojson_file', import_file_name: file.name, imported_at: new Date().toISOString() },
        },
      });
    } catch (e) {
      setProblem(`${file.name}: ${e.message}`);
    }
  };

  const work = async (action) => {
    setBusy(true);
    setProblem('');
    try {
      await action();
      await load();
      setTool(null);
      setDraft(null);
      setKept(false);
    } catch (e) {
      setProblem(e.message);
    } finally {
      setBusy(false);
    }
  };

  const save = () => work(async () => {
    await saveRim(runId, draft.feature);
    try {
      await measure(runId);
    } catch (e) {
      // the run goes back to the rim its values belong to
      if (byUser && user) await saveRim(runId, user); else await removeRim(runId);
      throw e;
    }
  });
  const restore = () => work(async () => { await removeRim(runId); await measure(runId); });
  const measureNow = () => work(() => measure(runId));

  const legend = editing
    ? [automatic && ['auto-dash', 'Automatic rim'], ['user', 'Your rim']]
    : [automatic && [user ? 'auto-dash' : 'auto', 'Automatic rim'], user && ['user', 'Your rim'], volcano.location_lonlat && ['seed', 'GVP location']];

  const tip = {
    draw: draft ? 'Rim closed. Save it, or choose a tool to start over.' : points < 3 ? 'Click on the rim to place the first points.' : `${points} points. Double-click to close the rim.`,
    freehand: draft ? 'Rim closed. Trace again to replace it.' : 'Hold the mouse button and follow the rim.',
    move: draft ? `${points} points, changed.` : `${points} points. Move the ones that are off the rim.`,
    import: `${points} points from the file. Check them on the relief.`,
  }[tool];

  return (
    <main className={`main${editing ? ' is-editing' : ''}`}>
      {editing ? (
        <EditPanel
          name={name} hasAutomatic={!!automatic} hasRim={!!(automatic || user)} tool={tool} onTool={pickTool} onFile={importFile}
          ready={!!draft} busy={busy} problem={problem} onSave={save} onDiscard={discard}
        />
      ) : (
        <section className="run-panel" aria-label="Run">
          <div className="run-info">
            <div>
              <h1 className={`run-name${name.length > 20 ? ' is-long' : ''}`}>{name}</h1>
              {volcano.type && <div>{volcano.type}, {volcano.region}</div>}
              {volcano.gvp_number && <div className="muted">GVP {volcano.gvp_number}</div>}
              <div className="muted">{dem.file}, {dem.columns} × {dem.rows} cells of {decimal(dem.cell_m).replace(/\.?0+$/, '')} m</div>
            </div>
            <div className="detection">
              <h2 className="block-title app-ink">How the app searched for the rim</h2>
              <Detection detection={summary.detection} unlisted={summary.gvp_number_unknown} />
            </div>
          </div>
          <div className="user-box">
            {problem && <div className="problem" role="alert">{problem}</div>}
            {summary.needs_measuring ? (
              <>
                <h2>The rim has changed</h2>
                <div>It was saved after the last measurement. Measure again to update the values.</div>
                <button type="button" className="button is-user" disabled={busy} onClick={measureNow}>{busy ? 'Measuring…' : 'Measure again'}</button>
              </>
            ) : byUser ? (
              <>
                <h2>Your rim is in use</h2>
                <div>{current.rim ? `${current.rim.text}, ${current.rim.points} points.` : 'Supplied by the user.'}</div>
                <button type="button" className="button is-user-line" disabled={busy} onClick={edit}>Edit it again</button>
                <button type="button" className="button is-plain" disabled={busy} onClick={restore}>{busy ? 'Measuring…' : 'Restore the automatic rim'}</button>
              </>
            ) : !current.values.rim_found ? (
              <>
                <h2>Your turn: draw the rim</h2>
                <div>Follow the rim of the structure you want to measure.</div>
                <button type="button" className="button is-user" onClick={edit}>Draw the rim</button>
              </>
            ) : kept ? (
              <>
                <h2>You kept the automatic rim</h2>
                <div>{current.values.measurable ? 'The values can be used.' : 'Its values are not a caldera measurement.'}</div>
                <button type="button" className="button is-user-line" onClick={edit}>Correct it after all</button>
              </>
            ) : (
              <>
                <h2>Your turn: check the rim</h2>
                <div>Does the line follow the rim of the structure you want to measure?</div>
                {current.values.measurable ? (
                  <>
                    <button type="button" className="button is-user" onClick={() => setKept(true)}>Yes, keep this rim</button>
                    <button type="button" className="button is-user-line" onClick={edit}>No, correct the rim</button>
                  </>
                ) : (
                  <>
                    <button type="button" className="button is-user" onClick={edit}>No, correct the rim</button>
                    <button type="button" className="button is-user-line" onClick={() => setKept(true)}>Yes, keep this rim</button>
                  </>
                )}
              </>
            )}
          </div>
        </section>
      )}

      <section className="stage" aria-label="Map">
        <RimMap
          image={`/outputs/${runId}/dem_preview.png`} bounds={bounds} automatic={automatic} user={user} seed={volcano.location_lonlat}
          tool={tool} imported={tool === 'import' && draft ? draft.feature : null} onDraft={setDraft} onPoints={setPoints}
        />
        {view === 'terrain' && <TerrainMaps runId={runId} version={version} />}
        {view === 'relief' && (
          <div className="legend">
            {legend.filter(Boolean).map(([kind, text]) => <span key={kind}><i className={`key-${kind}`} />{text}</span>)}
          </div>
        )}
        {editing && <div className="tip" role="status">{busy ? 'Measuring with your rim…' : tip}</div>}
        {!editing && (
          <div className="view-switch">
            <button type="button" aria-pressed={view === 'relief'} onClick={() => setView('relief')}>Relief</button>
            <button type="button" aria-pressed={view === 'terrain'} onClick={() => setView('terrain')}>Terrain maps</button>
          </div>
        )}
      </section>

      {!editing && (
        <section className="values-panel" aria-label="Values">
          <div className="values-body">
            <Notice values={current.values} byUser={byUser} />
            <Values current={current} automatic={summary.automatic} />
            {!summary.needs_measuring && <Section section={summary.section} values={current.values} byUser={byUser} />}
            <Edifice edifice={summary.edifice} />
          </div>
          <div className="panel-end">
            {summary.needs_measuring ? (
              <div className="small">Measure again to open the report.</div>
            ) : (
              <a className={`button ${byUser || kept ? 'is-app' : 'is-plain'}`} href={`/api/report/${runId}?v=${version}`} target="_blank" rel="noreferrer">Open the PDF report</a>
            )}
            <div className="downloads">
              <a href={`/api/metrics/${runId}?format=csv`}>Values<br />CSV</a>
              <a href={`/api/metrics/${runId}?format=json`}>Run record<br />JSON</a>
              {(byUser || automatic) && (
                <a href={`/outputs/${runId}/${byUser ? 'caldera_rim_edited' : 'caldera_rim_auto'}.geojson`} download={`rim_${name.replace(/[^A-Za-z0-9]+/g, '_')}.geojson`}>Rim<br />GeoJSON</a>
              )}
            </div>
          </div>
        </section>
      )}
    </main>
  );
}
