import React, { useCallback, useEffect, useRef, useState } from 'react';
import { getStatus, getSummary, measure, pause, startRun } from './api';
import { Footer, Header } from './components/Frame';
import HowItWorks from './components/HowItWorks';
import RunScreen from './components/RunScreen';
import StartScreen from './components/StartScreen';

const PREPARING = { title: 'Preparing the relief', text: 'The elevation model is projected in metres and the terrain maps are drawn.' };
const SEARCHING = { title: 'Searching for the rim', text: 'The detectors are tried in order, then the depression is measured.' };

// ?run=<id>; ?processId=<id> is the address used up to v0.5.3
const runInAddress = () => {
  const query = new URLSearchParams(window.location.search);
  const id = query.get('run') || query.get('processId') || '';
  return /^[A-Za-z0-9_-]+$/.test(id) ? id : null;
};

// Takes a run to its results, from whatever point it has reached.
async function finishRun(id, show, isCurrent) {
  let lost = 0;
  while (isCurrent()) {
    let state;
    try {
      // eslint-disable-next-line no-await-in-loop
      state = await getStatus(id);
      lost = 0;
    } catch (e) {
      lost += 1;
      if (e.status === 404) throw new Error('This run does not exist on this computer.');
      if (lost > 5) throw e;
      state = { status: 'processing' };
    }
    if (state.status === 'failed') throw new Error(state.error);
    if (state.status === 'completed' && !state.measuring) {
      try {
        // eslint-disable-next-line no-await-in-loop
        await getSummary(id);
        return;
      } catch (e) {
        if (e.status !== 404) throw e;
      }
      show(SEARCHING);
      try {
        // eslint-disable-next-line no-await-in-loop
        await measure(id);
        return;
      } catch (e) {
        if (e.status !== 409) throw e; // 409: another window is measuring it
      }
    }
    show(state.measuring ? SEARCHING : PREPARING);
    // eslint-disable-next-line no-await-in-loop
    await pause(1200);
  }
}

export default function App() {
  const [runId, setRunId] = useState(null); // run with results, on screen
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState('');
  const [how, setHow] = useState(null); // null, 'top' or 'cite'
  const job = useRef(0);

  const follow = useCallback(async (getId, first) => {
    job.current += 1;
    const mine = job.current;
    const isCurrent = () => job.current === mine;
    const show = (message) => { if (isCurrent()) setBusy(message); };
    setError('');
    show(first);
    try {
      const id = await getId();
      if (!isCurrent()) return;
      window.history.replaceState({}, '', `/?run=${id}`);
      await finishRun(id, show, isCurrent);
      if (isCurrent()) setRunId(id);
    } catch (e) {
      if (!isCurrent()) return;
      setError(e.message);
      window.history.replaceState({}, '', '/');
    } finally {
      if (isCurrent()) setBusy(null);
    }
  }, []);

  useEffect(() => {
    const id = runInAddress();
    if (id) follow(async () => id, { title: 'Opening the run', text: 'Its results are being read.' });
    return () => { job.current += 1; };
  }, [follow]);

  const reset = () => {
    job.current += 1;
    window.history.replaceState({}, '', '/');
    setRunId(null);
    setBusy(null);
    setError('');
  };

  return (
    <div className="app">
      <Header onNew={runId || busy ? reset : null} onHow={() => setHow('top')} />
      {runId ? (
        <RunScreen key={runId} runId={runId} />
      ) : (
        <StartScreen busy={busy} error={error} onEdit={() => setError('')} onStart={(file, volcano) => follow(() => startRun(file, volcano && volcano.vnum), PREPARING)} />
      )}
      <Footer onCite={() => setHow('cite')} />
      <HowItWorks at={how} onClose={() => setHow(null)} />
    </div>
  );
}
