/*
 * Local addition to the LedFx frontend: keeps the sliders of an effect's settings steady
 * while they are being dragged.
 *
 * The page used to send every step of a slider to the server at once, and to put back
 * whatever the server answered into the form. With a server a little slow, the answer to
 * an older step landed after the slider had moved on and pulled it back: the thumb stuttered
 * back and forth under the mouse, and the number next to it disagreed with it.
 *
 * Now the changes of one virtual go out one request at a time, the newest value of each
 * setting only, no faster than MIN_GAP apart; and the page asks busy() before it takes
 * anything from the server into the form, and keeps its own values while the answer could
 * be older than them.
 *
 * The bundle calls ledfxEffectSync.send() for each change of a setting and
 * ledfxEffectSync.busy() before it refreshes the form from the server.
 */
(function () {
  "use strict";
  // Milliseconds between two requests for one virtual
  var MIN_GAP = 60;
  // Milliseconds the page goes on trusting its own values after the last change, so that
  // a late answer to an older request, or a refresh that crosses it, cannot undo them
  var SETTLE = 900;
  var states = {};

  function stateOf(id) {
    if (!states[id]) {
      states[id] = { queued: null, type: null, update: null, inflight: false, last: 0, sent: 0, timer: null };
    }
    return states[id];
  }

  function flush(id) {
    var state = stateOf(id);
    if (state.inflight || !state.queued) return;
    var wait = state.sent + MIN_GAP - Date.now();
    if (wait > 0) {
      if (!state.timer) {
        state.timer = setTimeout(function () {
          state.timer = null;
          flush(id);
        }, wait);
      }
      return;
    }
    var patch = state.queued;
    state.queued = null;
    state.inflight = true;
    state.sent = Date.now();
    var done = function () {
      state.inflight = false;
      state.last = Date.now();
      flush(id);
    };
    try {
      Promise.resolve(state.update(id, state.type, patch, false)).then(done, done);
    } catch (error) {
      done();
    }
  }

  window.ledfxEffectSync = {
    // A setting of the virtual's effect changed: patch holds the settings to change
    send: function (id, type, patch, update) {
      var state = stateOf(id);
      // What is waiting was for another effect: it no longer applies
      var waiting = state.type === type ? state.queued || {} : {};
      state.queued = Object.assign({}, waiting, patch);
      state.type = type;
      state.update = update;
      state.last = Date.now();
      flush(id);
    },
    // Whether the page's own values for this effect must be kept over what the server says
    // (a different effect than the one being edited is the server's to say)
    busy: function (id, type) {
      var state = states[id];
      return (
        !!state &&
        state.type === type &&
        (state.inflight || !!state.queued || Date.now() - state.last < SETTLE)
      );
    },
  };
})();
