(() => {
  const clipboard = navigator.clipboard;
  const copyLink = document.querySelector('[data-copy-link]');

  if (copyLink && clipboard) {
    copyLink.hidden = false;
    const status = copyLink.parentElement.querySelector('[role="status"]');
    copyLink.addEventListener('click', async () => {
      const canonical = document.querySelector('link[rel="canonical"]');
      const url = canonical?.href || new URL(location.pathname, 'https://taejunoh.com').href;
      try {
        await clipboard.writeText(url);
        status.textContent = 'Link copied.';
      } catch {
        status.textContent = 'Copy unavailable. You can copy the address from your browser.';
      }
    });
  }

  for (const button of document.querySelectorAll('[data-copy-file]')) {
    if (!clipboard) {
      button.hidden = true;
      continue;
    }
    const label = button.textContent;
    let reset;
    button.addEventListener('click', async () => {
      clearTimeout(reset);
      try {
        const text = fetch(button.dataset.copyFile).then(async response => {
          if (!response.ok) throw new Error('File unavailable');
          return response.text();
        });
        if (window.ClipboardItem && clipboard.write) {
          // WebKit requires the clipboard request during the user's click.
          const content = text.then(value => new Blob([value], { type: 'text/plain' }));
          await clipboard.write([new ClipboardItem({ 'text/plain': content })]);
        } else {
          await clipboard.writeText(await text);
        }
        button.textContent = 'Copied!';
      } catch {
        button.textContent = 'Copy failed';
      }
      reset = setTimeout(() => { button.textContent = label; }, 2200);
    });
  }
})();
