/*! HydroColumn Lovelace cards.
 *  Shipped with the HydroColumn Home Assistant integration and auto-loaded by it
 *  (no HACS, no manual resource). These cards only render real entity state and
 *  Home Assistant Recorder history — they never talk to the controller.
 */
(function () {
  "use strict";

  var P = {
    card: "#132318", card2: "#17291D", well: "#0E1A13",
    line: "#223B2A", line2: "#1A2E20",
    ink: "#DCEBD6", ink2: "#8AA890", ink3: "#5F7C67",
    accent: "#8FE38A", good: "#54C56A", warn: "#E6B23C", crit: "#E5654B", info: "#3FA7DE",
    mono: 'ui-monospace,"SF Mono","JetBrains Mono",Menlo,Consolas,monospace',
    sans: 'var(--paper-font-body1_-_font-family, ui-sans-serif, -apple-system, "Helvetica Neue", Arial, sans-serif)',
  };

  var CSS =
    ":host{display:block;container-type:inline-size}" +
    ".hc{background:linear-gradient(180deg," + P.card2 + "," + P.card + ");" +
      "border:1px solid " + P.line + ";border-radius:var(--ha-card-border-radius,16px);" +
      "color:" + P.ink + ";font-family:" + P.sans + ";overflow:hidden}" +
    ".hc-pad{padding:16px}" +
    ".hd{display:flex;align-items:center;gap:9px;margin:0 0 13px}" +
    ".hd h2{font-size:12px;font-weight:600;letter-spacing:.9px;text-transform:uppercase;color:" + P.ink2 + ";margin:0}" +
    ".hd .aux{margin-left:auto;font-family:" + P.mono + ";font-size:11px;color:" + P.ink3 + "}" +
    ".hd .ic{width:17px;height:17px;color:" + P.accent + ";opacity:.9}" +
    /* status */
    ".notice{display:flex;align-items:center;gap:12px;padding:14px 16px;cursor:pointer;" +
      "background:linear-gradient(135deg,color-mix(in srgb,var(--hc-tone) 18%," + P.card2 + ")," + P.card + ");" +
      "border:1px solid color-mix(in srgb,var(--hc-tone) 42%," + P.line + ");border-radius:var(--ha-card-border-radius,16px);" +
      "color:" + P.ink + ";font-family:" + P.sans + "}" +
    ".n-dot{width:11px;height:11px;border-radius:50%;background:var(--hc-tone);box-shadow:0 0 12px color-mix(in srgb,var(--hc-tone) 70%,transparent);flex:none}" +
    ".n-copy{min-width:0}.n-title{font-size:14px;font-weight:650;line-height:1.35}" +
    ".n-sub{margin-top:2px;font-size:11.5px;color:" + P.ink2 + ";line-height:1.35}" +
    ".n-flood{margin-left:auto;display:inline-flex;align-items:center;gap:6px;padding:5px 8px;border-radius:999px;" +
      "background:color-mix(in srgb,var(--flood-tone) 12%," + P.well + ");color:var(--flood-tone);" +
      "font-family:" + P.mono + ";font-size:10.5px;font-weight:600;white-space:nowrap}" +
    ".n-flood i{width:6px;height:6px;border-radius:50%;background:var(--flood-tone);flex:none}" +
    /* stat */
    ".stat-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(144px,1fr));gap:12px}" +
    ".tile{position:relative;overflow:hidden;padding:13px 13px 0;min-height:112px;display:flex;flex-direction:column;" +
      "background:linear-gradient(180deg," + P.card2 + "," + P.card + ");border:1px solid " + P.line + ";border-radius:var(--ha-card-border-radius,16px)}" +
    ".tile::before{content:'';position:absolute;left:0;top:0;bottom:0;width:3px;background:var(--hc-tone," + P.accent + ")}" +
    ".t-top{display:flex;align-items:center;justify-content:space-between;gap:8px}" +
    ".t-lbl{font-size:12px;font-weight:600;color:" + P.ink2 + ";letter-spacing:.4px}" +
    ".t-tr{font-family:" + P.mono + ";font-size:11px;color:" + P.ink3 + "}" +
    ".t-val{font-family:" + P.mono + ";font-weight:600;font-size:32px;line-height:1;margin:11px 0 3px;font-variant-numeric:tabular-nums;letter-spacing:-1px}" +
    ".t-unit{font-size:13px;color:" + P.ink3 + ";margin-left:5px;font-weight:500;letter-spacing:0}" +
    ".t-sub{font-family:" + P.mono + ";font-size:10.5px;color:" + P.ink3 + ";letter-spacing:.2px}" +
    ".t-spark{margin:8px -14px 0;height:40px}" +
    /* bars */
    ".bars{display:flex;flex-direction:column;gap:13px}" +
    ".b-row{display:grid;grid-template-columns:78px 1fr 84px;align-items:center;gap:12px}" +
    ".b-name{font-size:12.5px;font-weight:550;color:" + P.ink + ";display:flex;align-items:center;gap:7px}" +
    ".b-name i{width:8px;height:8px;border-radius:2px;flex:none}" +
    ".b-track{position:relative;height:12px;border-radius:7px;background:" + P.well + ";border:1px solid " + P.line2 + ";overflow:hidden}" +
    ".b-fill{position:absolute;left:0;top:0;bottom:0;border-radius:7px 4px 4px 7px}" +
    ".b-tick{position:absolute;top:-3px;bottom:-3px;width:2px;background:rgba(150,180,155,.5)}" +
    ".b-val{font-family:" + P.mono + ";font-size:12.5px;text-align:right;font-variant-numeric:tabular-nums}" +
    ".b-val b{font-weight:600}.b-val small{display:block;color:" + P.ink3 + ";font-size:10px}" +
    /* pumps */
    ".pumps{display:flex;flex-direction:column;gap:2px}" +
    ".p-row{appearance:none;width:100%;display:grid;grid-template-columns:34px minmax(0,1fr) auto;align-items:center;gap:10px;" +
      "padding:9px 8px;border:0;border-radius:10px;background:transparent;color:" + P.ink + ";font-family:" + P.sans + ";text-align:left;cursor:pointer}" +
    ".p-row:hover,.p-row:focus-visible{background:rgba(143,227,138,.07);outline:none}" +
    ".p-icon{width:30px;height:30px;display:grid;place-items:center;border-radius:9px;background:color-mix(in srgb,var(--p-tone) 14%," + P.well + ")}" +
    ".p-icon ha-icon{--mdc-icon-size:18px;color:var(--p-tone)}" +
    ".p-copy{min-width:0}.p-name{display:block;font-size:13px;font-weight:600;line-height:1.25}" +
    ".p-sub{display:block;margin-top:2px;color:" + P.ink3 + ";font-size:10.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
    ".p-state{padding:4px 8px;border-radius:999px;background:color-mix(in srgb,var(--p-tone) 12%," + P.well + ");" +
      "color:var(--p-tone);font-family:" + P.mono + ";font-size:10.5px;font-weight:600;text-transform:capitalize}" +
    /* system summary */
    ".sys-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px}" +
    ".sys-item{appearance:none;min-width:0;display:flex;align-items:center;gap:9px;padding:8px 6px;border:0;" +
      "border-radius:10px;background:transparent;color:" + P.ink + ";font-family:" + P.sans + ";text-align:left;cursor:pointer}" +
    ".sys-item:hover,.sys-item:focus-visible{background:rgba(143,227,138,.06);outline:none}" +
    ".sys-icon{width:32px;height:32px;display:grid;place-items:center;border-radius:10px;flex:none;background:color-mix(in srgb,var(--sys-tone) 14%," + P.card + ")}" +
    ".sys-icon ha-icon{--mdc-icon-size:19px;color:var(--sys-tone)}" +
    ".sys-copy{min-width:0}.sys-name{display:block;font-size:12px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
    ".sys-state{display:flex;align-items:center;gap:5px;margin-top:3px;color:" + P.ink2 + ";font-size:10.5px;white-space:nowrap}" +
    ".sys-state i{width:6px;height:6px;border-radius:50%;background:var(--sys-tone);flex:none}" +
    /* switches */
    ".sw-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}" +
    ".sw-item{min-width:0;padding:10px;border-radius:12px;background:color-mix(in srgb," + P.well + " 82%,transparent)}" +
    ".sw-info{appearance:none;width:100%;min-width:0;display:flex;align-items:center;gap:9px;padding:0 1px 9px;border:0;background:transparent;" +
      "color:" + P.ink + ";font-family:" + P.sans + ";text-align:left;cursor:pointer}" +
    ".sw-info:focus-visible{outline:1px solid var(--sw-tone);outline-offset:3px;border-radius:7px}" +
    ".sw-icon{width:30px;height:30px;display:grid;place-items:center;border-radius:10px;flex:none;background:color-mix(in srgb,var(--sw-tone) 17%," + P.card + ")}" +
    ".sw-icon ha-icon{--mdc-icon-size:18px;color:var(--sw-tone)}" +
    ".sw-copy{min-width:0}.sw-name{display:block;font-size:12px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
    ".sw-state{display:block;margin-top:2px;color:" + P.ink2 + ";font-size:10.5px}" +
    ".sw-toggle{appearance:none;position:relative;width:100%;height:34px;padding:3px;border:0;border-radius:17px;" +
      "background:color-mix(in srgb," + P.ink3 + " 22%," + P.well + ");cursor:pointer;transition:background .18s ease}" +
    ".sw-toggle span{display:block;width:42%;height:28px;border-radius:14px;background:" + P.ink2 + ";transition:transform .18s ease,background .18s ease}" +
    ".sw-toggle.on{background:color-mix(in srgb,var(--sw-tone) 30%," + P.well + ")}" +
    ".sw-toggle.on span{transform:translateX(138%);background:var(--sw-tone)}" +
    ".sw-toggle:focus-visible{outline:2px solid var(--sw-tone);outline-offset:2px}.sw-toggle:disabled{opacity:.55;cursor:wait}" +
    /* styled native cards */
    ".native{--ha-card-background:transparent;--card-background-color:" + P.card + ";--ha-card-border-width:0px;" +
      "--ha-card-border-color:transparent;--ha-card-box-shadow:none;--primary-text-color:" + P.ink + ";" +
      "--secondary-text-color:" + P.ink2 + ";--disabled-text-color:" + P.ink3 + ";--divider-color:" + P.line + ";" +
      "--state-icon-color:" + P.accent + ";--state-icon-active-color:" + P.good + ";--accent-color:" + P.accent + ";--primary-color:" + P.accent + "}" +
    ".native>*{display:block}" +
    /* chart */
    ".chart{width:100%;height:190px;display:block}" +
    ".legend{display:flex;gap:16px;flex-wrap:wrap;margin-top:2px}" +
    ".legend span{display:inline-flex;align-items:center;gap:7px;font-size:11.5px;color:" + P.ink2 + ";font-family:" + P.mono + "}" +
    ".legend i{width:11px;height:3px;border-radius:2px}" +
    ".muted{color:" + P.ink3 + ";font-family:" + P.mono + ";font-size:12px;padding:6px 2px}" +
    "@container(max-width:420px){.hc-pad{padding:14px 12px}.b-row{grid-template-columns:64px minmax(0,1fr) 68px;gap:8px}" +
      ".p-row{grid-template-columns:30px minmax(0,1fr) auto;gap:8px;padding:8px 4px}.p-icon{width:28px;height:28px}.p-state{padding:3px 6px;font-size:10px}" +
      ".notice{padding:12px 13px;gap:9px}.n-title{font-size:13px}.n-flood{padding:4px 6px;font-size:10px}" +
      ".sys-grid{grid-template-columns:repeat(3,minmax(0,1fr));gap:2px}.sys-item{gap:6px;padding:8px 3px}.sys-icon{width:28px;height:28px}" +
      ".sw-grid{gap:4px}.sw-item{padding:8px 5px}.sw-info{gap:5px}.sw-icon{width:27px;height:27px}.sw-name{font-size:11px}}";

  var UID = 0;

  function num(x) { var n = Number(x); return isFinite(n) ? n : null; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function isBad(s) { return !s || s.state === "unavailable" || s.state === "unknown" || s.state === "" || s.state == null; }
  function applySpacing(element, cfg) {
    var spacing = Number(cfg && cfg.spacing_after);
    element.style.marginBlockEnd = isFinite(spacing) && spacing > 0 ? spacing + "px" : "";
  }
  function serviceErrorMessage(error) {
    var message = typeof error === "string" ? error : error && error.message;
    if (!message && error && error.body) message = error.body.message;
    return typeof message === "string" && message.trim()
      ? message.trim()
      : "The controller rejected the request.";
  }
  function showToast(element, message) {
    element.dispatchEvent(new CustomEvent("hass-notification", {
      bubbles: true,
      composed: true,
      detail: { message: message },
    }));
  }

  // ---- SVG drawing (ported from the verified concept) ----
  function sparkSVG(vals, color, w, h) {
    if (!vals || vals.length < 2) return "";
    var pad = 4, mn = Math.min.apply(null, vals), mx = Math.max.apply(null, vals), rng = (mx - mn) || 1;
    var X = function (i) { return pad + i * (w - 2 * pad) / (vals.length - 1); };
    var Y = function (v) { return h - pad - ((v - mn) / rng) * (h - 2 * pad - 4); };
    var L = vals.map(function (v, i) { return (i ? "L" : "M") + X(i).toFixed(1) + " " + Y(v).toFixed(1); }).join(" ");
    var A = L + " L " + X(vals.length - 1).toFixed(1) + " " + h + " L " + pad + " " + h + " Z";
    var id = "sp" + (++UID);
    return '<svg width="100%" height="100%" viewBox="0 0 ' + w + " " + h + '" preserveAspectRatio="none">' +
      '<defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0" stop-color="' + color + '" stop-opacity=".33"/><stop offset="1" stop-color="' + color + '" stop-opacity="0"/>' +
      "</linearGradient></defs>" +
      '<path d="' + A + '" fill="url(#' + id + ')"/>' +
      '<path d="' + L + '" fill="none" stroke="' + color + '" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>';
  }

  function chartSVG(series, hours, w, h) {
    var m = { t: 10, r: 14, b: 22, l: 36 };
    var all = [];
    series.forEach(function (s) { s.pts.forEach(function (p) { all.push(p.v); }); });
    if (all.length < 2) return '<text x="' + (w / 2) + '" y="' + (h / 2) + '" text-anchor="middle" font-size="12" font-family="' + P.mono + '" fill="' + P.ink3 + '">awaiting history…</text>';
    var mn = Math.min.apply(null, all), mx = Math.max.apply(null, all);
    var padv = (mx - mn) * 0.18 || 1; mn -= padv; mx += padv;
    var tEnd = Date.now(), tStart = tEnd - hours * 3600 * 1000;
    var X = function (t) { return m.l + (Math.max(tStart, Math.min(tEnd, t)) - tStart) / (tEnd - tStart) * (w - m.l - m.r); };
    var Y = function (v) { return m.t + (1 - (v - mn) / (mx - mn)) * (h - m.t - m.b); };
    var g = "";
    for (var i = 0; i <= 3; i++) {
      var v = mn + (mx - mn) * i / 3, y = Y(v);
      g += '<line x1="' + m.l + '" y1="' + y.toFixed(1) + '" x2="' + (w - m.r) + '" y2="' + y.toFixed(1) + '" stroke="' + P.line2 + '" stroke-width="1"/>';
      g += '<text x="' + (m.l - 6) + '" y="' + (y + 3.5).toFixed(1) + '" text-anchor="end" font-size="9.5" font-family="' + P.mono + '" fill="' + P.ink3 + '">' + (+v.toFixed(v > 10 ? 0 : 2)) + "</text>";
    }
    var labels = [hours, Math.round(hours * 0.75), Math.round(hours / 2), Math.round(hours / 4), 0];
    labels.forEach(function (hh, i, a) {
      var x = m.l + i * (w - m.l - m.r) / (a.length - 1);
      var tx = hh === 0 ? "now" : "-" + hh + "h";
      g += '<text x="' + x.toFixed(1) + '" y="' + (h - 6) + '" text-anchor="' + (i === 0 ? "start" : i === a.length - 1 ? "end" : "middle") + '" font-size="9.5" font-family="' + P.mono + '" fill="' + P.ink3 + '">' + tx + "</text>";
    });
    var paths = "";
    series.forEach(function (s) {
      var pts = s.pts.map(function (p) { return [X(p.t), Y(p.v)]; });
      if (pts.length < 2) return;
      var L = pts.map(function (p, i) { return (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1); }).join(" ");
      if (series.length === 1) {
        var id = "ca" + (++UID);
        var A = L + " L " + pts[pts.length - 1][0].toFixed(1) + " " + Y(mn).toFixed(1) + " L " + pts[0][0].toFixed(1) + " " + Y(mn).toFixed(1) + " Z";
        paths += '<defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + s.color + '" stop-opacity=".28"/><stop offset="1" stop-color="' + s.color + '" stop-opacity="0"/></linearGradient></defs><path d="' + A + '" fill="url(#' + id + ')"/>';
      }
      paths += '<path d="' + L + '" fill="none" stroke="' + s.color + '" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>';
      var last = pts[pts.length - 1];
      paths += '<circle cx="' + last[0].toFixed(1) + '" cy="' + last[1].toFixed(1) + '" r="3" fill="' + s.color + '"/><circle cx="' + last[0].toFixed(1) + '" cy="' + last[1].toFixed(1) + '" r="6" fill="' + s.color + '" opacity=".18"/>';
    });
    return g + paths;
  }

  // ---- styled wrappers around Home Assistant built-in cards ----
  // The inner card is still Home Assistant's own implementation. In particular,
  // history graphs keep their native Recorder query, hover tooltip and more-info
  // behavior; this element only supplies the HydroColumn surface and color vars.
  class HCNativeCard extends HTMLElement {
    constructor() {
      super();
      this._root = this.attachShadow({ mode: "open" });
      this._cfg = null; this._hass = null; this._card = null; this._generation = 0;
    }
    setConfig(cfg) { this._cfg = cfg; applySpacing(this, cfg); this._create(); }
    set hass(hass) { this._hass = hass; if (this._card) this._card.hass = hass; }
    get hass() { return this._hass; }
    connectedCallback() { if (this._cfg && !this._card) this._create(); }
    getCardSize() {
      if (this._card && typeof this._card.getCardSize === "function") return this._card.getCardSize();
      return this._nativeType() === "history-graph" ? 5 : 1 + Math.ceil((this._cfg && this._cfg.entities || []).length * 0.6);
    }
    getGridOptions() { return { columns: 12, rows: "auto" }; }
    _nativeType() { return "entities"; }
    _frame(message) {
      this._root.innerHTML = "<style>" + CSS + "</style><ha-card class='hc native'>" + (message || "") + "</ha-card>";
      return this._root.querySelector("ha-card");
    }
    async _create() {
      if (!this._cfg || typeof window.loadCardHelpers !== "function") return;
      var generation = ++this._generation;
      this._card = null;
      var frame = this._frame();
      try {
        var helpers = await window.loadCardHelpers();
        if (generation !== this._generation) return;
        var nativeCfg = Object.assign({}, this._cfg, { type: this._nativeType() });
        var card = helpers.createCardElement(nativeCfg);
        this._card = card;
        if (this._hass) card.hass = this._hass;
        frame.appendChild(card);
      } catch (err) {
        if (generation !== this._generation) return;
        this._frame("<div class='muted'>Unable to load this Home Assistant card.</div>");
        console.error("HydroColumn could not create native Lovelace card", err);
      }
    }
  }

  class HCHistory extends HCNativeCard {
    setConfig(cfg) {
      if (!cfg || !Array.isArray(cfg.entities) || !cfg.entities.length) throw new Error("hydrocolumn-history: 'entities' list is required");
      super.setConfig(cfg);
    }
    _nativeType() { return "history-graph"; }
  }

  class HCEntities extends HCNativeCard {
    setConfig(cfg) {
      if (!cfg || !Array.isArray(cfg.entities) || !cfg.entities.length) throw new Error("hydrocolumn-entities: 'entities' list is required");
      super.setConfig(cfg);
    }
  }

  // ---- base card ----
  class HCBase extends HTMLElement {
    constructor() {
      super();
      this._root = this.attachShadow({ mode: "open" });
      this._cfg = null; this._hass = null; this._hist = {}; this._nextHistoryAt = 0;
      this._sig = ""; this._fetching = false; this._dead = false;
    }
    setConfig(cfg) { this._cfg = cfg || {}; applySpacing(this, cfg); this._sig = ""; if (this._hass) this._update(true); }
    set hass(hass) { this._hass = hass; this._update(false); }
    get hass() { return this._hass; }
    getCardSize() { return 3; }
    connectedCallback() { this._dead = false; if (this._hass && this._cfg) this._update(true); }
    disconnectedCallback() { this._dead = true; }

    _entities() { return []; }
    _historyEntities() { return []; }
    _hours() { return this._cfg.hours || 24; }
    _lang() { return (this._hass && this._hass.locale && this._hass.locale.language) || undefined; }
    _so(id) { return this._hass && this._hass.states ? this._hass.states[id] : undefined; }
    _fmt(v, d) {
      if (v === null || v === undefined || v === "") return "—";
      var n = Number(v); if (!isFinite(n)) return esc(v);
      d = d == null ? 1 : d;
      try { return n.toLocaleString(this._lang(), { minimumFractionDigits: d, maximumFractionDigits: d }); }
      catch (e) { return n.toFixed(d); }
    }
    _sigOf() {
      var h = this._hass; if (!h) return "";
      return this._entities().map(function (id) { var s = h.states[id]; return id + ":" + (s ? s.state : "?"); }).join("|");
    }
    _update(force) {
      if (!this._hass || !this._cfg) return;
      var sig = this._sigOf(), changed = force || sig !== this._sig;
      this._sig = sig;
      var ids = this._historyEntities();
      if (ids.length && Date.now() >= this._nextHistoryAt) this._fetch(ids, this._hours());
      if (changed) this._render();
    }
    async _fetch(ids, hours) {
      if (this._fetching || !this._hass.callWS) return;
      this._fetching = true;
      var end = new Date(), start = new Date(end.getTime() - hours * 3600 * 1000);
      try {
        var res = await this._hass.callWS({
          type: "history/history_during_period",
          start_time: start.toISOString(), end_time: end.toISOString(),
          entity_ids: ids, minimal_response: true, no_attributes: true, significant_changes_only: false,
        });
        var out = {};
        ids.forEach(function (id) {
          var arr = (res && res[id]) || [];
          out[id] = arr.map(function (p) { return { t: (p.lu || p.lc || 0) * 1000, v: num(p.s) }; }).filter(function (p) { return p.v !== null; });
        });
        this._hist = out;
      } catch (_) {
        // Keep the last history and continue displaying live values.
        return;
      } finally {
        this._fetching = false;
        this._nextHistoryAt = Date.now() + 120000;
      }
      if (!this._dead) this._render();
    }
    _shell(inner, pad) {
      this._root.innerHTML = "<style>" + CSS + "</style><div class='hc" + (pad === false ? "" : " hc-pad") + "'>" + inner + "</div>";
    }
    _head(title, icon, aux) {
      return "<div class='hd'>" + (icon ? icon : "") + "<h2>" + esc(title) + "</h2>" + (aux ? "<span class='aux'>" + esc(aux) + "</span>" : "") + "</div>";
    }
    _moreInfo(entityId) {
      this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: entityId } }));
    }
  }

  // ---- hydrocolumn-status ----
  class HCStatus extends HCBase {
    setConfig(cfg) { if (!cfg || !cfg.entity) throw new Error("hydrocolumn-status: 'entity' is required"); super.setConfig(cfg); }
    getCardSize() { return 1; }
    _entities() { return [this._cfg.entity, this._cfg.flood_entity].filter(Boolean); }
    _render() {
      var s = this._so(this._cfg.entity), state = isBad(s) ? "unavailable" : String(s.state).toLowerCase();
      var variants = {
        normal: [P.good, "System monitoring is normal.", ""],
        warning: [P.warn, "Controller warning active.", "Review current alerts before dosing."],
        fault: [P.crit, "Controller fault active.", "Open the controller status entity for details."],
        battery_backup: [P.info, "Battery Backup Mode is active.", "Normal lighting and dosing are paused."],
        unavailable: [P.ink3, "Controller status is unavailable.", "Waiting for the next successful update."],
      };
      var v = variants[state] || [P.warn, "Controller status: " + state, "Review the controller status entity for details."];
      var flood = this._cfg.flood_entity ? this._so(this._cfg.flood_entity) : null;
      var floodBad = this._cfg.flood_entity && isBad(flood), floodOn = !floodBad && flood && String(flood.state).toLowerCase() === "on";
      var floodTone = floodBad ? P.ink3 : floodOn ? P.crit : P.good;
      var floodLabel = floodBad ? "Flood unavailable" : floodOn ? "Flood detected" : "Flood clear";
      this._root.innerHTML = "<style>" + CSS + "</style><div class='notice' role='button' tabindex='0' style='--hc-tone:" + v[0] + "'>" +
        "<span class='n-dot'></span><div class='n-copy'><div class='n-title'>" + esc(v[1]) + "</div>" +
        (v[2] ? "<div class='n-sub'>" + esc(v[2]) + "</div>" : "") + "</div>" +
        (this._cfg.flood_entity ? "<span class='n-flood' style='--flood-tone:" + floodTone + "'><i></i>" + esc(floodLabel) + "</span>" : "") + "</div>";
      var self = this, notice = this._root.querySelector(".notice");
      notice.addEventListener("click", function () { self._moreInfo(self._cfg.entity); });
      notice.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") { event.preventDefault(); self._moreInfo(self._cfg.entity); }
      });
    }
  }

  // ---- shared stat tile (used by hydrocolumn-stat and hydrocolumn-stats) ----
  function statTileHTML(ctx, cfg) {
    var id = cfg.entity, s = ctx._so(id);
    var name = cfg.name || (s && s.attributes && s.attributes.friendly_name) || id;
    var unit = (s && s.attributes && s.attributes.unit_of_measurement) || cfg.unit || "";
    var d = cfg.digits != null ? cfg.digits : 1;
    var color = cfg.color || P.accent;
    var bad = isBad(s);
    var val = bad ? "—" : ctx._fmt(s.state, d);
    var vals = (ctx._hist[id] || []).map(function (p) { return p.v; });
    if (!bad) { var lv = num(s.state); if (lv !== null) vals = vals.concat([lv]); }
    var trend = "", sub = unit ? esc(unit) : "";
    if (vals.length >= 2) {
      var delta = vals[vals.length - 1] - vals[0], mn = Math.min.apply(null, vals), mx = Math.max.apply(null, vals);
      var ar = Math.abs(delta) < Math.pow(10, -d) ? "–" : (delta > 0 ? "▲" : "▼");
      trend = ar + " " + ctx._fmt(Math.abs(delta), d);
      sub = ctx._hours() + "h " + ctx._fmt(mn, d) + "–" + ctx._fmt(mx, d);
    }
    var spark = bad ? "" : sparkSVG(vals, color, 160, 40);
    return "<div class='tile' style='--hc-tone:" + color + "'>" +
        "<div class='t-top'><span class='t-lbl'>" + esc(name) + "</span><span class='t-tr'>" + esc(trend) + "</span></div>" +
        "<div class='t-val'>" + esc(val) + "<span class='t-unit'>" + esc(unit) + "</span></div>" +
        "<div class='t-sub'>" + sub + "</div>" +
        "<div class='t-spark'>" + spark + "</div>" +
      "</div>";
  }

  // ---- hydrocolumn-stat (single tile) ----
  class HCStat extends HCBase {
    setConfig(cfg) { if (!cfg || !cfg.entity) throw new Error("hydrocolumn-stat: 'entity' is required"); super.setConfig(cfg); }
    getCardSize() { return 2; }
    _entities() { return this._cfg.entity ? [this._cfg.entity] : []; }
    _historyEntities() { return this._entities(); }
    _render() {
      this._root.innerHTML = "<style>" + CSS + "</style>" + statTileHTML(this, this._cfg);
    }
  }

  // ---- hydrocolumn-stats (responsive tile row that reflows to fit) ----
  class HCStats extends HCBase {
    setConfig(cfg) {
      if (!cfg || !Array.isArray(cfg.metrics) || !cfg.metrics.length) {
        throw new Error("hydrocolumn-stats: 'metrics' list is required");
      }
      super.setConfig(cfg);
    }
    getCardSize() { return 2 + Math.ceil(this._cfg.metrics.length / 3); }
    _entities() {
      return this._cfg.metrics.map(function (m) { return m.entity; }).filter(Boolean);
    }
    _historyEntities() { return this._entities(); }
    _render() {
      var self = this;
      var tiles = this._cfg.metrics.map(function (m) { return statTileHTML(self, m); }).join("");
      this._root.innerHTML = "<style>" + CSS + "</style><div class='stat-grid'>" + tiles + "</div>";
    }
  }

  // ---- hydrocolumn-bars ----
  class HCBars extends HCBase {
    setConfig(cfg) { if (!cfg || !Array.isArray(cfg.bars)) throw new Error("hydrocolumn-bars: 'bars' list is required"); super.setConfig(cfg); }
    getCardSize() { return 1 + Math.ceil(this._cfg.bars.length * 0.6); }
    _entities() {
      var entities = [];
      this._cfg.bars.forEach(function (bar) {
        if (bar.value) entities.push(bar.value);
        if (bar.secondary) entities.push(bar.secondary);
      });
      return Array.from(new Set(entities));
    }
    _render() {
      var cfg = this._cfg, low = cfg.low != null ? cfg.low : 20, warn = cfg.warn != null ? cfg.warn : 30, self = this;
      var rows = cfg.bars.map(function (b) {
        var s = self._so(b.value), pct = num(s && s.state);
        var c = pct == null ? P.ink3 : pct < low ? P.crit : pct < warn ? P.warn : P.good;
        var role = b.color || P.accent;
        var w = pct == null ? 0 : Math.max(0, Math.min(100, pct));
        var sec = "";
        if (b.secondary) { var ss = self._so(b.secondary); if (ss && !isBad(ss)) sec = self._fmt(ss.state, 1) + (ss.attributes.unit_of_measurement ? " " + esc(ss.attributes.unit_of_measurement) : ""); }
        var name = b.name || (s && s.attributes && s.attributes.friendly_name) || b.value;
        var tick = "<div class='b-tick' style='left:" + low + "%'></div>";
        return "<div class='b-row'>" +
          "<div class='b-name'><i style='background:" + role + "'></i>" + esc(name) + "</div>" +
          "<div class='b-track'><div class='b-fill' style='width:" + w + "%;background:linear-gradient(90deg," + c + ",color-mix(in srgb," + c + " 70%,#fff 4%))'></div>" + tick + "</div>" +
          "<div class='b-val'><b style='color:" + c + "'>" + (pct == null ? "—" : self._fmt(pct, 1) + "%") + "</b><small>" + sec + "</small></div>" +
          "</div>";
      }).join("");
      var icon = cfg.icon || "";
      this._shell(this._head(cfg.title || "Levels", icon, cfg.aux || "") + "<div class='bars'>" + rows + "</div>");
    }
  }

  // ---- hydrocolumn-pumps ----
  class HCPumps extends HCBase {
    setConfig(cfg) { if (!cfg || !Array.isArray(cfg.entities)) throw new Error("hydrocolumn-pumps: 'entities' list is required"); super.setConfig(cfg); }
    getCardSize() { return 1 + Math.ceil(this._cfg.entities.length * 0.7); }
    _entities() { return this._cfg.entities.map(function (item) { return typeof item === "string" ? item : item.entity; }).filter(Boolean); }
    _sigOf() {
      // A dose can start and finish between two idle readings.
      return JSON.stringify(this._entities().map((id) => {
        var s = this._so(id), attrs = (s && s.attributes) || {};
        return [id, s && s.state, attrs.friendly_name, attrs.solution_label, attrs.solution, attrs.last_dose_ml];
      }));
    }
    _render() {
      var self = this;
      var rows = this._cfg.entities.map(function (item) {
        var id = typeof item === "string" ? item : item.entity, s = self._so(id);
        var name = (typeof item === "object" && item.name) || (s && s.attributes && s.attributes.friendly_name) || id;
        var state = isBad(s) ? "unavailable" : String(s.state);
        var normalized = state.toLowerCase();
        var tone = /fault|error|failed/.test(normalized) ? P.crit : /blocked|hold|paused/.test(normalized) ? P.warn : /dosing|running|active/.test(normalized) ? P.info : normalized === "unavailable" ? P.ink3 : P.good;
        var attrs = (s && s.attributes) || {};
        var detail = attrs.solution_label || attrs.solution || "Dosing channel";
        if (attrs.last_dose_ml != null) detail += " · last dose " + self._fmt(attrs.last_dose_ml, 1) + " mL";
        return "<button class='p-row' data-entity='" + esc(id) + "' style='--p-tone:" + tone + "'>" +
          "<span class='p-icon'><ha-icon icon='mdi:pump'></ha-icon></span>" +
          "<span class='p-copy'><span class='p-name'>" + esc(name) + "</span><span class='p-sub'>" + esc(detail) + "</span></span>" +
          "<span class='p-state'>" + esc(state.replace(/_/g, " ")) + "</span></button>";
      }).join("");
      this._shell(this._head(this._cfg.title || "Dosing pumps", "<ha-icon class='ic' icon='mdi:pump'></ha-icon>", "") + "<div class='pumps'>" + rows + "</div>");
      this._root.querySelectorAll(".p-row").forEach(function (row) {
        row.addEventListener("click", function () { self._moreInfo(row.dataset.entity); });
      });
    }
  }

  // ---- hydrocolumn-system ----
  class HCSystem extends HCBase {
    setConfig(cfg) { if (!cfg || !Array.isArray(cfg.entities)) throw new Error("hydrocolumn-system: 'entities' list is required"); super.setConfig(cfg); }
    getCardSize() { return 2; }
    _entities() { return this._cfg.entities.map(function (item) { return item.entity; }).filter(Boolean); }
    _render() {
      var self = this;
      var items = this._cfg.entities.map(function (item) {
        var s = self._so(item.entity), unavailable = isBad(s);
        var on = !unavailable && String(s.state).toLowerCase() === "on";
        var tone = unavailable ? P.ink3 : item.alert ? (on ? P.crit : P.good) : (on ? (item.color || P.good) : P.ink3);
        var label = unavailable ? "Unavailable" : on ? item.on_label : item.off_label;
        return "<button class='sys-item' data-entity='" + esc(item.entity) + "' style='--sys-tone:" + tone + "'>" +
          "<span class='sys-icon'><ha-icon icon='" + esc(item.icon || "mdi:circle-outline") + "'></ha-icon></span>" +
          "<span class='sys-copy'><span class='sys-name'>" + esc(item.name || item.entity) + "</span>" +
          "<span class='sys-state'><i></i>" + esc(label) + "</span></span></button>";
      }).join("");
      this._shell("<div class='sys-grid'>" + items + "</div>");
      this._root.querySelectorAll(".sys-item").forEach(function (item) {
        item.addEventListener("click", function () { self._moreInfo(item.dataset.entity); });
      });
    }
  }

  // ---- hydrocolumn-switches ----
  class HCSwitches extends HCBase {
    setConfig(cfg) { if (!cfg || !Array.isArray(cfg.entities)) throw new Error("hydrocolumn-switches: 'entities' list is required"); super.setConfig(cfg); }
    getCardSize() { return 3; }
    _entities() { return this._cfg.entities.map(function (item) { return item.entity; }).filter(Boolean); }
    _render() {
      var self = this;
      var items = this._cfg.entities.map(function (item) {
        var s = self._so(item.entity), unavailable = isBad(s);
        var on = !unavailable && String(s.state).toLowerCase() === "on";
        var tone = item.color || P.accent;
        var state = unavailable ? "Unavailable" : on ? "On" : "Off";
        return "<div class='sw-item' style='--sw-tone:" + tone + "'>" +
          "<button class='sw-info' data-more='" + esc(item.entity) + "'><span class='sw-icon'><ha-icon icon='" + esc(item.icon || "mdi:toggle-switch") + "'></ha-icon></span>" +
          "<span class='sw-copy'><span class='sw-name'>" + esc(item.name || item.entity) + "</span><span class='sw-state'>" + state + "</span></span></button>" +
          "<button class='sw-toggle" + (on ? " on" : "") + "' data-toggle='" + esc(item.entity) + "' aria-pressed='" + on + "' aria-label='Toggle " + esc(item.name || item.entity) + "'" + (unavailable ? " disabled" : "") + "><span></span></button></div>";
      }).join("");
      this._shell("<div class='sw-grid'>" + items + "</div>");
      this._root.querySelectorAll("[data-more]").forEach(function (button) {
        button.addEventListener("click", function () { self._moreInfo(button.dataset.more); });
      });
      this._root.querySelectorAll("[data-toggle]").forEach(function (button) {
        button.addEventListener("click", async function () {
          var entityId = button.dataset.toggle;
          var cfg = self._cfg.entities.find(function (item) { return item.entity === entityId; });
          var message = cfg && cfg.tap_action && cfg.tap_action.confirmation && cfg.tap_action.confirmation.text;
          if (message && !window.confirm(message)) return;
          button.disabled = true;
          try {
            await self._hass.callService(
              "switch",
              button.classList.contains("on") ? "turn_off" : "turn_on",
              { entity_id: entityId },
              undefined,
              false
            );
          } catch (error) {
            showToast(
              self,
              "Unable to change " + (cfg.name || entityId) + ". " + serviceErrorMessage(error)
            );
          } finally {
            button.disabled = false;
          }
        });
      });
    }
  }

  // ---- hydrocolumn-chart ----
  class HCChart extends HCBase {
    setConfig(cfg) { if (!cfg || !Array.isArray(cfg.series) || !cfg.series.length) throw new Error("hydrocolumn-chart: 'series' list is required"); super.setConfig(cfg); }
    getCardSize() { return 5; }
    _entities() { return this._cfg.series.map(function (s) { return s.entity; }); }
    _historyEntities() { return this._entities(); }
    _render() {
      var cfg = this._cfg, self = this;
      var first = this._so(cfg.series[0].entity);
      var unit = cfg.unit || (first && first.attributes && first.attributes.unit_of_measurement) || "";
      var series = cfg.series.map(function (s, i) {
        var pts = (self._hist[s.entity] || []).slice();
        var so = self._so(s.entity);
        if (so && !isBad(so)) { var lv = num(so.state); if (lv !== null) pts = pts.concat([{ t: Date.now(), v: lv }]); }
        return { name: s.name || s.entity, color: s.color || P.accent, pts: pts };
      });
      var W = 560, H = 190;
      var svg = "<svg class='chart' viewBox='0 0 " + W + " " + H + "' preserveAspectRatio='none'>" + chartSVG(series, this._hours(), W, H) + "</svg>";
      var legend = series.length > 1
        ? "<div class='legend'>" + series.map(function (s) { return "<span><i style='background:" + s.color + "'></i>" + esc(s.name) + "</span>"; }).join("") + "</div>"
        : "";
      this._shell(this._head(cfg.title || "Trend", cfg.icon || "", unit) + svg + legend);
    }
  }

  var CARDS = [
    ["hydrocolumn-status", HCStatus, "HydroColumn Status", "Controller health banner"],
    ["hydrocolumn-stat", HCStat, "HydroColumn Stat", "Big value with sparkline and 24h range"],
    ["hydrocolumn-stats", HCStats, "HydroColumn Stats", "Responsive row of stat tiles"],
    ["hydrocolumn-bars", HCBars, "HydroColumn Bars", "Level bars with low/refill thresholds"],
    ["hydrocolumn-pumps", HCPumps, "HydroColumn Pumps", "Dosing pump status list"],
    ["hydrocolumn-system", HCSystem, "HydroColumn System", "Compact system status summary"],
    ["hydrocolumn-switches", HCSwitches, "HydroColumn Switches", "Three-column controller switch card"],
    ["hydrocolumn-history", HCHistory, "HydroColumn History", "Styled Home Assistant history graph with native interactions"],
    ["hydrocolumn-entities", HCEntities, "HydroColumn Entities", "Styled Home Assistant entity list"],
    ["hydrocolumn-chart", HCChart, "HydroColumn Chart", "History area/line chart"],
  ];
  window.customCards = window.customCards || [];
  CARDS.forEach(function (c) {
    if (!customElements.get(c[0])) customElements.define(c[0], c[1]);
    window.customCards.push({ type: c[0], name: c[2], description: c[3], preview: false });
  });
  // eslint-disable-next-line no-console
  console.info("%c HYDROCOLUMN-CARDS %c loaded ", "background:#132318;color:#8FE38A;border-radius:3px 0 0 3px;padding:2px 4px", "background:#8FE38A;color:#0B1610;border-radius:0 3px 3px 0;padding:2px 4px");
})();
