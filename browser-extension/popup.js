const DEFAULTS = { enabled: true, autofix: true, layout: true, guard: true };
const keys = Object.keys(DEFAULTS);

chrome.storage.local.get(DEFAULTS, (cfg) => {
  for (const k of keys) {
    const el = document.getElementById(k);
    if (!el) continue;
    el.checked = Boolean(cfg[k]);
    el.addEventListener('change', () => {
      chrome.storage.local.set({ [k]: el.checked });
    });
  }
});
