/* Мост HTML → нативная оболочка. HTML не модифицируется. */
(() => {
  'use strict';
  const T = window.__TAURI__;

  /* 1. Перехват a.download: Android WebView и часть WebKitGTK его игнорируют. */
  const nativeSave = async (blob, name) => {
    if (!T?.dialog?.save || !T?.fs?.writeFile) return false;
    const path = await T.dialog.save({
      defaultPath: name,
      filters: name.endsWith('.zip')
        ? [{ name: 'ZIP', extensions: ['zip'] }]
        : [{ name: 'XML', extensions: ['xml'] }]
    });
    if (!path) return true;                       // пользователь отменил — это не ошибка
    const buf = new Uint8Array(await blob.arrayBuffer());
    await T.fs.writeFile(path, buf);
    return true;
  };

  const origClick = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    if (this.download && this.href.startsWith('blob:')) {
      const name = this.download || 'file';
      fetch(this.href).then(r => r.blob()).then(async b => {
        const ok = await nativeSave(b, name).catch(() => false);
        if (!ok) origClick.call(this);            // фолбэк на обычное поведение
      });
      return;
    }
    return origClick.apply(this, arguments);
  };

  /* 2. Фолбэк для WebView без color-mix / calc внутри clip-path. */
  const supportsMix = CSS.supports('color', 'color-mix(in srgb, red, blue)');
  const supportsClipCalc = CSS.supports('clip-path', 'polygon(0 0, calc(100% - 3px) 0, 100% 100%)');

  if (!supportsMix) {
    const s = document.createElement('style');
    s.id = 'qf-compat-mix';
    s.textContent = `
.blk.hov{--cb:var(--c)}
.blk.hov>.shape>.bg{background-image:linear-gradient(rgba(255,255,255,.11),rgba(255,255,255,.11))}
.auto-opt>.shape>.bg{background:var(--c);background-image:repeating-linear-gradient(135deg,rgba(255,255,255,.16) 0 9px,rgba(255,255,255,0) 9px 18px)}
.auto-opt.hov>.shape>.bg{background-image:repeating-linear-gradient(135deg,rgba(255,255,255,.28) 0 9px,rgba(255,255,255,.12) 9px 18px)}
.mouth.drop-inside,.kids.drop-inside{background:rgba(255,170,0,.12)}
.empty{border-color:var(--dim)}
#dropLine{box-shadow:0 0 8px rgba(255,170,0,.6)}
.tafront::selection{background:rgba(255,170,0,.38)}`;
    document.head.appendChild(s);
  }

  if (!supportsClipCalc) {
    const s = document.createElement('style');
    s.id = 'qf-compat-clip';
    s.textContent = `.blk>.shape>.bg{clip-path:none!important;border-radius:8px}
.blk.c>.shape>.bg{border-radius:8px}
.blk{margin-bottom:2px!important}`;
    document.head.appendChild(s);
    console.warn('[QuestForge] WebView без calc() в clip-path: пазы блоков заменены скруглением.');
  }

  /* 3. Диагностика окружения — видна в консоли, не мешает работе. */
  console.info('[QuestForge] bridge', {
    tauri: !!T, colorMix: supportsMix, clipCalc: supportsClipCalc,
    ua: navigator.userAgent
  });

  /* 4. Внешние ссылки не должны уводить из приложения. */
  document.addEventListener('click', e => {
    const a = e.target.closest?.('a[href^="http"]');
    if (a && !a.download) { e.preventDefault(); T?.shell?.open?.(a.href) ?? window.open(a.href, '_blank'); }
  }, true);
})();