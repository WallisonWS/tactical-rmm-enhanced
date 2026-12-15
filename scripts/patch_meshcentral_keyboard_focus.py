#!/usr/bin/env python3
"""
Safe, idempotent MeshCentral Web UI keyboard-focus & TeamViewer-mode enhancement for Tactical RMM iframe Take Control.

Behavior (100% respects MeshCentral's 'Entrada' / 'Input' view-only guard and NEVER overwrites native methods):
  1. When 'Entrada' (Input) checkbox is UNCHECKED:
     - Strictly View-Only: calls UnGrabKeyInput() (if function) so keyboard & mouse remain blocked.
  2. When 'Entrada' (Input) checkbox is CHECKED:
     - Immediately blurs the checkbox (so Space/Enter never toggle it back off and <input> never traps keys).
     - Focuses <canvas id="Desk"> + iframe window and CALLS native GrabKeyInput() (never overwrites it!).
  3. Whenever the technician clicks on the remote desktop screen while 'Entrada' is CHECKED:
     - Blurs any focused toolbar input/button, focuses <canvas id="Desk"> + window, and ensures GrabKeyInput() is active.
  4. Bubble-phase browser-shortcut shield (only when 'Entrada' is CHECKED and not typing in a local Mesh dialog):
     - Calls preventDefault() on browser hotkeys (F1-F12, Ctrl+R/F/P/S/T/W/N/L/H/J/U/D, Tab, Alt, Meta)
       AFTER MeshCentral forwards them to the remote PC so the technician's own browser never runs them too.
  5. Supports postMessage remote shortcuts ('Win+R', 'Win+E', 'Win+D', 'Win+X', 'Win', 'Alt+Tab',
     'Ctrl+Shift+Esc', 'Ctrl+Alt+Del') from TakeControl.vue — ONLY when 'Entrada' is CHECKED!
"""

from __future__ import annotations

import os
import re
import shutil
import sys

MARKER_START = "<!-- SUPORTE_CRD_INPUT_FOCUS_FIX_START -->"
MARKER_END = "<!-- SUPORTE_CRD_INPUT_FOCUS_FIX_END -->"

