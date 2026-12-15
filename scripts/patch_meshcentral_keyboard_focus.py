#!/usr/bin/env python3
"""
Safe, idempotent MeshCentral Web UI keyboard-focus enhancement for Tactical RMM iframe Take Control.

Behavior (100% respects MeshCentral's 'Entrada' / 'Input' view-only guard):
  1. When 'Entrada' (Input) checkbox is UNCHECKED:
     - Strictly View-Only: keyboard and mouse remain completely blocked (no accidental typing/clicks).
  2. When 'Entrada' (Input) checkbox is CHECKED:
     - Immediately blurs the checkbox (so Space/Enter never toggle it back off and <input> never traps keys).
     - Focuses the remote desktop <canvas id="Desk"> + iframe window and enables GrabKeyInput.
  3. Whenever the technician clicks on the remote desktop screen while 'Entrada' is CHECKED:
     - Blurs any focused toolbar input/button, focuses <canvas id="Desk"> + window, and guarantees
       keyboard strokes go straight to the remote machine.
  4. When 'Entrada' (Input) is UNCHECKED again:
     - Immediately disables GrabKeyInput so the session returns to safe View-Only mode.
"""

from __future__ import annotations

import os
import shutil
import sys

MARKER_START = "<!-- SUPORTE_CRD_INPUT_FOCUS_FIX_START -->"
MARKER_END = "<!-- SUPORTE_CRD_INPUT_FOCUS_FIX_END -->"

PATCH_SNIPPET = f"""{MARKER_START}
<script>
(function () {{
  if (window.__suporteCrdInputFocusFixInstalled) return;
  window.__suporteCrdInputFocusFixInstalled = true;

  function findDeskCanvas() {{
    return (
      document.getElementById('Desk') ||
      document.querySelector('canvas[id*="Desk" i]') ||
      document.querySelector('#p11 canvas') ||
      document.querySelector('canvas')
    );
  }}

  function findInputCheckbox() {{
    var byId =
      document.getElementById('deskInput') ||
      document.getElementById('DeskInput') ||
      document.getElementById('idx_deskInput') ||
      document.getElementById('p11input') ||
      document.getElementById('p11Input');
    if (byId && byId.type === 'checkbox') return byId;

    var boxes = document.querySelectorAll('input[type="checkbox"]');
    for (var i = 0; i < boxes.length; i++) {{
      var cb = boxes[i];
      var idLow = (cb.id || '').toLowerCase();
      var ocLow = (cb.getAttribute('onclick') || cb.getAttribute('onchange') || '').toLowerCase();
      if (idLow.indexOf('input') !== -1 || ocLow.indexOf('deskinput') !== -1 || ocLow.indexOf('setinput') !== -1 || ocLow.indexOf('mouseinput') !== -1) {{
        return cb;
      }}
      var lbl = (cb.parentElement && cb.parentElement.textContent ? cb.parentElement.textContent : '').trim().toLowerCase();
      if (cb.id) {{
        var forLbl = document.querySelector('label[for="' + cb.id + '"]');
        if (forLbl && forLbl.textContent) lbl = (lbl + ' ' + forLbl.textContent.trim().toLowerCase()).trim();
      }}
      if (cb.nextSibling && cb.nextSibling.textContent) {{
        lbl = (lbl + ' ' + cb.nextSibling.textContent.trim().toLowerCase()).trim();
      }}
      if (lbl === 'entrada' || lbl === 'input' || lbl.indexOf('entrada') !== -1 || lbl.indexOf('allow input') !== -1 || lbl.indexOf('input') === 0) {{
        return cb;
      }}
    }}
    return null;
  }}

  function isInputEnabled() {{
    var cb = findInputCheckbox();
    if (cb) return !!cb.checked;
    try {{
      if (typeof desktop !== 'undefined' && desktop && desktop.m) {{
        if (typeof desktop.m.MouseInput === 'boolean') return desktop.m.MouseInput;
        if (typeof desktop.m.KeyInput === 'boolean') return desktop.m.KeyInput;
      }}
    }} catch (e) {{}}
    return false;
  }}

  function setMeshKeyboardGrab(enabled) {{
    try {{
      if (typeof desktop !== 'undefined' && desktop && desktop.m) {{
        if ('GrabKeyInput' in desktop.m) desktop.m.GrabKeyInput = !!enabled;
        if ('KeyInput' in desktop.m) desktop.m.KeyInput = !!enabled;
      }}
    }} catch (e) {{}}
    try {{
      if (typeof desk !== 'undefined' && desk && desk.m) {{
        if ('GrabKeyInput' in desk.m) desk.m.GrabKeyInput = !!enabled;
        if ('KeyInput' in desk.m) desk.m.KeyInput = !!enabled;
      }}
    }} catch (e) {{}}
  }}

  function focusRemoteCanvasIfAllowed() {{
    var allowed = isInputEnabled();
    if (!allowed) {{
      setMeshKeyboardGrab(false);
      return;
    }}
    var canvas = findDeskCanvas();
    if (!canvas) return;
    if (!canvas.hasAttribute('tabindex')) {{
      canvas.setAttribute('tabindex', '0');
      canvas.style.outline = 'none';
    }}
    try {{
      var active = document.activeElement;
      if (active && active !== canvas && active !== document.body) {{
        var tag = (active.tagName || '').toUpperCase();
        if (tag === 'INPUT' || tag === 'BUTTON' || tag === 'SELECT' || tag === 'A') {{
          active.blur();
        }}
      }}
    }} catch (e) {{}}
    try {{ window.focus(); }} catch (e) {{}}
    try {{ canvas.focus({{ preventScroll: true }}); }} catch (e) {{
      try {{ canvas.focus(); }} catch (e2) {{}}
    }}
    setMeshKeyboardGrab(true);
  }}

  document.addEventListener('change', function (ev) {{
    var t = ev && ev.target;
    if (!t || t.type !== 'checkbox') return;
    var cb = findInputCheckbox();
    if (t === cb) {{
      if (t.checked) {{
        try {{ t.blur(); }} catch (e) {{}}
        setTimeout(focusRemoteCanvasIfAllowed, 30);
        setTimeout(focusRemoteCanvasIfAllowed, 180);
      }} else {{
        setMeshKeyboardGrab(false);
      }}
    }}
  }}, true);

  document.addEventListener('pointerdown', function (ev) {{
    var canvas = findDeskCanvas();
    if (!canvas || !ev || !ev.target) return;
    if (ev.target === canvas || canvas.contains(ev.target)) {{
      if (isInputEnabled()) {{
        setTimeout(focusRemoteCanvasIfAllowed, 0);
      }} else {{
        setMeshKeyboardGrab(false);
      }}
    }}
  }}, true);

  document.addEventListener('mousedown', function (ev) {{
    var canvas = findDeskCanvas();
    if (!canvas || !ev || !ev.target) return;
    if (ev.target === canvas || canvas.contains(ev.target)) {{
      if (isInputEnabled()) {{
        setTimeout(focusRemoteCanvasIfAllowed, 0);
      }} else {{
        setMeshKeyboardGrab(false);
      }}
    }}
  }}, true);

  window.addEventListener('message', function (ev) {{
    if (!ev || !ev.data || ev.data.type !== 'suporte_crd_focus_desk') return;
    if (isInputEnabled()) {{
      focusRemoteCanvasIfAllowed();
    }}
  }});
}})();
</script>
{MARKER_END}"""


