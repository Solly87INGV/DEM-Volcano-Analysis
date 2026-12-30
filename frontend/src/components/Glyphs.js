import React from 'react';

// Small sections of a volcano, one for each detector, as in Figure 1 of the article.
const EDIFICE = 'M2 30 L18 5 L22 20 L34 20 L38 5 L54 30 Z';
const MARK = {
  slope: <path d="M17 4 L21.6 21 M39 4 L34.4 21" stroke="#0072B2" strokeWidth="3.6" strokeLinecap="round" />,
  contour: <path d="M1 10 H55" stroke="#0072B2" strokeWidth="3" />,
  adaptive: <path d="M1 10 H55" stroke="#0072B2" strokeWidth="3" />,
  filling: <path d="M18.5 7 L22 20 L34 20 L37.5 7 Z" fill="#0072B2" />,
};

export function DetectorGlyph({ detector }) {
  return (
    <svg width="56" height="32" viewBox="0 0 56 32" aria-hidden="true" className="glyph">
      <path d={EDIFICE} fill="#D3D8DC" stroke="#17212B" strokeWidth="1.5" strokeLinejoin="round" />
      {MARK[detector]}
    </svg>
  );
}

const TOOL = {
  move: (
    <>
      <path d="M5 21 L11 7 L24 11 L22 24 Z" />
      <circle cx="11" cy="7" r="3" fill="currentColor" />
    </>
  ),
  draw: (
    <>
      <path d="M4 23 L9 8 L21 6 L26 18" />
      {[[4, 23], [9, 8], [21, 6], [26, 18]].map(([x, y]) => (
        <circle key={x} cx={x} cy={y} r="2" fill="currentColor" />
      ))}
    </>
  ),
  freehand: <path d="M6 22 C1 12 9 4 17 6 C27 8 27 20 19 23 C15 25 11 24 10 20" />,
  import: <path d="M15 4 V18 M9 12 L15 18 L21 12 M5 20 V26 H25 V20" />,
};

export function ToolGlyph({ tool }) {
  return (
    <svg
      width="30" height="30" viewBox="0 0 30 30" fill="none" stroke="currentColor" strokeWidth="2"
      strokeLinejoin="round" strokeLinecap="round" aria-hidden="true" className="glyph"
    >
      {TOOL[tool]}
    </svg>
  );
}

export function WarningGlyph() {
  return (
    <svg width="26" height="24" viewBox="0 0 26 24" aria-hidden="true" className="glyph">
      <path d="M13 2 L25 22 H1 Z" fill="#A34100" />
      <path d="M13 9 V15 M13 18 V18.5" stroke="#FFFFFF" strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  );
}
