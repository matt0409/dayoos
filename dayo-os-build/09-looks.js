/* ================================================================
   Dayo OS — switchable looks.
   macOS: floating dock, menu bar, traffic-light window buttons,
          translucent sidebars, pill buttons, rounded frames.
   WildOS: Start corner, bottom taskbar, Windows-style frames.
   ================================================================ */
const looksStyle = document.createElement('style');
looksStyle.textContent = `
/* ---- macOS look ---- */
body.look-macos { font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", Inter, "Segoe UI", system-ui, sans-serif; }
body.look-macos h1, body.look-macos h2 { letter-spacing:-0.02em; }
body.look-macos .window { border-radius:14px; border:1px solid rgba(0,0,0,.12); }
html[data-theme="dark"] body.look-macos .window { border-color:rgba(255,255,255,.08); }
body.look-macos .titlebar { position:relative; height:38px; padding:0 14px; border-bottom:1px solid var(--border); }
body.look-macos .win-icon { display:none; }
body.look-macos .win-controls { order:-1; display:flex; gap:8px; margin-right:12px; }
body.look-macos .win-controls button { width:12px !important; height:12px !important; min-width:12px; border-radius:50%; padding:0; display:flex; align-items:center; justify-content:center; }
body.look-macos .win-controls button svg { width:8px; height:8px; opacity:0; }
body.look-macos .win-controls button:hover svg { opacity:.65; }
body.look-macos .wc-close { background:#ff5f57 !important; }
body.look-macos .wc-min { background:#febc2e !important; }
body.look-macos .wc-max { background:#28c840 !important; }
body.look-macos .win-title { position:absolute; left:0; right:0; text-align:center; pointer-events:none; font-size:13px; font-weight:600; }
body.look-macos .app-toolbar { background:transparent; }
body.look-macos .btn-primary { border-radius:999px; }
body.look-macos .btn-ghost { border-radius:999px; }
body.look-macos .field { border-radius:9px; }
body.look-macos .panel { border-radius:18px; }
body.look-macos .files-sidebar, body.look-macos .settings-sidebar, body.look-macos .mail-side,
body.look-macos .notes-list, body.look-macos .slides-list { background:rgba(120,120,128,.08); }
body.look-macos .files-side-item { border-radius:8px; }
body.look-macos .file-item, body.look-macos .note-item, body.look-macos .mail-item { border-radius:10px; }

/* ---- WildOS look ---- */
body.look-wildos { font-family: "Segoe UI", Inter, system-ui, sans-serif; }
body.look-wildos .window { border-radius:8px; border:1px solid var(--border); }
body.look-wildos .titlebar { height:34px; }
body.look-wildos .panel { border-radius:10px; }
body.look-wildos .btn-primary { border-radius:6px; }
body.look-wildos .btn-ghost { border-radius:6px; }
body.look-wildos .field { border-radius:6px; }
`;
document.head.appendChild(looksStyle);

/* ---- Small screens: keep every taskbar app reachable ---- */
const responsiveStyle = document.createElement('style');
responsiveStyle.textContent = `
#taskbar-apps { flex:1; min-width:0; display:flex; align-items:center; gap:3px; overflow-x:auto; overflow-y:hidden; scrollbar-width:none; -ms-overflow-style:none; }
#taskbar-apps::-webkit-scrollbar { display:none; }
#taskbar-apps > * { flex:none; }
#tray-icons, #tray, #taskbar > :last-child { flex:none; }
@media (max-width: 900px) {
  .window .titlebar { touch-action:none; }
  .window .rh { display:none; }
}
`;
document.head.appendChild(responsiveStyle);
