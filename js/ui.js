/* 画面の共通部品：上の帯、下のメニュー、設定の画面、アイコン。
   単語ページ（index.html）と真題（exam/）が同じものを使います。window.HSK_UI で呼び出します。 */
(function () {
  "use strict";

  var PORTAL_URL = "https://tcll1988.github.io/test/";
  var SVG = "http://www.w3.org/2000/svg";
  var choiceSerial = 0;

  var LINES = {
    home: ["M4 11l8-7 8 7v8a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z"],
    down: ["M5 9l7 7 7-7"],
    left: ["M15 5l-7 7 7 7"],
    right: ["M9 5l7 7-7 7"],
    search: ["M17.5 11a6.5 6.5 0 1 1-13 0 6.5 6.5 0 0 1 13 0z", "M16 16l4.5 4.5"],
    settings: ["M4 7h9M19 7h1M4 17h1M11 17h9", "M18.6 7a2.6 2.6 0 1 1-5.2 0 2.6 2.6 0 0 1 5.2 0z", "M10.6 17a2.6 2.6 0 1 1-5.2 0 2.6 2.6 0 0 1 5.2 0z"],
    list: ["M8 4h8a4 4 0 0 1 4 4v8a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4V8a4 4 0 0 1 4-4z", "M8 10h8M8 14h5"],
    practice: ["M5 19l1-4L16 5l3 3L9 18z"],
    exam: ["M6 3h9l4 4v14H6z", "M9.5 13l2 2 4-4"],
    game: ["M8 8h8a5 5 0 0 1 5 5v1a3.5 3.5 0 0 1-6.3 2H9.300a3.5 3.5 0 0 1-6.3-2v-1a5 5 0 0 1 5-5z", "M8 11v3M6.5 12.5h3M16 12.5h.01"],
    grammar: ["M4 7h6v5H4zM14 7h6v5h-6zM7 12v5h10v-5"],
    speaker: ["M16 8a6 6 0 0 1 0 8M18.5 5a10 10 0 0 1 0 14"],
    check: ["M5 12.5l4.5 4.5L19 7.5"],
    close: ["M6 6l12 12M18 6L6 18"]
  };
  var SOLID = {
    speaker: "M4 9h3l5-4v14l-5-4H4z",
    play: "M6 3.5v17l15-8.5z",
    pause: "M6 4h4.5v16H6zM13.5 4H18v16h-4.500z",
    previous: "M5 5h3v14H5zM20 5v14L9 12z",
    next: "M16 5h3v14h-3zM4 5v14l11-7z"
  };

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function icon(name) {
    var svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("class", "icon");
    if (SOLID[name]) {
      var shape = document.createElementNS(SVG, "path");
      shape.setAttribute("d", SOLID[name]);
      shape.setAttribute("fill", "currentColor");
      svg.appendChild(shape);
    }
    (LINES[name] || []).forEach(function (d) {
      var line = document.createElementNS(SVG, "path");
      line.setAttribute("d", d);
      line.setAttribute("class", "line");
      svg.appendChild(line);
    });
    return svg;
  }

  function iconButton(className, name, label) {
    var button = el("button", className);
    button.type = "button";
    button.setAttribute("aria-label", label);
    button.appendChild(icon(name));
    return button;
  }

  // 「1つ選ぶ」設定の行。返す要素の value を読み書きでき、選び直すと change が届きます。
  function choiceRow(name, hook, choices, value) {
    choiceSerial += 1;
    var row = el("div", "choice-row");
    row.setAttribute(hook, "");
    var title = el("span", "choice-row-name", name);
    title.id = "choice-row-" + choiceSerial;
    row.appendChild(title);
    var group = el("div", "seg");
    group.setAttribute("role", "radiogroup");
    group.setAttribute("aria-labelledby", title.id);
    var inputs = choices.map(function (item) {
      var label = el("label", "seg-item");
      var input = el("input");
      input.type = "radio";
      input.name = "choice-" + choiceSerial;
      input.value = String(item[0]);
      label.appendChild(input);
      label.appendChild(el("span", null, item[1]));
      group.appendChild(label);
      return input;
    });
    row.appendChild(group);
    Object.defineProperty(row, "value", {
      get: function () { var on = inputs.find(function (input) { return input.checked; }); return on ? on.value : ""; },
      set: function (next) { inputs.forEach(function (input) { input.checked = input.value === String(next); }); }
    });
    row.value = value;
    return row;
  }

  // 上の帯の高さ。スマートフォンでは固定されるので、すぐ下の部品の位置に使います。
  function measure(root) {
    var bar = root.querySelector(".topbar");
    root.style.setProperty("--topbar-height", (bar ? bar.offsetHeight : 0) + "px");
  }

  // options: root, title, levelLabel, levels [{ key, label, count, active, choose }], sections（メニュー）, actions（右側のボタン）
  function topbar(options) {
    var bar = el("header", "topbar");
    var row = el("div", "topbar-row");
    var portal = el("a", "icon-button");
    portal.href = PORTAL_URL;
    portal.setAttribute("aria-label", "中国語学習ポータルへ");
    portal.setAttribute("data-portal-link", "");
    portal.appendChild(icon("home"));
    row.appendChild(portal);
    row.appendChild(el("h1", "site-title", options.title));
    var toggle = el("button", "level-toggle", options.levelLabel);
    toggle.type = "button";
    toggle.setAttribute("data-level-toggle", "");
    toggle.setAttribute("aria-label", options.levelLabel + "。級を変える");
    toggle.appendChild(icon("down"));
    row.appendChild(toggle);
    row.appendChild(options.sections);
    row.appendChild(el("div", "topbar-search"));
    options.actions.forEach(function (node) { row.appendChild(node); });
    bar.appendChild(row);

    var levels = el("div", "levels");
    levels.setAttribute("role", "group");
    levels.setAttribute("aria-label", "級");
    function choosing(open) {
      bar.classList.toggle("is-choosing-level", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      measure(options.root);
    }
    toggle.setAttribute("aria-expanded", "false");
    toggle.addEventListener("click", function () { choosing(!bar.classList.contains("is-choosing-level")); });
    options.levels.forEach(function (item) {
      var button = el("button");
      button.type = "button";
      button.setAttribute("data-level", String(item.key));
      button.setAttribute("aria-pressed", item.active ? "true" : "false");
      button.appendChild(el("strong", null, item.label));
      button.appendChild(el("span", "level-count", item.count));
      button.addEventListener("click", function () {
        if (item.active) choosing(false);
        else item.choose();
      });
      levels.appendChild(button);
    });
    bar.appendChild(levels);
    return bar;
  }

  // items: { key, label, icon（または字）, active, href または choose, hooks }
  function sections(items) {
    var nav = el("nav", "sections");
    nav.setAttribute("aria-label", "学習エリア");
    items.forEach(function (item) {
      var node = el(item.href ? "a" : "button", "section-button");
      if (item.icon) node.appendChild(icon(item.icon));
      else {
        var letter = el("span", "section-letter", item.letter);
        letter.lang = "zh-CN";
        letter.setAttribute("aria-hidden", "true");
        node.appendChild(letter);
      }
      node.appendChild(el("span", null, item.label));
      Object.keys(item.hooks || {}).forEach(function (name) { node.setAttribute(name, item.hooks[name]); });
      if (item.active) node.setAttribute("aria-current", "page");
      if (item.href) node.href = item.href;
      else {
        node.type = "button";
        node.addEventListener("click", function () { if (!item.active) item.choose(); });
      }
      nav.appendChild(node);
    });
    return nav;
  }

  function settingsButton(open) {
    var button = iconButton("icon-button settings-summary", "settings", "学習設定");
    button.setAttribute("data-settings-open", "");
    button.appendChild(el("span", "settings-label", "設定"));
    button.addEventListener("click", open);
    return button;
  }

  // 設定の画面。body に中身を入れて使います。
  function sheet(onClose) {
    var node = el("dialog", "sheet");
    node.setAttribute("aria-label", "学習設定");
    var head = el("div", "sheet-head");
    head.appendChild(el("h2", null, "設定"));
    var close = el("button", "sheet-close", "閉じる");
    close.type = "button";
    close.setAttribute("data-settings-close", "");
    close.addEventListener("click", function () { closeSheet(node); });
    head.appendChild(close);
    node.appendChild(head);
    node.body = el("div", "sheet-body");
    node.appendChild(node.body);
    node.addEventListener("close", function () { if (node.isConnected) onClose(); });
    node.addEventListener("click", function (event) { if (event.target === node) closeSheet(node); });
    return node;
  }

  function openSheet(node) {
    if (node.hasAttribute("open")) return;
    if (node.showModal) node.showModal();
    else node.setAttribute("open", "");
  }

  function closeSheet(node) {
    if (node.close) node.close();
    else node.removeAttribute("open");
  }

  window.HSK_UI = {
    el: el, icon: icon, iconButton: iconButton, choiceRow: choiceRow, measure: measure,
    topbar: topbar, sections: sections, settingsButton: settingsButton,
    sheet: sheet, openSheet: openSheet, closeSheet: closeSheet
  };
})();
