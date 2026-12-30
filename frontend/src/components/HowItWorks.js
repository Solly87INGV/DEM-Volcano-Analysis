import React, { useEffect, useRef, useState } from 'react';
import { APP_VERSION, CITE_URL, ENGINE_VERSION, SOURCE_URL } from '../version';
import { DetectorGlyph, ToolGlyph } from './Glyphs';

const DETECTORS = [
  ['slope', 'Slope-based detector', 'Looks for the wall of the caldera: the steepest cells near the summit, joined into one region.'],
  ['contour', 'Elevation contour', 'Takes the contour at 80% of the highest elevation of the DEM, the one closest to the GVP location. An adaptive version scans from 80% to 96%.'],
  ['filling', 'Depression filling', 'Fills the closed depressions of the DEM and tests the one that contains the GVP location on depth, area and shape.'],
];

const TOOLS = [['move', 'Move the points'], ['draw', 'Draw point by point'], ['freehand', 'Trace freehand'], ['import', 'Import a GeoJSON file']];

const TERMS = [
  ['Rim elevation', '90th percentile of the elevations in a ring three cells wide, just outside the rim.'],
  ['Floor elevation', '5th percentile of the elevations inside the rim.'],
  ['Depth', 'Rim elevation minus floor elevation. Use it to compare volcanoes measured with MorphoVolc.'],
  ['Maximum depth', 'Highest cell of the ring minus lowest cell inside the rim. Use it to compare with published depths, which often refer to these two points.'],
  ['Caldera volume', 'Space between the ground and the horizontal plane at the rim elevation, inside the rim.'],
];

const LIMITS = [
  ['The rim is an interpretation.', 'It weighs on the volume more than on the area. Say how it was obtained when you use the values.'],
  ['The volume is the present cavity.', 'It leaves out lavas, domes, sediments and water that fill the caldera. It is neither a collapse nor an erupted volume.'],
  ['The search was tuned on 23 volcanoes and on cells of 20–31 m.', 'On other volcanoes or resolutions the automatic rim is untested. A rim that you supply can still be measured.'],
  ['The DEM must be wider than the caldera.', 'As a guide, a tile about twice as wide as the caldera, centred on it.'],
];

const ARTICLE = 'Solinas, M., Gentili, C., Musacchio, M., Silvestri, M., Buongiorno, M.F., Falcone, S., 2026. MorphoVolc: an open-source workflow for DEM-based morphometry and volume estimation of volcanic edifices. Applied Computing and Geosciences 31, 100399.';
const VERSION = `MorphoVolc 2.0, version ${APP_VERSION} (detection engine ${ENGINE_VERSION}).`;

// What the values refer to, on a schematic caldera
function Definitions() {
  return (
    <svg viewBox="0 0 640 214" className="how-figure" role="img" aria-label="Section of a caldera: rim elevation, floor elevation, depth and volume">
      <path d="M184 62 L212 148 L236 160 H372 L402 146 L440 62 Z" fill="#B3DCF4" />
      <path d="M0 196 L60 160 L128 104 L172 66 L184 58 L212 148 L236 160 H372 L402 146 L440 50 L456 56 L520 112 L580 160 L640 190 V214 H0 Z" fill="#D3D8DC" />
      <path d="M0 196 L60 160 L128 104 L172 66 L184 58 L212 148 L236 160 H372 L402 146 L440 50 L456 56 L520 112 L580 160 L640 190" className="section-ground" />
      <path d="M150 62 H484" className="section-dash" />
      <path d="M206 158 H456" className="section-dot" />
      <path d="M184 30 V72 M440 30 V72" stroke="#0072B2" strokeWidth="3.4" strokeLinecap="round" />
      <path className="section-arrow" d="M276 66 V154 M271 73 L276 65 L281 73 M271 147 L276 155 L281 147" />
      <g className="how-labels">
        <text x="184" y="20" textAnchor="middle" fill="#00649C">Rim</text>
        <text x="440" y="20" textAnchor="middle" fill="#00649C">Rim</text>
        <text x="288" y="116">Depth</text>
        <text x="346" y="116">Volume</text>
        <text x="490" y="67">Rim elev.</text>
        <text x="462" y="163">Floor elev.</text>
      </g>
    </svg>
  );
}

