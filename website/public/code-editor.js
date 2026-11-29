/* Lightweight syntax-highlighting editor: a transparent <textarea> laid over a
 * highlighted <pre>. Usage: CodeEditor.attach(textarea, 'json' | 'xml').
 * Programmatic `textarea.value = ...` assignments are picked up automatically. */
(function () {
  function esc(s) {
    return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  function span(cls, text) {
    return '<span class="' + cls + '">' + esc(text) + '</span>';
  }

  // One pass: whole string tokens are matched first so numbers/braces inside
  // keys and values are never re-highlighted.
  var JSON_RE = /("(?:[^"\\\n]|\\.)*"?)(\s*:)?|\b(true|false)\b|\bnull\b|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|[{}\[\]]/g;

  function highlightJSON(text) {
    var out = '', last = 0, m;
    JSON_RE.lastIndex = 0;
    while ((m = JSON_RE.exec(text))) {
      out += esc(text.slice(last, m.index));
      last = m.index + m[0].length;
      if (m[1]) {
        out += m[2] ? span('json-key', m[1]) + esc(m[2]) : span('json-string', m[1]);
      } else if (m[3]) {
        out += span('json-boolean', m[0]);
      } else if (m[0] === 'null') {
        out += span('json-null', m[0]);
      } else if ('{}[]'.indexOf(m[0]) !== -1) {
        out += span('json-brace', m[0]);
      } else {
        out += span('json-number', m[0]);
      }
    }
    return out + esc(text.slice(last));
  }

  var XML_RE = /<!--[\s\S]*?(?:-->|$)|<\?[\s\S]*?(?:\?>|$)|<!\[CDATA\[[\s\S]*?(?:\]\]>|$)|<\/?[A-Za-z_][^<>]*>?/g;
  var ATTR_RE = /([^\s=\/>]+)(\s*=\s*)("[^"]*"?|'[^']*'?)?/g;

  function highlightTag(tag) {
    var m = /^(<\/?)([^\s\/>]+)([\s\S]*)$/.exec(tag);
    if (!m) return esc(tag);
    var rest = m[3], end = '', i = 0, out = '';
    var close = /(\/?>)$/.exec(rest);
    if (close) { end = close[1]; rest = rest.slice(0, close.index); }
    var a;
    ATTR_RE.lastIndex = 0;
    while ((a = ATTR_RE.exec(rest))) {
      out += esc(rest.slice(i, a.index)) + span('xml-attr', a[1]) + esc(a[2]);
      if (a[3]) out += span('xml-string', a[3]);
      i = a.index + a[0].length;
    }
    out += esc(rest.slice(i));
    return span('xml-punct', m[1]) + span('xml-tag', m[2]) + out + (end ? span('xml-punct', end) : '');
  }

  function highlightXML(text) {
    var out = '', last = 0, m;
    XML_RE.lastIndex = 0;
    while ((m = XML_RE.exec(text))) {
      out += esc(text.slice(last, m.index));
      last = m.index + m[0].length;
      var t = m[0];
      if (t.indexOf('<!--') === 0) out += span('xml-comment', t);
      else if (t.indexOf('<?') === 0) out += span('xml-meta', t);
      else if (t.indexOf('<![CDATA[') === 0) out += span('xml-string', t);
      else out += highlightTag(t);
    }
    return out + esc(text.slice(last));
  }

  var HIGHLIGHTERS = { json: highlightJSON, xml: highlightXML };

  var COPIED = ['fontFamily', 'fontSize', 'fontWeight', 'lineHeight', 'letterSpacing', 'tabSize',
    'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft'];

  function attach(textarea, lang) {
    var highlight = HIGHLIGHTERS[lang] || esc;
    var wrap = document.createElement('div');
    wrap.className = 'ce-wrap';
    var pre = document.createElement('pre');
    pre.className = 'ce-hl';
    pre.setAttribute('aria-hidden', 'true');
    var code = document.createElement('code');
    pre.appendChild(code);

    var cs = getComputedStyle(textarea);
    COPIED.forEach(function (p) { pre.style[p] = cs[p]; });

    textarea.parentNode.insertBefore(wrap, textarea);
    wrap.appendChild(pre);
    wrap.appendChild(textarea);
    textarea.classList.add('ce-input');
    textarea.setAttribute('wrap', 'off');
    textarea.removeAttribute('style');

    function refresh() {
      // Trailing newline keeps the last (empty) line the same height as in the textarea.
      code.innerHTML = highlight(textarea.value) + '\n';
      syncScroll();
    }
    function syncScroll() {
      pre.scrollTop = textarea.scrollTop;
      pre.scrollLeft = textarea.scrollLeft;
    }

    textarea.addEventListener('input', refresh);
    textarea.addEventListener('scroll', syncScroll);

    // Catch `textarea.value = ...` done by page scripts.
    var desc = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value');
    Object.defineProperty(textarea, 'value', {
      configurable: true,
      get: function () { return desc.get.call(this); },
      set: function (v) { desc.set.call(this, v); refresh(); }
    });

    refresh();
    return { refresh: refresh };
  }

  window.CodeEditor = { attach: attach, highlightJSON: highlightJSON, highlightXML: highlightXML };
})();
