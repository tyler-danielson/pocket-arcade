/* Only session bootstrap/renewal. Never sends a PIN, selects a profile or replays commands. */
(() => {
  if (window.arcadeTabletSession) return;
  window.arcadeTabletSession = true;
  let csrf = '', busy = false;
  async function refresh() {
    if (busy) return;
    busy = true;
    try {
      const response = await fetch('/api/public', {cache:'no-store', credentials:'same-origin'});
      if (!response.ok) return;
      const state = await response.json();
      const panel = location.pathname === '/marquee/pi.html';
      if (state.authenticated && !state.setup) {
        if (!panel) { location.replace('/panel'); return; }
        if (csrf && csrf !== state.csrf) { location.reload(); return; }
        csrf = state.csrf || '';
      } else if (panel) {
        location.replace('/admin');
      }
    } catch (_) {
      // The existing panel shows connection loss and denies unavailable actions.
    } finally { busy = false; }
  }
  refresh();
  setInterval(refresh, 30000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
})();
