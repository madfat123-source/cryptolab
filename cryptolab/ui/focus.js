(() => {
    if (window.cryptoLabFocusInstalled) return;
    window.cryptoLabFocusInstalled = true;
    let helpOrigin = null;
    let drawerOpen = false;
    document.addEventListener("click", event => {
      const button = event.target.closest('[class*="st-key-oq_help_"] button');
      if (button) helpOrigin = button;
    }, true);
    new MutationObserver(() => {
      const open = Boolean(document.querySelector('[role="dialog"] .oq-help-content'));
      if (drawerOpen && !open && helpOrigin?.isConnected) {
        const origin = helpOrigin;
        requestAnimationFrame(() => origin.focus({ preventScroll: true }));
        helpOrigin = null;
      }
      drawerOpen = open;
    }).observe(document.body, { childList: true, subtree: true });
})();
