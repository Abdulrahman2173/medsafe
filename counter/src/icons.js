// Built-in SVG pictograms (no emoji fonts needed, so they render on any tablet). Every button also has Arabic + English text.
const S = (body) => `<svg viewBox="0 0 64 64" width="64" height="64" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${body}</svg>`;
const face = '<circle cx="32" cy="32" r="22"/>';
export const SVG = {
  headache: S(face + '<path d="M22 28l6 2M42 28l-6 2M24 42c4-4 12-4 16 0"/><path d="M14 10l6 6M50 10l-6 6M32 6v7"/>'),
  stomach: S('<path d="M22 8c0 12 4 14 4 22 0 8-8 8-8 16 0 6 8 10 16 10 12 0 18-8 18-18 0-12-10-14-14-18-4-4-4-12-4-12"/><path d="M34 40l4 4 4-6"/>'),
  thermometer: S('<path d="M26 8a6 6 0 0 1 12 0v28a12 12 0 1 1-12 0z"/><path d="M32 22v24"/><circle cx="32" cy="48" r="4"/>'),
  cough: S(face + '<path d="M22 28h4M38 28h4M24 42h16"/><path d="M52 40l8 4M52 46l8 6"/>'),
  allergy: S('<path d="M32 10c-6 0-10 6-10 12 0 8 6 12 10 12s10-4 10-12c0-6-4-12-10-12z"/><path d="M12 48l10-4M52 48l-10-4M32 56V44"/>'),
  throat: S('<path d="M24 8v16c0 6-4 8-4 16v14h24V40c0-8-4-10-4-16V8"/><path d="M28 36h8M28 44h8"/>'),
  tooth: S('<path d="M18 14c6-4 10 0 14 0s8-4 14 0c6 6 0 18-2 28-1 6-4 12-6 12s-2-10-6-10-4 10-6 10-5-6-6-12C18 32 12 20 18 14z"/>'),
  skin: S('<rect x="12" y="12" width="40" height="40" rx="8"/><circle cx="26" cy="26" r="2.5"/><circle cx="38" cy="30" r="2.5"/><circle cx="30" cy="40" r="2.5"/><circle cx="42" cy="42" r="2.5"/>'),
  eye: S('<path d="M4 32s10-16 28-16 28 16 28 16-10 16-28 16S4 32 4 32z"/><circle cx="32" cy="32" r="8"/>'),
  ear: S('<path d="M22 44c4 0 6-4 6-8 0-6 8-8 8-16a12 12 0 0 0-24 0v10"/><path d="M26 22c0-4 8-4 8 0"/>'),
  pill: S('<rect x="6" y="22" width="52" height="20" rx="10" transform="rotate(-35 32 32)"/><path d="M24 20l16 24" />'),
  prescription: S('<path d="M16 6h26l8 8v44H16z"/><path d="M42 6v8h8"/><path d="M24 26h16M24 36h16M24 46h10"/>'),
  refill: S('<path d="M52 24A20 20 0 0 0 16 20"/><path d="M52 8v16H36"/><path d="M12 40a20 20 0 0 0 36 4"/><path d="M12 56V40h16"/>'),
  emergency: S('<path d="M32 6l26 46H6z"/><path d="M32 24v14M32 44v2"/>'),
  other: S('<circle cx="32" cy="32" r="24"/><path d="M24 25c0-5 4-8 8-8s8 3 8 8c0 6-8 6-8 12M32 46v2"/>'),
};
export const ICONS = SVG;
