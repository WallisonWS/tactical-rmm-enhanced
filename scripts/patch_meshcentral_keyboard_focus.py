#!/usr/bin/env python3
"""
Safe, idempotent MeshCentral Web UI keyboard-focus & TeamViewer-mode enhancement (V4) for Tactical RMM iframe Take Control.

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
     - Also works around MeshCentral's agent-desktop-0.0.2.js bug where xxKeyDown forgets e.metaKey and drops
       Win+<letter/digit> physical keystrokes when remoteKeyMap == false.
  5. Supports postMessage remote shortcuts ('Win+R', 'Win+E', 'Win+D', 'Win+X', 'Win', 'Alt+Tab',
     'Ctrl+Shift+Esc', 'Ctrl+Alt+Del') from TakeControl.vue — calling native SendKeyMsgKC / SendCtrlAltDelMsg
     directly (bypassing xxKeyDown's metaKey drop bug, AltGr quirks, and remoteKeyMap conversion issues)!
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
  if (window.__suporteCrdInputFocusFixV4) return;
  window.__suporteCrdInputFocusFixV4 = true;

  var metaForwardedVks = {{}};

  function findDeskCanvas() {{
    return (
      document.getElementById('Desk') ||
      document.querySelector('canvas[id*="Desk" i]') ||
      document.querySelector('#p11 canvas') ||
      document.querySelector('canvas')
    );
  }}

  function isVisibleEl(el) {{
    if (!el) return false;
    try {{
      var rect = el.getBoundingClientRect();
      return rect.width > 0 && rect.height > 0;
    }} catch (e) {{
      return true;
    }}
  }}

  function findInputCheckbox() {{
    var exactIds = ['deskInput', 'DeskInput', 'idx_deskInput', 'p11input', 'p11Input', 'deskinput'];
    for (var k = 0; k < exactIds.length; k++) {{
      var el = document.getElementById(exactIds[k]);
      if (el && el.type === 'checkbox') return el;
    }}

    var boxes = document.querySelectorAll('input[type="checkbox"]');
    var fallback = null;
    for (var i = 0; i < boxes.length; i++) {{
      var cb = boxes[i];
      var idLow = (cb.id || '').toLowerCase();
      var ocLow = (cb.getAttribute('onclick') || cb.getAttribute('onchange') || '').toLowerCase();
      var matched =
        idLow.indexOf('deskinput') !== -1 ||
        ocLow.indexOf('deskinput') !== -1 ||
        ocLow.indexOf('setinput') !== -1 ||
        ocLow.indexOf('mouseinput') !== -1 ||
        ocLow.indexOf('desksetinput') !== -1;

      if (!matched) {{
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
          lbl.indexOf('allow input') !== -1 ||
          lbl.indexOf('entrada') !== -1 ||
          (lbl.indexOf('input') === 0 && lbl.length <= 16)
        ) {{
          matched = true;
        }}
      }}
      if (matched) {{
        if (isVisibleEl(cb)) return cb;
        if (!fallback) fallback = cb;
      }}
    }}
    return fallback;
  }}

  function isMeshDesktopCtrl(obj) {{
    return !!(
      obj &&
      typeof obj === 'object' &&
      (typeof obj.SendKeyMsgKC === 'function' ||
        typeof obj.SendKeyMsg === 'function' ||
        typeof obj.sendcad === 'function' ||
        typeof obj.SendCtrlAltDelMsg === 'function')
    );
  }}

  function getMeshDesktopController() {{
    var directCandidates = [];
    try {{
      if (typeof desktop !== 'undefined' && desktop) {{
        directCandidates.push(desktop.m, desktop);
      }}
    }} catch (e) {{}}
    try {{
      if (typeof desk !== 'undefined' && desk) {{
        directCandidates.push(desk.m, desk);
      }}
    }} catch (e) {{}}
    try {{
      if (window.desktop) directCandidates.push(window.desktop.m, window.desktop);
      if (window.desk) directCandidates.push(window.desk.m, window.desk);
    }} catch (e) {{}}

    var connected = null;
    var firstFound = null;
    for (var i = 0; i < directCandidates.length; i++) {{
      var c = directCandidates[i];
      if (isMeshDesktopCtrl(c)) {{
        if (c.State === 3) return c;
        if (!firstFound) firstFound = c;
      }}
    }}

    // Fallback: scan window globals in case default3 or another template renamed the variable
    try {{
      var keys = Object.getOwnPropertyNames(window);
      for (var j = 0; j < keys.length; j++) {{
        var key = keys[j];
        if (!key || key === 'parent' || key === 'top' || key === 'frames' || key === 'self' || key === 'window') continue;
        var val;
        try {{ val = window[key]; }} catch (e) {{ continue; }}
        if (!val || typeof val !== 'object') continue;
        var inner = null;
        try {{
          if (val.m && isMeshDesktopCtrl(val.m)) inner = val.m;
          else if (isMeshDesktopCtrl(val)) inner = val;
        }} catch (e) {{ continue; }}
        if (inner) {{
          if (inner.State === 3) {{ connected = inner; break; }}
          if (!firstFound) firstFound = inner;
        }}
      }}
    }} catch (e) {{}}

    return connected || firstFound;
  }}

  function isInputEnabled() {{
    var cb = findInputCheckbox();
    if (cb) return !!cb.checked;
    var ctrl = getMeshDesktopController();
    if (ctrl) {{
      if (typeof ctrl.MouseInput === 'boolean') return ctrl.MouseInput;
      if (typeof ctrl.KeyInput === 'boolean') return ctrl.KeyInput;
      if (ctrl.State === 3) return true;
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

  function notifyParent(payload) {{
    try {{
      if (window.parent && window.parent !== window) {{
        window.parent.postMessage(payload, '*');
      }}
    }} catch (e) {{}}
  }}

  function sendKeyComboToRemote(combo) {{
    if (!focusRemoteCanvasIfAllowed()) {{
      notifyParent({{ type: 'suporte_crd_input_disabled' }});
      return;
    }}

    var ctrl = getMeshDesktopController();
    if (!ctrl) {{
      notifyParent({{ type: 'suporte_crd_combo_error', reason: 'no_controller', combo: combo }});
      return;
    }}

    if (typeof ctrl.State === 'number' && ctrl.State !== 3) {{
      notifyParent({{ type: 'suporte_crd_combo_error', reason: 'not_connected', state: ctrl.State, combo: combo }});
      return;
    }}

    // Special path for Ctrl+Alt+Del (native MeshCentral SAS packet)
    if (combo === 'ctrl_alt_del') {{
      try {{
        if (typeof ctrl.SendCtrlAltDelMsg === 'function') {{
          ctrl.SendCtrlAltDelMsg();
          notifyParent({{ type: 'suporte_crd_combo_sent', combo: combo, method: 'SendCtrlAltDelMsg' }});
          return;
        }}
        if (typeof ctrl.sendcad === 'function') {{
          ctrl.sendcad();
          notifyParent({{ type: 'suporte_crd_combo_sent', combo: combo, method: 'sendcad' }});
          return;
        }}
        if (typeof desktop !== 'undefined' && desktop && typeof desktop.sendcad === 'function') {{
          desktop.sendcad();
          notifyParent({{ type: 'suporte_crd_combo_sent', combo: combo, method: 'desktop.sendcad' }});
          return;
        }}
        if (typeof deskSendCad === 'function') {{
          deskSendCad();
          notifyParent({{ type: 'suporte_crd_combo_sent', combo: combo, method: 'deskSendCad' }});
          return;
        }}
      }} catch (e) {{
        notifyParent({{ type: 'suporte_crd_combo_error', reason: 'exception', combo: combo }});
        return;
      }}
    }}

    // Windows Virtual-Key codes (expected directly by agent-desktop-0.0.2.js SendKeyMsgKC)
    var VK_LWIN = 91;   // 0x5B
    var VK_CTRL = 17;   // 0x11
    var VK_ALT = 18;    // 0x12
    var VK_SHIFT = 16;  // 0x10
    var VK_ESC = 27;    // 0x1B
    var VK_TAB = 9;     // 0x09
    var VK_R = 82;      // 0x52
    var VK_E = 69;      // 0x45
    var VK_D = 68;      // 0x44
    var VK_X = 88;      // 0x58

    var seq = [];
    if (combo === 'win') {{
      seq = [VK_LWIN];
    }} else if (combo === 'win_r') {{
      seq = [VK_LWIN, VK_R];
    }} else if (combo === 'win_e') {{
      seq = [VK_LWIN, VK_E];
    }} else if (combo === 'win_d') {{
      seq = [VK_LWIN, VK_D];
    }} else if (combo === 'win_x') {{
      seq = [VK_LWIN, VK_X];
    }} else if (combo === 'alt_tab') {{
      seq = [VK_ALT, VK_TAB];
    }} else if (combo === 'ctrl_shift_esc') {{
      seq = [VK_CTRL, VK_SHIFT, VK_ESC];
    }}
    if (!seq.length) return;

    if (typeof ctrl.SendKeyMsgKC !== 'function') {{
      notifyParent({{ type: 'suporte_crd_combo_error', reason: 'no_send_method', combo: combo }});
      return;
    }}

    var ACTION_DOWN = (ctrl.KeyAction && typeof ctrl.KeyAction.DOWN === 'number') ? ctrl.KeyAction.DOWN : 1;
    var ACTION_UP = (ctrl.KeyAction && typeof ctrl.KeyAction.UP === 'number') ? ctrl.KeyAction.UP : 2;

    // Press keys in order, hold modifiers briefly, then release in reverse order
    var delay = 0;
    for (var i = 0; i < seq.length; i++) {{
      (function (vk, d) {{
        setTimeout(function () {{
          try {{ ctrl.SendKeyMsgKC(ACTION_DOWN, vk, false); }} catch (e) {{}}
        }}, d);
      }})(seq[i], delay);
      delay += 50;
    }}
    delay += 75;
    for (var j = seq.length - 1; j >= 0; j--) {{
      (function (vk, d) {{
        setTimeout(function () {{
          try {{ ctrl.SendKeyMsgKC(ACTION_UP, vk, false); }} catch (e) {{}}
        }}, d);
      }})(seq[j], delay);
      delay += 45;
    }}
    setTimeout(function () {{ focusRemoteCanvasIfAllowed(); }}, delay + 20);
    notifyParent({{ type: 'suporte_crd_combo_sent', combo: combo, method: 'SendKeyMsgKC' }});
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

  // Release remote keyboard capture the instant focus leaves the remote screen/tab
  window.addEventListener('blur', function () {{
    metaForwardedVks = {{}};
    callMeshGrabKeyInput(false);
  }});
  document.addEventListener('visibilitychange', function () {{
    if (document.hidden) {{
      metaForwardedVks = {{}};
      callMeshGrabKeyInput(false);
    }}
  }});
  document.addEventListener('focusin', function () {{
    if (isTypingInLocalField()) {{
      callMeshGrabKeyInput(false);
    }}
  }}, true);

  // Ensure physical Win+<letter/digit> keyup sends VK keyup instead of bogus Unicode when we forwarded keydown
  window.addEventListener('keyup', function (ev) {{
    if (!isInputEnabled() || isTypingInLocalField()) return;
    if (ev && typeof ev.key === 'string' && /^[a-zA-Z0-9]$/.test(ev.key)) {{
      var vk = ev.key.toUpperCase().charCodeAt(0);
      if (metaForwardedVks[vk]) {{
        delete metaForwardedVks[vk];
        var ctrl = getMeshDesktopController();
        if (ctrl && ctrl.State === 3 && typeof ctrl.SendKeyMsgKC === 'function') {{
          var ACTION_UP = (ctrl.KeyAction && typeof ctrl.KeyAction.UP === 'number') ? ctrl.KeyAction.UP : 2;
          try {{ ctrl.SendKeyMsgKC(ACTION_UP, vk, false); }} catch (e) {{}}
          ev.preventDefault();
          ev.stopPropagation();
        }}
      }}
    }}
  }}, true);

  // Bubble phase: let MeshCentral forward the keystroke first, prevent local browser hotkeys,
  // and forward physical Win+<letter/digit> that agent-desktop-0.0.2.js xxKeyDown drops when remoteKeyMap == false.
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
    if (ev.metaKey && !ev.ctrlKey && !ev.altKey && !ev.repeat && /^[a-zA-Z0-9]$/.test(ev.key || '')) {{
      var ctrl = getMeshDesktopController();
      if (ctrl && ctrl.State === 3 && !ctrl.remoteKeyMap && typeof ctrl.SendKeyMsgKC === 'function') {{
        var vk = ev.key.toUpperCase().charCodeAt(0);
        var ACTION_DOWN = (ctrl.KeyAction && typeof ctrl.KeyAction.DOWN === 'number') ? ctrl.KeyAction.DOWN : 1;
        metaForwardedVks[vk] = true;
        try {{ ctrl.SendKeyMsgKC(ACTION_DOWN, vk, false); }} catch (e) {{}}
        ev.preventDefault();
      }}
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
    "/meshcentral/node_modules/meshcentral/views/default3.handlebars",
    "/meshcentral/node_modules/meshcentral/views/default3-min.handlebars",
    "/opt/meshcentral/node_modules/meshcentral/views/default.handlebars",
    "/opt/meshcentral/node_modules/meshcentral/views/default-min.handlebars",
    "/opt/meshcentral/node_modules/meshcentral/views/default3.handlebars",
    "/opt/meshcentral/node_modules/meshcentral/views/default3-min.handlebars",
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
