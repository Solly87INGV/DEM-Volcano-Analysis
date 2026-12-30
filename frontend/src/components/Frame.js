import React from 'react';
import { APP_VERSION, CITE_URL, ENGINE_VERSION, REPO_URL } from '../version';

export function Header({ onNew }) {
  return (
    <header className="header">
      <img src="/images/INGV_white.png" alt="INGV" className="header-logo" />
      <div className="header-line" />
      <div className="header-title">MorphoVolc 2.0</div>
      <div className="header-sub">Caldera rim, depth and volume from a DEM</div>
      <nav className="header-nav">
        <a className="header-link" href={`${REPO_URL}#readme`} target="_blank" rel="noreferrer">How it works</a>
        {onNew && <button type="button" className="header-new" onClick={onNew}>New measurement</button>}
      </nav>
    </header>
  );
}

export function Footer() {
  return (
    <footer className="footer">
      <img src="/images/INGV_footer_white.png" alt="Istituto Nazionale di Geofisica e Vulcanologia" className="footer-logo" />
      <span>© 2026 INGV, MIT license</span>
      <span>Version {APP_VERSION}, detection engine {ENGINE_VERSION}</span>
      <nav className="footer-nav">
        <a href={REPO_URL} target="_blank" rel="noreferrer">Source code</a>
        <a href={CITE_URL} target="_blank" rel="noreferrer">How to cite</a>
      </nav>
    </footer>
  );
}
