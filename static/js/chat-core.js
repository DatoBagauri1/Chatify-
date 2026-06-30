/* Chatify public-chat core — shared by the hosted page (/b/<slug>/) and the
 * embeddable iframe (/b/<slug>/embed/). Reads window.CHATIFY_CHAT:
 *   { messageUrl: "/b/<slug>/message/", sessionName: "chatbot_session_<slug>" }
 *
 * No external/LLM calls. Suggestion chips are refreshed purely from the
 * `suggestions` list the message endpoint returns (local sampling server-side).
 */
(function () {
  'use strict';

  var cfg = window.CHATIFY_CHAT || {};
  var messagesEl = document.getElementById('chat-messages');
  var inputEl = document.getElementById('chat-input');
  var sendBtn = document.getElementById('chat-send');
  var chipsEl = document.getElementById('chat-chips');
  var suggestWrap = document.getElementById('chat-suggest');
  var togglerBtn = document.getElementById('chat-suggest-toggle');
  if (!messagesEl || !inputEl || !sendBtn || !cfg.messageUrl) return;

  var MESSAGE_URL = cfg.messageUrl;
  var SESSION = cfg.sessionName || 'chatbot_session';

  function getKey() {
    var k = localStorage.getItem(SESSION);
    if (!k) {
      k = (crypto.randomUUID ? crypto.randomUUID() : 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) { var r = Math.random() * 16 | 0; return (c === 'x' ? r : (r & 0x3 | 0x8)).toString(16); }));
      try { localStorage.setItem(SESSION, k); } catch (e) { /* partitioned/blocked storage — key still lives for this page */ }
    }
    return k;
  }
  function getCookie(name) { var v = '; ' + document.cookie; var p = v.split('; ' + name + '='); if (p.length === 2) return p.pop().split(';').shift(); return ''; }

  function bubble(role, text) {
    var b = document.createElement('div');
    if (role === 'user') {
      b.style.cssText = 'align-self:flex-end;max-width:80%;padding:11px 14px;background:var(--bubble-user);color:var(--bubble-user-text);border-radius:16px 16px 5px 16px;font-size:14.5px;line-height:1.5;box-shadow:var(--bubble-shadow);animation:msgIn .4s both;';
    } else {
      b.style.cssText = 'align-self:flex-start;max-width:80%;padding:11px 14px;background:var(--bubble-bot);color:var(--bubble-bot-text);border-radius:16px 16px 16px 5px;font-size:14.5px;line-height:1.5;box-shadow:var(--bubble-shadow);animation:msgIn .4s both;';
    }
    b.setAttribute('data-anim', '');
    b.textContent = text;
    messagesEl.appendChild(b);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return b;
  }
  function typing() {
    var w = document.createElement('div');
    w.setAttribute('data-anim', '');
    w.style.cssText = 'align-self:flex-start;display:flex;gap:4px;padding:13px 16px;background:var(--bubble-bot);border-radius:16px 16px 16px 5px;box-shadow:var(--bubble-shadow);animation:msgIn .3s both;';
    w.innerHTML = '<span style="width:7px;height:7px;border-radius:50%;background:var(--chat-dim);animation:typingDot 1.2s infinite 0s;"></span><span style="width:7px;height:7px;border-radius:50%;background:var(--chat-dim);animation:typingDot 1.2s infinite .18s;"></span><span style="width:7px;height:7px;border-radius:50%;background:var(--chat-dim);animation:typingDot 1.2s infinite .36s;"></span>';
    messagesEl.appendChild(w); messagesEl.scrollTop = messagesEl.scrollHeight;
    return w;
  }

  // ── Suggestion chips ───────────────────────────────────────────────────────
  function chipStyle(i) {
    return 'position:relative;overflow:hidden;padding:8px 13px;font-size:13px;color:var(--chat-text);background:transparent;border:1px solid var(--chip-border);border-radius:999px;cursor:pointer;animation:chipIn .4s both ' + (i * 100) + 'ms;';
  }
  function makeChip(text, i) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'chat-chip';
    b.setAttribute('data-cursor', '');
    b.style.cssText = chipStyle(i);
    b.textContent = text;
    b.addEventListener('click', function () { window.sendChip(b); });
    return b;
  }

  // ── Collapse / expand (presentation only — never touches which chips show) ──
  function showToggle() { if (togglerBtn) togglerBtn.style.display = 'inline-flex'; }
  function collapse() {
    if (!suggestWrap) return;
    suggestWrap.classList.add('collapsed');
    showToggle();                       // the toggle becomes the control once collapsed
    if (togglerBtn) togglerBtn.setAttribute('aria-expanded', 'false');
  }
  // Re-trigger the chipIn stagger so chips animate in when the panel opens.
  function replayChipAnim() {
    if (!chipsEl) return;
    var kids = chipsEl.children;
    for (var i = 0; i < kids.length; i++) {
      var c = kids[i];
      c.style.animation = 'none';
      void c.offsetWidth;               // force reflow
      c.style.animation = 'chipIn .4s both ' + (i * 60) + 'ms';
    }
  }
  function expand() {
    if (!suggestWrap) return;
    suggestWrap.classList.remove('collapsed');
    showToggle();
    if (togglerBtn) togglerBtn.setAttribute('aria-expanded', 'true');
    replayChipAnim();
  }
  window.toggleSuggest = function () {
    if (!suggestWrap) return;
    if (suggestWrap.classList.contains('collapsed')) expand(); else collapse();
  };

  // Rebuild the chip set from the freshly shuffled `suggestions`, then
  // auto-collapse so the latest reply stays fully visible. The set is ready
  // underneath the toggle and staggers in when expanded.
  function renderChips(list) {
    if (!suggestWrap || !chipsEl) return;
    if (!list || list.length < 2) { suggestWrap.style.display = 'none'; return; }
    suggestWrap.style.display = '';
    chipsEl.innerHTML = '';
    list.forEach(function (q, i) { chipsEl.appendChild(makeChip(q, i)); });
    collapse();
  }

  // Tapping a chip collapses immediately (a reply is incoming anyway) then sends.
  window.sendChip = function (btn) { inputEl.value = btn.textContent.trim(); collapse(); window.sendMessage(); };

  // A visitor who starts typing shouldn't fight an open panel for space.
  inputEl.addEventListener('focus', function () {
    if (suggestWrap && !suggestWrap.classList.contains('collapsed')) collapse();
  });
  window.onKey = function (e) { if (e.key === 'Enter') { e.preventDefault(); window.sendMessage(); } };

  window.sendMessage = function () {
    var text = inputEl.value.trim();
    if (!text) return;
    bubble('user', text);
    inputEl.value = '';
    inputEl.disabled = true; sendBtn.disabled = true;
    var typingEl = typing();
    fetch(MESSAGE_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
      body: JSON.stringify({ message: text, session_key: getKey() })
    }).then(function (resp) {
      typingEl.remove();
      if (resp.status === 429) { bubble('bot', 'Too many messages — please wait a moment and try again.'); return null; }
      if (!resp.ok) { bubble('bot', 'Something went wrong. Please try again.'); return null; }
      return resp.json();
    }).then(function (data) {
      if (data) { bubble('bot', data.reply); renderChips(data.suggestions); }
    }).catch(function () {
      typingEl.remove(); bubble('bot', 'Could not connect. Please check your internet connection.');
    }).then(function () {
      inputEl.disabled = false; sendBtn.disabled = false; inputEl.focus();
    });
  };

  // No autofocus on load: focusing collapses the panel, and chips are most
  // useful expanded before the visitor's first message.
})();