function Citation() {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(`${ARTICLE} ${CITE_URL}\n${VERSION} ${SOURCE_URL}`);
      setCopied(true);
    } catch { setCopied(false); }
  };
  return (
    <>
      <p>Give the article and the version that you used.</p>
      <blockquote>
        {ARTICLE} <a href={CITE_URL} target="_blank" rel="noreferrer">{CITE_URL.replace('https://', '')}</a>
      </blockquote>
      <blockquote>
        {VERSION} <a href={SOURCE_URL} target="_blank" rel="noreferrer">{SOURCE_URL.replace('https://', '')}</a>
      </blockquote>
      <p className="muted">
        The article describes the first version. Version 2.0 finds the rim and measures depth and volume in a different way, explained on this page.
      </p>
      {navigator.clipboard && (
        <button type="button" className="button is-plain how-copy" onClick={copy}>{copied ? 'Copied' : 'Copy both references'}</button>
      )}
    </>
  );
}

// Opens over the app, so that a run or a correction in progress is not lost.
// `at` is null (closed), 'top' or 'cite'.
export default function HowItWorks({ at, onClose }) {
  const box = useRef(null);
  const cite = useRef(null);

  useEffect(() => {
    if (!at) return;
    if (!box.current.open) box.current.showModal();
    if (at === 'cite') cite.current.scrollIntoView();
    else box.current.scrollTop = 0;
  }, [at]);

  if (!at) return null;
  return (
    <dialog
      ref={box} className="how" aria-label="How it works" onClose={onClose}
      onClick={(e) => { if (e.target === box.current) box.current.close(); }}
    >
      <div className="how-bar">
        <h1>How it works</h1>
        <button type="button" className="button is-plain" onClick={() => box.current.close()}>Close</button>
      </div>
      <div className="how-body">
        <p className="how-lead">MorphoVolc measures the area, depth and volume of a caldera or summit crater on a digital elevation model. The result depends on where the rim is, so the app proposes one and you have the last word.</p>

        <ol className="how-steps">
          <li className="by-app"><strong>The app proposes a rim</strong>It tries its detectors in order, tests each outline on the DEM and tells you what it accepted or rejected, and why.</li>
          <li className="by-user"><strong>You check it</strong>Look at the line on the relief. Keep it, or correct it: move the points, draw, trace freehand or import a GeoJSON file.</li>
          <li className="by-app"><strong>The measurement is repeated</strong>Every rim, automatic or yours, is measured with the same definitions. The automatic one is kept and can be restored.</li>
        </ol>

        <h2>Finding the rim</h2>
        <p>The number of the volcano in the list of the Global Volcanism Program (GVP) does two things: its type selects the detectors and its location tells them where to look. Without it, the app uses general settings and some detectors cannot work.</p>
        <div className="how-detectors">
          {DETECTORS.map(([key, name, text]) => (
            <div key={key}><DetectorGlyph detector={key} /><strong>{name}</strong><span>{text}</span></div>
          ))}
        </div>
        <p>When no outline passes the tests, the app shows the first one and says so. This often happens with open calderas, calderas filled by a cone or a dome, and small craters. Then the rim is up to you.</p>
        <div className="how-tools">
          {TOOLS.map(([key, name]) => <span key={key}><ToolGlyph tool={key} />{name}</span>)}
        </div>

        <h2>What is measured</h2>
        <Definitions />
        <dl className="how-terms">
          {TERMS.map(([term, text]) => <div key={term}><dt>{term}</dt><dd>{text}</dd></div>)}
        </dl>

        <h2>Before using the values</h2>
        <ul className="how-limits">
          {LIMITS.map(([title, text]) => <li key={title}><strong>{title}</strong> {text}</li>)}
        </ul>

        <h2 ref={cite}>How to cite</h2>
        <Citation />

        <h2>Going further</h2>
        <p>Installation, output files and the API are described with the <a href={SOURCE_URL} target="_blank" rel="noreferrer">source code of this version</a>.</p>
      </div>
    </dialog>
  );
}
