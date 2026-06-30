/* Chatify embeddable widget loader.
 *
 * A business drops this on their OWN site:
 *
 *   <script>
 *     window.chatifyConfig = { bot: "<slug>" };   // optional: position: "bottom-left"
 *   </script>
 *   <script src="https://<chatify-domain>/static/widget.js" async></script>
 *
 * It injects a floating chat bubble; clicking it toggles an <iframe> pointing
 * at the bot's embed page on the Chatify domain.
 *
 * IMPORTANT: this file executes on the *business's* domain, not Chatify's. Any
 * URL it builds must be a FULLY-QUALIFIED ABSOLUTE URL back to the Chatify
 * origin — a relative "/static/..." or "/b/..." would resolve against the host
 * site and break. We derive that origin from this script's own src below.
 */
(function () {
  'use strict';

  // Resolve the Chatify origin from THIS script's own URL. document.currentScript
  // is null for async scripts, so fall back to locating the widget.js tag.
  function resolveOrigin() {
    var s = document.currentScript;
    if (s && s.src) return new URL(s.src).origin;
    var scripts = document.getElementsByTagName('script');
    for (var i = scripts.length - 1; i >= 0; i--) {
      var src = scripts[i].src || '';
      if (src.indexOf('widget.js') !== -1) return new URL(src, window.location.href).origin;
    }
    return window.location.origin; // last resort
  }

  var cfg = window.chatifyConfig || {};
  var slug = cfg.bot;
  if (!slug) {
    console.error('[Chatify] window.chatifyConfig.bot (the bot slug) is required.');
    return;
  }

  var ORIGIN = resolveOrigin();
  // Fully-qualified absolute URL back to the Chatify host — never relative.
  var IFRAME_SRC = ORIGIN + '/b/' + encodeURIComponent(slug) + '/embed/';

  var CORAL = '#FF5630';
  var TEAL = '#2DD4BF';
  var side = (cfg.position === 'bottom-left') ? 'left' : 'right';

  function chatIcon() {
    return '<svg width="26" height="26" viewBox="0 0 24 24" fill="none">' +
      '<path d="M21 12a8 8 0 01-11.5 7.2L4 20l.8-5.5A8 8 0 1121 12z" fill="#0D0B0A"/>' +
      '<circle cx="9" cy="12" r="1.3" fill="' + TEAL + '"/>' +
      '<circle cx="12" cy="12" r="1.3" fill="' + TEAL + '"/>' +
      '<circle cx="15" cy="12" r="1.3" fill="' + TEAL + '"/></svg>';
  }
  function closeIcon() {
    return '<svg width="22" height="22" viewBox="0 0 24 24" fill="none">' +
      '<path d="M6 6l12 12M18 6L6 18" stroke="#0D0B0A" stroke-width="2.4" stroke-linecap="round"/></svg>';
  }

  function init() {
    if (document.getElementById('chatify-widget-root')) return;

    var root = document.createElement('div');
    root.id = 'chatify-widget-root';

    var panel = document.createElement('div');
    panel.id = 'chatify-widget-panel';
    panel.style.cssText = [
      'position:fixed', 'bottom:96px', side + ':24px',
      'width:400px', 'max-width:calc(100vw - 32px)',
      'height:600px', 'max-height:calc(100vh - 120px)',
      'border:none', 'border-radius:18px', 'overflow:hidden',
      'z-index:2147483646', 'background:#0D0B0A',
      'box-shadow:0 24px 70px rgba(0,0,0,.4)',
      'opacity:0', 'transform:translateY(16px) scale(.98)',
      'pointer-events:none', 'transition:opacity .25s ease, transform .25s ease'
    ].join(';');

    var iframe = document.createElement('iframe');
    iframe.src = IFRAME_SRC;                      // absolute, fully-qualified
    iframe.title = 'Chat';
    iframe.setAttribute('loading', 'lazy');
    iframe.style.cssText = 'width:100%;height:100%;border:none;display:block;';
    panel.appendChild(iframe);

    var btn = document.createElement('button');
    btn.id = 'chatify-widget-button';
    btn.type = 'button';
    btn.setAttribute('aria-label', 'Open chat');
    btn.style.cssText = [
      'position:fixed', 'bottom:24px', side + ':24px',
      'width:60px', 'height:60px', 'border:none', 'border-radius:50%',
      'cursor:pointer', 'z-index:2147483647', 'background:' + CORAL,
      'box-shadow:0 10px 30px rgba(255,86,48,.45)',
      'display:flex', 'align-items:center', 'justify-content:center',
      'transition:transform .2s ease'
    ].join(';');
    btn.innerHTML = chatIcon();
    btn.addEventListener('mouseenter', function () { btn.style.transform = 'scale(1.06)'; });
    btn.addEventListener('mouseleave', function () { btn.style.transform = 'scale(1)'; });

    var open = false;
    btn.addEventListener('click', function () {
      open = !open;
      if (open) {
        panel.style.opacity = '1';
        panel.style.transform = 'translateY(0) scale(1)';
        panel.style.pointerEvents = 'auto';
        btn.innerHTML = closeIcon();
        btn.setAttribute('aria-label', 'Close chat');
      } else {
        panel.style.opacity = '0';
        panel.style.transform = 'translateY(16px) scale(.98)';
        panel.style.pointerEvents = 'none';
        btn.innerHTML = chatIcon();
        btn.setAttribute('aria-label', 'Open chat');
      }
    });

    root.appendChild(panel);
    root.appendChild(btn);
    document.body.appendChild(root);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
