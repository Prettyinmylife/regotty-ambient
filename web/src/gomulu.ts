// Inside Reborn (the cover studio) this page is shown in a frame, opened with ?gomulu=1: Reborn's sidebar takes the place of
// this one, the colours follow Reborn's, and the two pages tell each other which tab is open and who is playing.
// Opened on its own, nothing changes.
export const GOMULU = window.parent !== window && new URLSearchParams(window.location.search).get('gomulu') === '1';

export function rebornaSoyle(mesaj: { tur: 'sekme'; sekme: string } | { tur: 'caliyor' }) {
  if (GOMULU) window.parent.postMessage({ kaynak: 'ambient', ...mesaj }, '*');           // nothing private in it: a tab's name
}

export function rebornDinle(dur: () => void) {
  if (!GOMULU) return () => {};
  const f = (e: MessageEvent) => {
    if (e.source === window.parent && e.data?.kaynak === 'reborn' && e.data?.tur === 'dur') dur();
  };
  window.addEventListener('message', f);
  return () => window.removeEventListener('message', f);
}
