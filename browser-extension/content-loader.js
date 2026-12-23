// Bootstrap ES module content-core.js using extension-local URLs (0 external requests)
(async () => {
  try {
    const url = chrome.runtime.getURL('content-core.js');
    const mod = await import(url);
    mod.bootTolkExtension(chrome.runtime.getURL('assets'));
  } catch (err) {
    // Pages with strict CSP that forbid dynamic import silently skip.
  }
})();
