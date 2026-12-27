
/* ================================================================
   Dayo OS — init: apply saved look, start boot, handle resize.
   ================================================================ */
applySettings();
renderTray();
updateBatteryStatus();
tickClock();
renderDesktopIcons();
WM.renderTaskbar();
window.addEventListener('resize', () => {
  WM.wins.forEach(w => { if (w.maximized) WM.toggleMax(w.id) && WM.toggleMax(w.id); });
});
// Start on the boot screen (or straight to login if already booted this session)
bootSequence();
</script>
</body>
</html>
