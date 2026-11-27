/*
 * Local addition to the LedFx frontend: a simulator of the room, and the place to arrange it.
 *
 * A round button at the bottom right of every page opens a panel that draws the room as it
 * is: each LED of the keyboard, the mat, the fans, the pump, the RAM and the wall, at its
 * real place, in the color it shows right now. The previews of the page are shrunk to a few
 * dozen LEDs; this one is fed every LED of the room's virtual by the server (/api/room),
 * about thirty times a second, only while the panel is open.
 *
 * The pencil puts the panel in editing: each device can be dragged to where it really is in
 * the room. What is let go of is sent to the server (PUT /api/room), which keeps it, and
 * every Room effect takes the places of its LEDs from it from then on.
 *
 * Nothing of the bundle is touched: the script adds its own button and panel to the page.
 */
(function () {
  "use strict";
  var KEY = "ledfx-room-sim";
  // Milliseconds between two reads of the layout (the effect playing, a change of devices)
  var REFRESH = 4000;
  // Margin round the room, in desk widths, and the room left round it to move devices in
  var MARGIN = 0.05;
  var EDIT_MARGIN = 0.3;
  var saved = { open: false, big: false };
  try {
    saved = Object.assign(saved, JSON.parse(window.localStorage.getItem(KEY) || "{}"));
  } catch (error) {
    // A private window: the panel starts closed
  }

  var layout = null;
  var frame = null;
  var socket = null;
  var retry = 0;
  var timer = null;
  var refresh = null;
  var dirty = false;
  var running = false;
  var editing = false;
  // How far each device is from its place now (right, up, in desk widths): what the server
  // has, and what it will have once the device being dragged is let go of
  var offsets = {};
  var drag = null;
  var elements = {};
  var geometry = null;

  function remember() {
    try {
      window.localStorage.setItem(KEY, JSON.stringify(saved));
    } catch (error) {
      // The choice lasts until the page closes
    }
  }

  function base() {
    var host = null;
    try {
      host = window.localStorage.getItem("ledfx-host");
    } catch (error) {
      host = null;
    }
    return (host || window.location.origin).replace(/\/+$/, "");
  }

  function say(text) {
    elements.status.textContent = text;
  }

  function offsetOf(kind) {
    return offsets[kind] || [0, 0];
  }

  function serverOffsetOf(kind) {
    return (layout && layout.offsets && layout.offsets[kind]) || [0, 0];
  }

  // ---- what the server says of the room ------------------------------------------------

  function describe(room) {
    var effect = room.effect ? String(room.effect).replace(/_/g, " ") : "aucun effet";
    say(room.pixels + " LED · " + effect);
  }

  function take(room) {
    if (!room || !room.virtual_id) {
      layout = null;
      geometry = null;
      say("Pas de pièce configurée");
      dirty = true;
      return;
    }
    var changed = !layout || layout.pixels !== room.pixels || layout.virtual_id !== room.virtual_id;
    layout = room;
    if (changed) {
      geometry = null;
      frame = null;
    }
    if (!drag) {
      offsets = JSON.parse(JSON.stringify(room.offsets || {}));
      if (!editing) describe(room);
    }
    dirty = true;
  }

  function readLayout() {
    return fetch(base() + "/api/room", { cache: "no-store" })
      .then(function (answer) {
        return answer.json();
      })
      .then(function (room) {
        // A device being dragged would jump back: the next read takes the place it is put in
        if (!drag) take(room);
      })
      .catch(function () {
        say("Serveur injoignable");
      });
  }

  // Tell the server where the devices are (only the moved ones: none puts them all back)
  function save(moved) {
    return fetch(base() + "/api/room", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ offsets: moved }),
    })
      .then(function (answer) {
        return answer.json();
      })
      .then(function (room) {
        if (room && room.virtual_id) {
          geometry = null;
          take(room);
          say("Disposition enregistrée");
        } else {
          say("Disposition refusée");
        }
      })
      .catch(function () {
        say("Impossible d'enregistrer la disposition");
      });
  }

  function movedOnes() {
    var moved = {};
    Object.keys(offsets).forEach(function (kind) {
      var offset = offsets[kind];
      if (offset[0] !== 0 || offset[1] !== 0) moved[kind] = offset;
    });
    return moved;
  }

  function connect() {
    if (!saved.open || socket || !layout) return;
    var url = base().replace(/^http/, "ws") + "/api/room";
    var wanted;
    try {
      wanted = new WebSocket(url);
    } catch (error) {
      return;
    }
    socket = wanted;
    wanted.binaryType = "arraybuffer";
    wanted.onopen = function () {
      retry = 0;
    };
    wanted.onmessage = function (message) {
      var bytes = new Uint8Array(message.data);
      if (layout && bytes.length === layout.pixels * 3) {
        frame = bytes;
        dirty = true;
      }
    };
    wanted.onclose = function () {
      if (socket === wanted) socket = null;
      if (saved.open) {
        retry = Math.min(retry + 1, 5);
        clearTimeout(timer);
        timer = setTimeout(connect, retry * 1000);
      }
    };
  }

  function disconnect() {
    clearTimeout(timer);
    var open = socket;
    socket = null;
    if (open) open.close();
  }

  // ---- drawing the room ----------------------------------------------------------------

  // Where the room's pieces are on the canvas: its scale, and each device's own LED size. The
  // room is taken as the server has it (the devices being dragged are moved on top of that).
  function measure(width, height) {
    var xs = layout.x;
    var ys = layout.y;
    var xmin = Infinity;
    var xmax = -Infinity;
    var ymin = Infinity;
    var ymax = -Infinity;
    var devices = layout.devices.map(function (device) {
      var last = device.first + device.count;
      var home = serverOffsetOf(device.kind);
      var box = [Infinity, Infinity, -Infinity, -Infinity];
      var gaps = [];
      for (var i = device.first; i < last; i++) {
        box[0] = Math.min(box[0], xs[i]);
        box[1] = Math.min(box[1], ys[i]);
        box[2] = Math.max(box[2], xs[i]);
        box[3] = Math.max(box[3], ys[i]);
        // Both where the LED is and where it is without any moving, so that the room
        // stays in view whatever the devices are moved to
        xmin = Math.min(xmin, xs[i], xs[i] - home[0]);
        xmax = Math.max(xmax, xs[i], xs[i] - home[0]);
        ymin = Math.min(ymin, ys[i], ys[i] - home[1]);
        ymax = Math.max(ymax, ys[i], ys[i] - home[1]);
        // How far the nearest of the next few LEDs is: the spacing along the device
        var near = Infinity;
        for (var j = Math.max(device.first, i - 4); j < Math.min(last, i + 5); j++) {
          if (j !== i) near = Math.min(near, Math.hypot(xs[i] - xs[j], ys[i] - ys[j]));
        }
        if (near < Infinity && near > 0) gaps.push(near);
      }
      gaps.sort(function (a, b) {
        return a - b;
      });
      var spacing = gaps.length ? gaps[Math.floor(gaps.length / 2)] : 0.02;
      return { box: box, spacing: spacing, name: device.name, kind: device.kind, first: device.first, last: last };
    });
    var margin = editing ? EDIT_MARGIN : MARGIN;
    var wide = xmax - xmin + 2 * margin;
    var high = ymax - ymin + 2 * margin;
    var scale = Math.min(width / wide, height / high);
    var left = (width - (xmax - xmin) * scale) / 2 - xmin * scale;
    var bottom = (height + (ymax - ymin) * scale) / 2 + ymin * scale;
    return { scale: scale, left: left, bottom: bottom, devices: devices };
  }

  // How far a device has been dragged from where the server has it (right, up)
  function shift(kind) {
    var now = offsetOf(kind);
    var home = serverOffsetOf(kind);
    return [now[0] - home[0], now[1] - home[1]];
  }

  // A device's frame on the canvas: left, top, width, height (the dragging included)
  function outline(device, g, pad) {
    var by = shift(device.kind);
    var x0 = g.left + (device.box[0] + by[0]) * g.scale - pad;
    var y0 = g.bottom - (device.box[3] + by[1]) * g.scale - pad;
    var w = (device.box[2] - device.box[0]) * g.scale + 2 * pad;
    var h = (device.box[3] - device.box[1]) * g.scale + 2 * pad;
    return { x: x0, y: y0, w: w, h: h };
  }

  function draw() {
    var canvas = elements.canvas;
    var ratio = window.devicePixelRatio || 1;
    var cssWidth = canvas.clientWidth;
    var cssHeight = canvas.clientHeight;
    if (!cssWidth || !cssHeight) return;
    if (canvas.width !== Math.round(cssWidth * ratio) || canvas.height !== Math.round(cssHeight * ratio)) {
      canvas.width = Math.round(cssWidth * ratio);
      canvas.height = Math.round(cssHeight * ratio);
      geometry = null;
    }
    var ctx = canvas.getContext("2d");
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = "#07070b";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    if (!layout) return;
    if (!geometry) geometry = measure(canvas.width, canvas.height);
    var g = geometry;
    var xs = layout.x;
    var ys = layout.y;
    var pad = 0.025 * g.scale;
    ctx.font = Math.round(11 * ratio) + "px sans-serif";
    g.devices.forEach(function (device) {
      var box = outline(device, g, pad);
      var active = drag && drag.kind === device.kind;
      ctx.strokeStyle = active
        ? "rgba(120, 170, 255, 0.95)"
        : editing
          ? "rgba(255, 255, 255, 0.4)"
          : "rgba(255, 255, 255, 0.13)";
      ctx.lineWidth = (active ? 2 : 1) * ratio;
      ctx.strokeRect(box.x, box.y, box.w, box.h);
      ctx.fillStyle = active ? "rgba(140, 180, 255, 1)" : "rgba(255, 255, 255, 0.42)";
      var moved = offsetOf(device.kind);
      var label = device.name;
      if (editing && (moved[0] !== 0 || moved[1] !== 0)) {
        label += " (" + moved[0].toFixed(2) + " ; " + moved[1].toFixed(2) + ")";
      }
      if (device.name === "Mur") {
        // The wall runs along the very top: its name goes under its right end
        ctx.textAlign = "right";
        ctx.textBaseline = "top";
        ctx.fillText(label, box.x + box.w - 2 * ratio, box.y + box.h + 3 * ratio);
      } else {
        // The others carry their name under them, where nothing else is
        ctx.textAlign = "left";
        ctx.textBaseline = "top";
        ctx.fillText(label, box.x + 2 * ratio, box.y + box.h + 3 * ratio);
      }
    });
    ctx.textAlign = "left";
    g.devices.forEach(function (device) {
      var radius = Math.max(1.1 * ratio, Math.min(0.34 * device.spacing * g.scale, 5 * ratio));
      var by = shift(device.kind);
      for (var i = device.first; i < device.last; i++) {
        var x = g.left + (xs[i] + by[0]) * g.scale;
        var y = g.bottom - (ys[i] + by[1]) * g.scale;
        ctx.globalCompositeOperation = "source-over";
        ctx.fillStyle = "rgba(255, 255, 255, 0.1)";
        ctx.beginPath();
        ctx.arc(x, y, radius * 0.7, 0, 6.2832);
        ctx.fill();
        if (!frame) continue;
        var r = frame[3 * i];
        var gr = frame[3 * i + 1];
        var b = frame[3 * i + 2];
        if (r + gr + b < 12) continue;
        // A lit LED: a soft halo under a bright core
        ctx.globalCompositeOperation = "lighter";
        ctx.fillStyle = "rgba(" + r + "," + gr + "," + b + ",0.28)";
        ctx.beginPath();
        ctx.arc(x, y, radius * 1.9, 0, 6.2832);
        ctx.fill();
        ctx.fillStyle = "rgb(" + r + "," + gr + "," + b + ")";
        ctx.beginPath();
        ctx.arc(x, y, radius, 0, 6.2832);
        ctx.fill();
      }
    });
    ctx.globalCompositeOperation = "source-over";
  }

  function tick() {
    if (!running) return;
    if (dirty) {
      dirty = false;
      draw();
    }
    window.requestAnimationFrame(tick);
  }

  // ---- arranging the devices -----------------------------------------------------------

  // Where an event is on the canvas, in the canvas's own pixels
  function at(event) {
    var canvas = elements.canvas;
    var rect = canvas.getBoundingClientRect();
    var across = rect.width ? canvas.width / rect.width : 1;
    var down = rect.height ? canvas.height / rect.height : 1;
    return [(event.clientX - rect.left) * across, (event.clientY - rect.top) * down];
  }

  // The device under a point: the smallest of those whose frame holds it (a device lying
  // inside another's frame is the one meant)
  function deviceAt(point) {
    if (!geometry) return null;
    var pad = 0.025 * geometry.scale;
    var found = null;
    var smallest = Infinity;
    geometry.devices.forEach(function (device) {
      var box = outline(device, geometry, pad);
      if (point[0] >= box.x && point[0] <= box.x + box.w && point[1] >= box.y && point[1] <= box.y + box.h) {
        var area = box.w * box.h;
        if (area < smallest) {
          smallest = area;
          found = device;
        }
      }
    });
    return found;
  }

  function clamp(value, limit) {
    return Math.max(-limit, Math.min(limit, value));
  }

  function press(event) {
    if (!editing || !layout) return;
    var point = at(event);
    var device = deviceAt(point);
    if (!device) return;
    drag = { kind: device.kind, from: point, start: offsetOf(device.kind).slice() };
    if (elements.canvas.setPointerCapture && event.pointerId !== undefined) {
      try {
        elements.canvas.setPointerCapture(event.pointerId);
      } catch (error) {
        // A pointer that is gone: the drag ends with the next event
      }
    }
    elements.canvas.style.cursor = "grabbing";
    if (event.preventDefault) event.preventDefault();
    dirty = true;
  }

  function move(event) {
    if (!editing) return;
    if (!drag) {
      var over = deviceAt(at(event));
      elements.canvas.style.cursor = over ? "grab" : "default";
      return;
    }
    if (!geometry) return;
    var point = at(event);
    var limits = layout.limits || [1, 0.6];
    var scale = geometry.scale;
    offsets[drag.kind] = [
      Math.round(clamp(drag.start[0] + (point[0] - drag.from[0]) / scale, limits[0]) * 10000) / 10000,
      Math.round(clamp(drag.start[1] - (point[1] - drag.from[1]) / scale, limits[1]) * 10000) / 10000,
    ];
    say("Déplacement : " + layout.devices.filter(function (d) { return d.kind === drag.kind; })[0].name);
    dirty = true;
  }

  function release() {
    if (!drag) return;
    var kind = drag.kind;
    var before = drag.start;
    var now = offsetOf(kind);
    drag = null;
    elements.canvas.style.cursor = editing ? "grab" : "default";
    if (now[0] === before[0] && now[1] === before[1]) {
      dirty = true;
      return;
    }
    save(movedOnes());
  }

  function setEditing(on) {
    editing = on;
    drag = null;
    geometry = null;
    elements.hint.style.display = on ? "block" : "none";
    elements.reset.style.display = on ? "inline-block" : "none";
    elements.edit.style.background = on ? "#2c5cff" : "none";
    elements.edit.setAttribute("aria-pressed", on ? "true" : "false");
    elements.canvas.style.touchAction = on ? "none" : "auto";
    elements.canvas.style.cursor = on ? "default" : "auto";
    if (layout && !on) describe(layout);
    dirty = true;
  }

  // ---- the button and the panel --------------------------------------------------------

  function fit() {
    var panel = elements.panel;
    panel.style.width = saved.big ? "min(1100px, 96vw)" : "min(620px, 94vw)";
    if (layout) {
      var xs = layout.x;
      var ys = layout.y;
      var wide = Math.max.apply(null, xs) - Math.min.apply(null, xs) + 2 * (editing ? EDIT_MARGIN : MARGIN);
      var high = Math.max.apply(null, ys) - Math.min.apply(null, ys) + 2 * (editing ? EDIT_MARGIN : MARGIN);
      elements.canvas.style.aspectRatio = wide + " / " + high;
    }
    geometry = null;
    dirty = true;
  }

  function setOpen(open) {
    saved.open = open;
    remember();
    elements.panel.style.display = open ? "block" : "none";
    elements.button.setAttribute("aria-pressed", open ? "true" : "false");
    elements.button.style.background = open ? "#2c5cff" : "rgba(28, 28, 32, 0.92)";
    clearInterval(refresh);
    if (open) {
      running = true;
      readLayout().then(function () {
        fit();
        connect();
      });
      refresh = setInterval(readLayout, REFRESH);
      window.requestAnimationFrame(tick);
    } else {
      running = false;
      if (editing) setEditing(false);
      disconnect();
    }
  }

  function make(tag, style, text) {
    var item = document.createElement(tag);
    item.style.cssText = style;
    if (text) item.textContent = text;
    return item;
  }

  function control(label, text, action) {
    var item = make(
      "button",
      "background:none;border:0;color:#cfd2dc;cursor:pointer;font-size:16px;line-height:1;padding:2px 6px;border-radius:4px",
      text
    );
    item.setAttribute("aria-label", label);
    item.title = label;
    item.addEventListener("click", action);
    return item;
  }

  function build() {
    var button = make(
      "button",
      "position:fixed;right:16px;bottom:16px;z-index:1450;width:44px;height:44px;border-radius:50%;" +
        "border:1px solid rgba(255,255,255,0.25);color:#fff;cursor:pointer;display:flex;align-items:center;" +
        "justify-content:center;box-shadow:0 2px 10px rgba(0,0,0,0.5);padding:0;background:rgba(28,28,32,0.92)"
    );
    button.setAttribute("data-no-i18n", "");
    button.setAttribute("aria-label", "Simulateur de la pièce");
    button.title = "Simulateur de la pièce";
    button.innerHTML =
      '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">' +
      '<rect x="2.5" y="4" width="19" height="13" rx="1.5"/><circle cx="7" cy="8.5" r="1.2" fill="currentColor"/>' +
      '<circle cx="12" cy="8.5" r="1.2" fill="currentColor"/><circle cx="17" cy="8.5" r="1.2" fill="currentColor"/>' +
      '<path d="M5 13h14M8 20.5h8"/></svg>';
    button.addEventListener("click", function () {
      setOpen(!saved.open);
    });

    var panel = make(
      "div",
      "position:fixed;right:16px;bottom:70px;z-index:1450;display:none;background:#0d0d12;color:#e6e8ef;" +
        "border:1px solid rgba(255,255,255,0.18);border-radius:10px;box-shadow:0 8px 30px rgba(0,0,0,0.6);" +
        "overflow:hidden;font-family:inherit"
    );
    var head = make(
      "div",
      "display:flex;align-items:center;gap:4px;padding:6px 8px 6px 12px;border-bottom:1px solid rgba(255,255,255,0.1)"
    );
    head.appendChild(make("strong", "font-size:13px;white-space:nowrap;margin-right:4px", "Pièce"));
    var status = make("span", "font-size:12px;opacity:0.65;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap");
    head.appendChild(status);
    var edit = control("Arranger les appareils", "✎", function () {
      setEditing(!editing);
      fit();
    });
    var reset = control("Remettre les appareils à leur place", "↺", function () {
      offsets = {};
      geometry = null;
      save({});
    });
    reset.style.display = "none";
    head.appendChild(edit);
    head.appendChild(reset);
    head.appendChild(
      control("Agrandir ou réduire", "⤢", function () {
        saved.big = !saved.big;
        remember();
        fit();
      })
    );
    head.appendChild(
      control("Fermer", "✕", function () {
        setOpen(false);
      })
    );
    var hint = make(
      "div",
      "display:none;font-size:12px;padding:6px 12px;background:rgba(44,92,255,0.18);color:#cdd8ff",
      "Glissez un appareil pour le placer comme dans la vraie pièce : les effets suivent."
    );
    var canvas = make("canvas", "display:block;width:100%;aspect-ratio:3 / 2");
    canvas.addEventListener("pointerdown", press);
    canvas.addEventListener("pointermove", move);
    canvas.addEventListener("pointerup", release);
    canvas.addEventListener("pointercancel", release);
    // (its words are French already: the translator leaves them alone)
    panel.setAttribute("data-no-i18n", "");
    panel.appendChild(head);
    panel.appendChild(hint);
    panel.appendChild(canvas);
    document.body.appendChild(panel);
    document.body.appendChild(button);
    elements = { button: button, panel: panel, canvas: canvas, status: status, edit: edit, reset: reset, hint: hint };
    if (window.ResizeObserver) {
      new ResizeObserver(function () {
        geometry = null;
        dirty = true;
      }).observe(canvas);
    }
    window.addEventListener("beforeunload", disconnect);
    fit();
    if (saved.open) setOpen(true);
  }

  window.ledfxRoomSim = {
    isOpen: function () {
      return !!saved.open;
    },
    toggle: function () {
      setOpen(!saved.open);
      return saved.open;
    },
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", build);
  } else {
    build();
  }
})();
