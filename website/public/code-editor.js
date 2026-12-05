/* Lightweight syntax-highlighting editor: a transparent <textarea> laid over a
 * highlighted <pre>. Usage: CodeEditor.attach(textarea, 'json' | 'xml', { lineNumbers: true }).
 * CodeEditor.revealLine(textarea, n) scrolls to line n and marks it.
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

  function attach(textarea, lang, opts) {
    opts = opts || {};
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

    // Optional line-number gutter and a band that marks a revealed line.
    var gutter = null, gutterNums = null, band = null, lineCount = 0, markedLine = 0;
    if (opts.lineNumbers) {
      wrap.classList.add('ce-has-gutter');
      // The gutter width is set in `ch`, so give the wrapper the editor font.
      wrap.style.fontFamily = cs.fontFamily;
      wrap.style.fontSize = cs.fontSize;
      gutter = document.createElement('div');
      gutter.className = 'ce-gutter';
      gutter.setAttribute('aria-hidden', 'true');
      ['lineHeight', 'paddingTop', 'paddingBottom'].forEach(function (p) { gutter.style[p] = cs[p]; });
      gutterNums = document.createElement('div');
      gutterNums.className = 'ce-gutter-nums';
      gutter.appendChild(gutterNums);
      band = document.createElement('div');
      band.className = 'ce-line-band';
      band.hidden = true;
    }

    textarea.parentNode.insertBefore(wrap, textarea);
    if (gutter) { wrap.appendChild(gutter); wrap.appendChild(band); }
    wrap.appendChild(pre);
    wrap.appendChild(textarea);
    textarea.classList.add('ce-input');
    textarea.setAttribute('wrap', 'off');
    textarea.removeAttribute('style');

    function lineHeightPx() {
      var s = getComputedStyle(textarea);
      var lh = parseFloat(s.lineHeight);
      return isNaN(lh) ? parseFloat(s.fontSize) * 1.5 : lh;
    }

    function updateGutter() {
      var n = 1, v = textarea.value;
      for (var i = 0; i < v.length; i++) if (v.charCodeAt(i) === 10) n++;
      if (n === lineCount) return;
      lineCount = n;
      var nums = new Array(n);
      for (var j = 0; j < n; j++) nums[j] = j + 1;
      gutterNums.textContent = nums.join('\n');
      wrap.style.setProperty('--ce-digits', String(Math.max(2, String(n).length)));
    }

    function placeBand() {
      if (!band || !markedLine) return;
      var top = parseFloat(getComputedStyle(textarea).paddingTop) +
        (markedLine - 1) * lineHeightPx() - textarea.scrollTop;
      band.style.top = top + 'px';
      band.style.height = lineHeightPx() + 'px';
    }

    function clearMark() {
      if (!band || !markedLine) return;
      markedLine = 0;
      band.hidden = true;
    }

    function refresh() {
      // Trailing newline keeps the last (empty) line the same height as in the textarea.
      code.innerHTML = highlight(textarea.value) + '\n';
      if (gutter) updateGutter();
      syncScroll();
    }
    function syncScroll() {
      pre.scrollTop = textarea.scrollTop;
      pre.scrollLeft = textarea.scrollLeft;
      if (gutter) { gutter.scrollTop = textarea.scrollTop; placeBand(); }
    }

    // Scroll to a 1-based line, put the caret at its start and mark it.
    function revealLine(line) {
      var lines = textarea.value.split('\n');
      if (!line || line < 1 || line > lines.length) return false;
      var start = 0;
      for (var i = 0; i < line - 1; i++) start += lines[i].length + 1;
      wrap.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      textarea.focus({ preventScroll: true });
      textarea.setSelectionRange(start, start);
      var lh = lineHeightPx();
      var top = parseFloat(getComputedStyle(textarea).paddingTop) + (line - 1) * lh;
      textarea.scrollTop = Math.max(0, top - textarea.clientHeight / 3);
      textarea.scrollLeft = 0;
      if (band) {
        markedLine = line;
        band.hidden = false;
        band.classList.remove('flash');
        void band.offsetWidth; // restart the flash animation
        band.classList.add('flash');
      }
      syncScroll();
      return true;
    }

    textarea.addEventListener('input', function () { clearMark(); refresh(); });
    textarea.addEventListener('scroll', syncScroll);

    // Catch `textarea.value = ...` done by page scripts.
    var desc = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value');
    Object.defineProperty(textarea, 'value', {
      configurable: true,
      get: function () { return desc.get.call(this); },
      set: function (v) { desc.set.call(this, v); clearMark(); refresh(); }
    });

    refresh();
    var api = { refresh: refresh, revealLine: revealLine };
    textarea._codeEditor = api;
    return api;
  }

  function revealLine(textarea, line) {
    return !!(textarea && textarea._codeEditor && textarea._codeEditor.revealLine(line));
  }

  window.CodeEditor = { attach: attach, revealLine: revealLine, highlightJSON: highlightJSON, highlightXML: highlightXML };
})();