PATCH_SNIPPET = f"""{MARKER_START}
<script>
(function () {{
  if (window.__suporteCrdInputFocusFixV3) return;
  window.__suporteCrdInputFocusFixV3 = true;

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
      if (
        idLow.indexOf('input') !== -1 ||
        ocLow.indexOf('deskinput') !== -1 ||
        ocLow.indexOf('setinput') !== -1 ||
        ocLow.indexOf('mouseinput') !== -1
      ) {{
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
      if (
        lbl === 'entrada' ||
        lbl === 'input' ||
        lbl.indexOf('entrada') !== -1 ||
        lbl.indexOf('allow input') !== -1 ||
        lbl.indexOf('input') === 0
      ) {{
        return cb;
      }}
    }}
    return null;
  }}

  function getMeshDesktopController() {{
    try {{
      if (typeof desktop !== 'undefined' && desktop) {{
        if (desktop.m) return desktop.m;
        return desktop;
      }}
    }} catch (e) {{}}
    try {{
      if (typeof desk !== 'undefined' && desk) {{
        if (desk.m) return desk.m;
        return desk;
      }}
    }} catch (e) {{}}
    return null;
  }}

  function isInputEnabled() {{
    var cb = findInputCheckbox();
    if (cb) return !!cb.checked;
    var ctrl = getMeshDesktopController();
    if (ctrl) {{
      if (typeof ctrl.MouseInput === 'boolean') return ctrl.MouseInput;
      if (typeof ctrl.KeyInput === 'boolean') return ctrl.KeyInput;
    }}
    return false;
  }}

  function isTypingInLocalField() {{
    var active = document.activeElement;
    if (!active || active === document.body) return false;
    var tag = (active.tagName || '').toUpperCase();
    if (tag === 'TEXTAREA' || tag === 'SELECT') return true;
    if (active.isContentEditable) return true;
    if (tag === 'INPUT') {{
      var t = (active.type || 'text').toLowerCase();
      if (t !== 'checkbox' && t !== 'button' && t !== 'submit' && t !== 'reset') return true;
    }}
    return false;
  }}

  function callMeshGrabKeyInput(enable) {{
    var ctrl = getMeshDesktopController();
    if (!ctrl) return;
    try {{
      if (enable) {{
        if (typeof ctrl.GrabKeyInput === 'function') ctrl.GrabKeyInput();
      }} else {{
        if (typeof ctrl.UnGrabKeyInput === 'function') ctrl.UnGrabKeyInput();
      }}
    }} catch (e) {{}}
  }}

  function focusRemoteCanvasIfAllowed() {{
    if (!isInputEnabled()) {{
      callMeshGrabKeyInput(false);
      return false;
    }}
    var canvas = findDeskCanvas();
    if (!canvas) return false;
    if (!canvas.hasAttribute('tabindex')) {{
      canvas.setAttribute('tabindex', '0');
      canvas.style.outline = 'none';
    }}
    try {{
      var active = document.activeElement;
      if (active && active !== canvas && active !== document.body && !isTypingInLocalField()) {{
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
    callMeshGrabKeyInput(true);
    return true;
  }}

  function makeSyntheticKeyEvent(type, spec, mods) {{
    var ev;
    try {{
      ev = new KeyboardEvent(type, {{
        key: spec.key,
        code: spec.code,
        location: spec.location || 0,
        ctrlKey: !!(mods && mods.ctrl),
        altKey: !!(mods && mods.alt),
        shiftKey: !!(mods && mods.shift),
        metaKey: !!(mods && mods.meta),
        bubbles: true,
        cancelable: true
      }});
    }} catch (e) {{
      ev = document.createEvent('Event');
      ev.initEvent(type, true, true);
    }}
    try {{
      Object.defineProperty(ev, 'keyCode', {{ get: function () {{ return spec.keyCode; }} }});
      Object.defineProperty(ev, 'which', {{ get: function () {{ return spec.keyCode; }} }});
      Object.defineProperty(ev, 'charCode', {{ get: function () {{ return 0; }} }});
    }} catch (e) {{}}
    return ev;
  }}

  function dispatchRemoteKey(type, spec, mods) {{
    var ctrl = getMeshDesktopController();
    var ev = makeSyntheticKeyEvent(type, spec, mods);
    try {{
      if (ctrl && type === 'keydown' && typeof ctrl.xxKeyDown === 'function') {{
        ctrl.xxKeyDown(ev);
        return;
      }}
      if (ctrl && type === 'keyup' && typeof ctrl.xxKeyUp === 'function') {{
        ctrl.xxKeyUp(ev);
        return;
      }}
      if (ctrl && type === 'keydown' && typeof ctrl.handleKeyDown === 'function') {{
        ctrl.handleKeyDown(ev);
        return;
      }}
      if (ctrl && type === 'keyup' && typeof ctrl.handleKeyUp === 'function') {{
        ctrl.handleKeyUp(ev);
        return;
      }}
    }} catch (e) {{}}
    try {{
      if (type === 'keydown' && typeof document.onkeydown === 'function') {{
        document.onkeydown(ev);
        return;
      }}
      if (type === 'keyup' && typeof document.onkeyup === 'function') {{
        document.onkeyup(ev);
        return;
      }}
    }} catch (e) {{}}
    document.dispatchEvent(ev);
  }}

  function sendKeyComboToRemote(combo) {{
    if (!focusRemoteCanvasIfAllowed()) {{
      try {{
        window.parent.postMessage({{ type: 'suporte_crd_input_disabled' }}, '*');
      }} catch (e) {{}}
      return;
    }}
    var ctrl = getMeshDesktopController();
    if (combo === 'ctrl_alt_del') {{
      try {{
        if (ctrl && typeof ctrl.sendcad === 'function') {{ ctrl.sendcad(); return; }}
        if (typeof desktop !== 'undefined' && desktop && typeof desktop.sendcad === 'function') {{ desktop.sendcad(); return; }}
        if (typeof deskSendCad === 'function') {{ deskSendCad(); return; }}
      }} catch (e) {{}}
    }}

    var WIN = {{ key: 'Meta', code: 'MetaLeft', keyCode: 91, location: 1 }};
    var CTRL = {{ key: 'Control', code: 'ControlLeft', keyCode: 17, location: 1 }};
    var ALT = {{ key: 'Alt', code: 'AltLeft', keyCode: 18, location: 1 }};
    var SHIFT = {{ key: 'Shift', code: 'ShiftLeft', keyCode: 16, location: 1 }};
    var ESC = {{ key: 'Escape', code: 'Escape', keyCode: 27 }};
    var TAB = {{ key: 'Tab', code: 'Tab', keyCode: 9 }};
    var KEY_R = {{ key: 'r', code: 'KeyR', keyCode: 82 }};
    var KEY_E = {{ key: 'e', code: 'KeyE', keyCode: 69 }};
    var KEY_D = {{ key: 'd', code: 'KeyD', keyCode: 68 }};
    var KEY_X = {{ key: 'x', code: 'KeyX', keyCode: 88 }};

    var seq = [];
    if (combo === 'win') {{
      seq = [[WIN, {{ meta: true }}]];
    }} else if (combo === 'win_r') {{
      seq = [[WIN, {{ meta: true }}], [KEY_R, {{ meta: true }}]];
    }} else if (combo === 'win_e') {{
      seq = [[WIN, {{ meta: true }}], [KEY_E, {{ meta: true }}]];
    }} else if (combo === 'win_d') {{
      seq = [[WIN, {{ meta: true }}], [KEY_D, {{ meta: true }}]];
    }} else if (combo === 'win_x') {{
      seq = [[WIN, {{ meta: true }}], [KEY_X, {{ meta: true }}]];
    }} else if (combo === 'alt_tab') {{
      seq = [[ALT, {{ alt: true }}], [TAB, {{ alt: true }}]];
    }} else if (combo === 'ctrl_shift_esc') {{
      seq = [[CTRL, {{ ctrl: true }}], [SHIFT, {{ ctrl: true, shift: true }}], [ESC, {{ ctrl: true, shift: true }}]];
    }}
    if (!seq.length) return;

    var delay = 0;
    for (var i = 0; i < seq.length; i++) {{
      (function (item, d) {{
        setTimeout(function () {{ dispatchRemoteKey('keydown', item[0], item[1]); }}, d);
      }})(seq[i], delay);
      delay += 35;
    }}
    delay += 45;
    for (var j = seq.length - 1; j >= 0; j--) {{
      (function (item, d) {{
        setTimeout(function () {{ dispatchRemoteKey('keyup', item[0], {{}}); }}, d);
      }})(seq[j], delay);
      delay += 35;
    }}
  }}

  document.addEventListener('change', function (ev) {{
    var t = ev && ev.target;
    if (!t || t.type !== 'checkbox') return;
    var cb = findInputCheckbox();
    if (t === cb) {{
      if (t.checked) {{
        try {{ t.blur(); }} catch (e) {{}}
        setTimeout(focusRemoteCanvasIfAllowed, 40);
        setTimeout(focusRemoteCanvasIfAllowed, 200);
      }} else {{
        callMeshGrabKeyInput(false);
      }}
    }}
  }}, true);

  function onCanvasInteract(ev) {{
    var canvas = findDeskCanvas();
    if (!canvas || !ev || !ev.target) return;
    if (ev.target === canvas || canvas.contains(ev.target)) {{
      if (isInputEnabled()) {{
        setTimeout(focusRemoteCanvasIfAllowed, 0);
      }} else {{
        callMeshGrabKeyInput(false);
      }}
    }} else {{
      // Clicking outside the remote screen (toolbar, dialogs, margins) releases remote keyboard capture
      callMeshGrabKeyInput(false);
    }}
  }}
  document.addEventListener('pointerdown', onCanvasInteract, true);
  document.addEventListener('mousedown', onCanvasInteract, true);

  // Release remote keyboard capture the instant focus leaves the remote screen/tab (e.g., clicking outside onto your own PC, another tab, Chat, or local input)
  window.addEventListener('blur', function () {{
    callMeshGrabKeyInput(false);
  }});
  document.addEventListener('visibilitychange', function () {{
    if (document.hidden) callMeshGrabKeyInput(false);
  }});
  document.addEventListener('focusin', function () {{
    if (isTypingInLocalField()) {{
      callMeshGrabKeyInput(false);
    }}
  }}, true);

  // Bubble phase: let MeshCentral forward the keystroke first, then prevent local browser shortcuts from running on the technician's own browser
  window.addEventListener('keydown', function (ev) {{
    if (!isInputEnabled() || isTypingInLocalField()) return;
    var code = ev.code || '';
    var key = (ev.key || '').toLowerCase();
    var isFnKey = /^F([1-9]|1[0-2])$/.test(code);
    var isBrowserCtrl =
      ev.ctrlKey &&
      !ev.altKey &&
      ['f', 'p', 's', 'r', 'g', 'h', 'j', 'u', 'l', 'd', 'e', 'k', 't', 'w', 'n', 'o'].indexOf(key) !== -1;
    if (isFnKey || isBrowserCtrl || key === 'tab' || key === 'alt' || key === 'meta' || (ev.altKey && (code === 'ArrowLeft' || code === 'ArrowRight'))) {{
      ev.preventDefault();
    }}
  }}, false);

  window.addEventListener('message', function (ev) {{
    if (!ev || !ev.data || typeof ev.data !== 'object') return;
    if (ev.data.type === 'suporte_crd_focus_desk') {{
      focusRemoteCanvasIfAllowed();
    }} else if (ev.data.type === 'suporte_crd_send_combo' && ev.data.combo) {{
      sendKeyComboToRemote(String(ev.data.combo));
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