CANDIDATE_FILES = [
    "/meshcentral/node_modules/meshcentral/views/default.handlebars",
    "/meshcentral/node_modules/meshcentral/views/default-min.handlebars",
    "/opt/meshcentral/node_modules/meshcentral/views/default.handlebars",
    "/opt/meshcentral/node_modules/meshcentral/views/default-min.handlebars",
]


def patch_file(path: str) -> str:
    with open(path, "r", encoding="utf-8") as fh:
        raw = fh.read()

    backup_path = path + ".suporte_crd.bak"
    if not os.path.exists(backup_path):
        shutil.copy2(path, backup_path)

    if MARKER_START in raw and MARKER_END in raw:
        start = raw.index(MARKER_START)
        end = raw.index(MARKER_END) + len(MARKER_END)
        updated = raw[:start] + PATCH_SNIPPET + raw[end:]
        status = "updated"
    else:
        import re

        m_body = re.search(r"</body\s*>", raw, re.IGNORECASE)
        m_html = re.search(r"</html\s*>", raw, re.IGNORECASE)
        if m_body:
            idx = m_body.start()
            updated = raw[:idx] + PATCH_SNIPPET + "\n" + raw[idx:]
            status = "patched_before_body"
        elif m_html:
            idx = m_html.start()
            updated = raw[:idx] + PATCH_SNIPPET + "\n" + raw[idx:]
            status = "patched_before_html"
        else:
            updated = raw + "\n" + PATCH_SNIPPET + "\n"
            status = "patched_eof"

    if updated != raw:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="") as fh:
            fh.write(updated)
        os.replace(tmp, path)
    return status


def main() -> int:
    patched_any = False
    for path in CANDIDATE_FILES:
        if os.path.isfile(path):
            st = patch_file(path)
            print(f"MESHCENTRAL_FOCUS_FIX: {path} -> {st}")
            patched_any = True
    if not patched_any:
        print("MESHCENTRAL_FOCUS_FIX: no default.handlebars found in standard paths")
    return 0


if __name__ == "__main__":
    sys.exit(main())
