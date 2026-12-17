// Copyright (c) 2026 Guy Erreich
//
// SPDX-License-Identifier: MIT

// Runs catalog/catalog.js against a tiny page and checks the two filters:
// the use tags on the flat grid, and the kind tabs inside the open window.
// Node has no DOM, so this file supplies only the surface that script uses.

import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const source = fs.readFileSync(path.join(root, "catalog/catalog.js"), "utf8");

function fail(message) {
  console.error(message);
  process.exit(1);
}

function assert(condition, message) {
  if (!condition) {
    fail(message);
  }
}

class ClassList {
  constructor() {
    this.tokens = new Set();
  }

  add(name) {
    this.tokens.add(name);
  }

  remove(name) {
    this.tokens.delete(name);
  }

  contains(name) {
    return this.tokens.has(name);
  }
}

class Element {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.attrs = {};
    this.children = [];
    this.parent = null;
    this.classList = new ClassList();
    this.listeners = {};
    this.id = "";
    this.value = "";
    this.checked = false;
    this.hidden = false;
    this.open = false;
    this._text = "";
  }

  setAttribute(name, value) {
    this.attrs[name] = String(value);
    if (name === "id") {
      this.id = String(value);
    }
  }

  getAttribute(name) {
    return Object.prototype.hasOwnProperty.call(this.attrs, name)
      ? this.attrs[name]
      : null;
  }

  appendChild(child) {
    child.parent = this;
    this.children.push(child);
    return child;
  }

  get textContent() {
    if (this.children.length === 0) {
      return this._text;
    }
    return this.children.map((child) => child.textContent).join("");
  }

  set textContent(value) {
    this.children = [];
    this._text = String(value);
  }

  closest(selector) {
    let node = this;
    while (node) {
      if (matchesCompound(node, selector)) {
        return node;
      }
      node = node.parent;
    }
    return null;
  }

  querySelector(selector) {
    return queryAll(this, selector)[0] || null;
  }

  querySelectorAll(selector) {
    return queryAll(this, selector);
  }

  addEventListener(type, fn) {
    if (!this.listeners[type]) {
      this.listeners[type] = [];
    }
    this.listeners[type].push(fn);
  }

  dispatch(type) {
    const event = {
      type,
      target: this,
      preventDefault() {},
    };
    for (const fn of this.listeners[type] || []) {
      fn(event);
    }
  }

  focus() {}

  cloneNode(deep) {
    const copy = new Element(this.tagName);
    copy.attrs = { ...this.attrs };
    copy.id = this.id;
    copy.classList.tokens = new Set(this.classList.tokens);
    copy._text = this._text;
    copy.hidden = this.hidden;
    copy.value = this.value;
    copy.checked = this.checked;
    if (deep) {
      for (const child of this.children) {
        copy.appendChild(child.cloneNode(true));
      }
    }
    return copy;
  }

  set innerHTML(html) {
    if (html !== "") {
      fail(`catalog.js set innerHTML to ${JSON.stringify(html)}`);
    }
    this.children = [];
    this._text = "";
  }

  showModal() {
    this.open = true;
  }

  close() {
    this.open = false;
    this.dispatch("close");
  }
}

function matchesCompound(el, compound) {
  let index = 0;
  if (/^[a-zA-Z]/.test(compound)) {
    const tag = compound.match(/^[a-zA-Z][\w-]*/)[0];
    if (el.tagName !== tag.toUpperCase()) {
      return false;
    }
    index = tag.length;
  }
  if (compound[index] === ".") {
    const cls = compound.slice(index + 1).match(/^[\w-]+/)[0];
    if (!el.classList.contains(cls)) {
      return false;
    }
    index += 1 + cls.length;
  }
  if (compound[index] === "#") {
    const id = compound.slice(index + 1).match(/^[\w-]+/)[0];
    if (el.id !== id) {
      return false;
    }
    index += 1 + id.length;
  }
  while (compound[index] === "[") {
    const attr = compound.slice(index).match(/^\[([\w-]+)(?:="([^"]+)")?\]/);
    if (!attr || el.getAttribute(attr[1]) === null ||
        (attr[2] !== undefined && el.getAttribute(attr[1]) !== attr[2])) {
      return false;
    }
    index += attr[0].length;
  }
  if (index !== compound.length) {
    fail(`selector not understood: ${compound}`);
  }
  return true;
}

function descendants(node) {
  const found = [];
  for (const child of node.children) {
    found.push(child, ...descendants(child));
  }
  return found;
}

function queryAll(root, selector) {
  let current = [root];
  for (const part of selector.trim().split(/\s+/)) {
    const next = [];
    for (const node of current) {
      for (const el of descendants(node)) {
        if (matchesCompound(el, part)) {
          next.push(el);
        }
      }
    }
    current = next;
  }
  return current;
}

function el(tag, options = {}) {
  const node = new Element(tag);
  if (options.id) {
    node.setAttribute("id", options.id);
  }
  if (options.className) {
    for (const name of options.className.split(/\s+/)) {
      node.classList.add(name);
    }
  }
  if (options.attrs) {
    for (const [name, value] of Object.entries(options.attrs)) {
      node.setAttribute(name, value);
    }
  }
  if (options.text !== undefined) {
    node.textContent = options.text;
  }
  if (options.hidden) {
    node.hidden = true;
  }
  if (options.value !== undefined) {
    node.value = options.value;
  }
  if (options.checked) {
    node.checked = true;
  }
  return node;
}

function card(slug, shelf, label) {
  const link = el("a", {
    className: "card",
    attrs: { "data-plugin": slug, "data-shelf": shelf, href: `#${slug}` },
  });
  link.appendChild(el("span", { className: "card-name", text: label }));
  link.appendChild(el("span", { className: "card-match", hidden: true }));
  const item = el("li");
  item.appendChild(link);
  return item;
}

function group(kind, name, description, opencodeUnavailable = false) {
  const block = el("div", { className: "kind-group", attrs: { "data-kind": kind } });
  block.appendChild(el("h3", { text: kind }));
  const list = el("div", { className: "supplies" });
  const row = el("div", { className: "supply" });
  const term = el("p", { className: "supply-name" });
  term.appendChild(el("code", { text: name }));
  row.appendChild(term);
  row.appendChild(el("p", { className: "supply-desc", text: description }));
  if (kind === "skills") {
    const attrs = { "data-install-skill": name, "data-skill-argument": name };
    if (opencodeUnavailable) {
      attrs["data-opencode-unavailable"] = "true";
    }
    row.appendChild(el("button", { attrs, text: "Install skill" }));
  }
  list.appendChild(row);
  block.appendChild(list);
  return block;
}

// One segmented option: label > radio + text + count slot, as in index.html.
function option(name, value, text, checked = false) {
  const label = el("label");
  const radio = el("input", { attrs: { type: "radio", name }, value, checked });
  const seg = el("span", { className: "seg-text", text });
  const count = el("span", { className: "seg-count" });
  label.appendChild(radio);
  label.appendChild(seg);
  label.appendChild(count);
  return { label, radio, count };
}

function detail(slug, title, shelf, shelfLabel, description, href, groups) {
  const section = el("section", { className: "detail", id: slug });
  section.appendChild(el("h2", { text: title }));
  const meta = el("p", { className: "detail-meta" });
  meta.appendChild(el("span", { className: `tag tag-${shelf}`, text: shelfLabel }));
  meta.appendChild(el("span", { className: "detail-counts", text: "counts" }));
  section.appendChild(meta);
  section.appendChild(el("p", { className: "detail-desc", text: description }));
  for (const block of groups) {
    section.appendChild(block);
  }
  const source = el("p", { className: "source" });
  source.appendChild(el("a", { attrs: { href }, text: "Source on GitHub" }));
  section.appendChild(source);
  return section;
}

const documentElement = el("html");
const body = el("body");
documentElement.appendChild(body);

const form = el("form", { id: "find-form" });
const input = el("input", { id: "find-input", attrs: { type: "search" } });
const useAll = option("use", "all", "All", true);
const useCore = option("use", "core", "Core");
const useWorkflow = option("use", "workflow", "Workflow");
const useStacks = option("use", "stacks", "Stacks");
const useOptions = [useAll, useCore, useWorkflow, useStacks];
const useRadios = useOptions.map((item) => item.radio);
form.appendChild(input);
for (const item of useOptions) {
  form.appendChild(item.label);
}

const emptyState = el("p", { id: "empty-state", hidden: true });
const emptyMessage = el("span", { id: "empty-message" });
emptyState.appendChild(emptyMessage);
const clearButton = el("button", { id: "clear-search", text: "Clear filters" });

const grid = el("ul", { className: "grid" });
const coreCard = card("ankyr", "core", "Ankyr");
const reviewCard = card("ankyr-review", "workflow", "Ankyr Review");
grid.appendChild(coreCard);
grid.appendChild(reviewCard);

const coreDetail = detail(
  "ankyr",
  "Ankyr",
  "core",
  "Core",
  "Core description.",
  "https://example.invalid/ankyr",
  [group("skills", "ankyr-hierarchy", "Folder decisions.")],
);
const reviewDetail = detail(
  "ankyr-review",
  "Ankyr Review",
  "workflow",
  "Workflow",
  "Review description.",
  "https://example.invalid/ankyr-review",
  [
    group("skills", "ankyr-reviewer", "Review a change.", true),
    group("hooks", "subagentStart", "review_loop_budget"),
    group("scripts", "review_loop_budget", "script-only-phrase"),
  ],
);

const reviewRequires = el("p", {
  className: "setup-requires",
});
reviewRequires.appendChild(el("a", { attrs: { href: "#ankyr" }, text: "ankyr" }));
reviewDetail.appendChild(reviewRequires);
const reviewSetup = el("details", { className: "plugin-setup" });
reviewSetup.appendChild(el("summary", {
  className: "setup-toggle",
  text: "Install this plugin",
}));
const reviewMethods = el("div", { className: "setup-methods" });
reviewMethods.appendChild(el("a", {
  className: "setup-method",
  attrs: { href: "https://example.invalid/setup#claude" },
  text: "Claude Code",
}));
reviewSetup.appendChild(reviewMethods);
reviewDetail.appendChild(reviewSetup);
const reviewInstallOptions = el("template", { className: "plugin-install-options" });
reviewInstallOptions.content = el("div");
for (const [index, provider] of ["claude", "codex"].entries()) {
  const methodsId = `test-plugin-${provider}-methods`;
  reviewInstallOptions.content.appendChild(el("input", {
    attrs: { name: "plugin-install-provider", "aria-controls": methodsId },
    value: provider,
    checked: index === 0,
  }));
  const methods = el("div", { id: methodsId, hidden: index !== 0 });
  const method = el("details", { className: "install-method" });
  method.appendChild(el("code", { text: `Install ankyr-review for ${provider}` }));
  methods.appendChild(method);
  reviewInstallOptions.content.appendChild(methods);
}
reviewDetail.appendChild(reviewInstallOptions);

const dialog = el("dialog", { id: "panel" });
const closeButton = el("button", { id: "panel-close" });
const panelTitle = el("h2", { id: "panel-title" });
const panelMeta = el("p", { id: "panel-meta" });
const panelDesc = el("p", { id: "panel-desc" });
const kindAll = option("kind", "all", "All", true);
const kindSkills = option("kind", "skills", "Skills");
const kindAgents = option("kind", "agents", "Agents");
const kindHooks = option("kind", "hooks", "Hooks");
const kindScripts = option("kind", "scripts", "Scripts");
const kindOptions = [kindAll, kindSkills, kindAgents, kindHooks, kindScripts];
const kindRadios = kindOptions.map((item) => item.radio);
const panelKinds = el("fieldset", { id: "panel-kinds" });
for (const item of kindOptions) {
  panelKinds.appendChild(item.label);
}
const panelBody = el("div", { id: "panel-body" });
const panelSource = el("a", { id: "panel-source", attrs: { href: "#" } });
const panelInstall = el("button", { id: "panel-install", hidden: true });
for (const node of [
  panelTitle,
  closeButton,
  panelMeta,
  panelDesc,
  panelKinds,
  panelBody,
  panelSource,
  panelInstall,
]) {
  dialog.appendChild(node);
}

for (const node of [
  form,
  emptyState,
  clearButton,
  grid,
  coreDetail,
  reviewDetail,
  dialog,
]) {
  body.appendChild(node);
}

const install = el("dialog", { id: "install" });
const addMarketplace = el("button", { id: "add-marketplace" });
const installStatus = el("p", { id: "install-status" });
install.appendChild(installStatus);
install.appendChild(el("button", { id: "install-close" }));
const installProviders = ["cursor", "claude", "codex"].map((provider, index) => {
  const id = `install-${provider}-methods`;
  const radio = el("input", {
    attrs: { name: "install-provider", "aria-controls": id },
    value: provider,
    checked: index === 0,
  });
  const methods = el("div", { id, hidden: index !== 0 });
  const cards = ["plugin", "prompt", "cli"].map(() =>
    el("details", {
      className: "install-method",
      attrs: { name: "install-method" },
    })
  );
  for (const card of cards) {
    methods.appendChild(card);
  }
  install.appendChild(radio);
  install.appendChild(methods);
  return { radio, methods, cards };
});
body.appendChild(addMarketplace);
body.appendChild(install);

const pluginInstall = el("dialog", { id: "plugin-install" });
const pluginInstallTitle = el("h2", { id: "plugin-install-title" });
const pluginInstallClose = el("button", { id: "plugin-install-close" });
const pluginInstallBody = el("div", { id: "plugin-install-body" });
const pluginInstallStatus = el("p", { id: "plugin-install-status" });
for (const node of [pluginInstallTitle, pluginInstallClose, pluginInstallBody, pluginInstallStatus]) {
  pluginInstall.appendChild(node);
}
body.appendChild(pluginInstall);

const skillInstall = el("dialog", { id: "skill-install" });
const skillTitle = el("h2", { id: "skill-install-title" });
const skillClose = el("button", { id: "skill-install-close" });
const skillCommand = el("code", {
  id: "install-skill-command",
  text: "ankyr install skill {argument} --target {target} --scope project",
});
const skillPrompt = el("code", {
  id: "install-skill-prompt", text: "Install only {skill} for {agent} with --target {target}",
});
const skillUnavailable = el("p", { id: "skill-install-unavailable", hidden: true });
const skillProviders = ["cursor", "opencode"].map((target) => el("input", {
  attrs: { name: "skill-install-provider", "data-agent": target },
  value: target,
  checked: target === "cursor",
}));
for (const node of [
  skillTitle, skillClose, skillCommand, skillPrompt, skillUnavailable,
  el("p", { id: "skill-install-status" }), ...skillProviders,
]) {
  skillInstall.appendChild(node);
}
body.appendChild(skillInstall);

const location = { pathname: "/", search: "", hash: "" };
const windowListeners = {};
const history = {
  pushState(_state, _title, url) {
    location.hash = String(url).includes("#")
      ? String(url).slice(String(url).indexOf("#"))
      : "";
  },
};
const window = {
  document: {
    documentElement,
    getElementById(id) {
      return [documentElement, ...descendants(documentElement)].find(
        (node) => node.id === id,
      );
    },
    querySelectorAll(selector) {
      return queryAll(documentElement, selector);
    },
  },
  matchMedia() {
    return { matches: true };
  },
  addEventListener(type, listener) {
    windowListeners[type] = listener;
  },
  setTimeout,
  location,
  history,
};
window.window = window;

vm.runInContext(
  source,
  vm.createContext({
    window,
    document: window.document,
    history,
    location,
    console,
    setTimeout,
    decodeURIComponent,
  }),
);

function visibleCards() {
  return [coreCard, reviewCard]
    .filter((item) => !item.hidden)
    .map((item) => item.querySelector(".card").getAttribute("data-plugin"));
}

function select(radios, value) {
  for (const radio of radios) {
    radio.checked = radio.value === value;
  }
  radios.find((radio) => radio.value === value).dispatch("change");
}

function shownGroups() {
  return panelBody
    .querySelectorAll(".kind-group")
    .filter((block) => !block.hidden)
    .map((block) => block.getAttribute("data-kind"));
}

function visibleTabs() {
  return kindOptions
    .filter((item) => !item.label.hidden)
    .map((item) => `${item.radio.value}:${item.count.textContent}`);
}

assert(
  useOptions.map((item) => item.count.textContent).join(",") === "2,1,1,0",
  `use counts were ${useOptions.map((item) => item.count.textContent).join(",")}`,
);
assert(
  visibleCards().join(",") === "ankyr,ankyr-review",
  `expected both cards, saw ${visibleCards().join(",")}`,
);
assert(emptyState.hidden, "empty state shows before a filter");

select(useRadios, "workflow");
assert(
  visibleCards().join(",") === "ankyr-review",
  `workflow tag should leave the review card, saw ${visibleCards().join(",")}`,
);

select(useRadios, "stacks");
assert(visibleCards().length === 0, "stacks tag should hide both cards");
assert(!emptyState.hidden, "empty state should show when Stacks matches nothing");
assert(
  emptyMessage.textContent === "No plugins in Stacks.",
  `empty message was ${emptyMessage.textContent}`,
);

input.value = "script-only-phrase";
select(useRadios, "all");
assert(
  visibleCards().join(",") === "ankyr-review",
  `supply search should find the review card, saw ${visibleCards().join(",")}`,
);
const note = reviewCard.querySelector(".card-match");
assert(!note.hidden && note.textContent === "1 match", `match note was ${note.textContent}`);

input.value = "install skill";
input.dispatch("input");
assert(visibleCards().length === 0, "install button labels should not affect search");
input.value = "script-only-phrase";
select(useRadios, "core");
assert(
  emptyMessage.textContent === 'No plugin matches "script-only-phrase" in Core.',
  `empty message was ${emptyMessage.textContent}`,
);
clearButton.dispatch("click");
assert(
  visibleCards().join(",") === "ankyr,ankyr-review" && emptyState.hidden,
  "clearing should reset search and use filter",
);

coreCard.querySelector(".card").dispatch("click");
assert(dialog.open, "clicking a card should open the window");
assert(panelTitle.textContent === "Ankyr", `title was ${panelTitle.textContent}`);
panelBody.querySelector("[data-install-skill]").dispatch("click");
assert(skillInstall.open, "skill install should open its own dialog");
assert(skillTitle.textContent === "Install ankyr-hierarchy", "skill title should match");
select(skillProviders, "opencode");
assert(
  skillCommand.textContent.includes("ankyr-hierarchy --target opencode"),
  "skill command should use the selected target and skill",
);
assert(
  skillPrompt.textContent.includes("ankyr-hierarchy for opencode"),
  "agent prompt should use the selected target and skill",
);
skillClose.dispatch("click");
assert(dialog.open && !skillInstall.open, "closing skill options keeps plugin details open");
assert(panelSource.getAttribute("href") === "https://example.invalid/ankyr", "source link");
assert(panelKinds.hidden, "a plugin with one kind should hide the kind tabs");
assert(
  visibleTabs().join(",") === "all:1,skills:1",
  `core tabs were ${visibleTabs().join(",")}`,
);

reviewCard.querySelector(".card").dispatch("click");
assert(panelTitle.textContent === "Ankyr Review", `title was ${panelTitle.textContent}`);
panelBody.querySelector("[data-install-skill]").dispatch("click");
assert(skillProviders[1].disabled && !skillUnavailable.hidden, "show unsupported OpenCode");
assert(
  skillCommand.textContent.includes("ankyr-reviewer --target cursor"),
  "an unavailable target falls back to Cursor and picks up the new skill",
);
skillClose.dispatch("click");
assert(panelDesc.textContent === "Review description.", "description should fill");
assert(
  panelMeta.textContent === "Workflowcounts",
  `meta was ${panelMeta.textContent}`,
);
assert(
  panelSource.getAttribute("href") === "https://example.invalid/ankyr-review",
  "source link should follow the plugin",
);
assert(!panelBody.querySelector(".setup-methods"), "setup links belong in the popup");
assert(!pluginInstall.open && !panelInstall.hidden, "install options start closed");
panelInstall.dispatch("click");
assert(dialog.open && pluginInstall.open, "install opens a separate popup");
assert(pluginInstallTitle.textContent === "Install Ankyr Review", "popup names the plugin");
const pluginProviders = pluginInstallBody.querySelectorAll('input[name="plugin-install-provider"]');
const claudePluginMethods = pluginInstallBody.querySelector("#test-plugin-claude-methods");
const codexPluginMethods = pluginInstallBody.querySelector("#test-plugin-codex-methods");
assert(!claudePluginMethods.hidden && codexPluginMethods.hidden, "first plugin agent is visible");
select(pluginProviders, "codex");
assert(claudePluginMethods.hidden && !codexPluginMethods.hidden, "switching agents changes instructions");
const codexPluginMethod = codexPluginMethods.querySelector(".install-method");
assert(codexPluginMethod.textContent === "Install ankyr-review for codex", "instructions follow the plugin");
codexPluginMethod.open = true;
pluginInstallClose.dispatch("click");
assert(dialog.open && !pluginInstall.open, "closing the popup keeps the plugin panel open");
panelInstall.dispatch("click");
assert(!codexPluginMethod.open, "reopening the installer collapses the options");
pluginInstallClose.dispatch("click");
const panelRequires = panelBody.querySelector(".setup-requires");
assert(panelRequires, "panel should keep the dependency callout visible");
assert(!panelKinds.hidden, "several kinds should show the tabs");
assert(
  visibleTabs().join(",") === "all:3,skills:1,hooks:1,scripts:1",
  `review tabs were ${visibleTabs().join(",")} (agents tab should hide)`,
);
assert(
  shownGroups().join(",") === "skills,hooks,scripts",
  `window should open on all groups, saw ${shownGroups().join(",")}`,
);

select(kindRadios, "scripts");
assert(shownGroups().join(",") === "scripts", `scripts filter showed ${shownGroups().join(",")}`);
assert(
  visibleCards().join(",") === "ankyr,ankyr-review",
  "the window filter should leave the card grid alone",
);

reviewCard.querySelector(".card").dispatch("click");
assert(
  shownGroups().join(",") === "skills,hooks,scripts",
  `reopening the window kept the scripts filter, saw ${shownGroups().join(",")}`,
);
assert(!pluginInstall.open, "reopening the panel keeps the popup closed");

// Simulate the browser following the dependency anchor inside the dialog.
location.hash = panelBody.querySelector(".setup-requires a").getAttribute("href");
assert(location.hash === "#ankyr", "dependency should link to the core plugin");
windowListeners.hashchange();
assert(dialog.open && panelTitle.textContent === "Ankyr", "dependency opens the core panel");
assert(
  panelInstall.hidden && !pluginInstallBody.querySelector(".setup-method"),
  "plugins without setup methods should have no install button or stale options",
);
assert(
  !panelBody.querySelector(".setup-requires"),
  "plugins without requirements should show no callout",
);

addMarketplace.dispatch("click");
assert(install.open, "marketplace button should open the picker");
assert(!installProviders[0].methods.hidden, "Cursor should be initially visible");
installStatus.textContent = "Copied to clipboard.";
select(installProviders.map(({ radio }) => radio), "codex");
assert(
  installProviders.map(({ methods }) => methods.hidden).join(",") === "true,true,false",
  "the picker should show only the selected provider",
);
assert(installStatus.textContent === "", "provider changes should clear copy feedback");

const cursorMethods = installProviders[0].cards;
installStatus.textContent = "Copied to clipboard.";
cursorMethods[0].open = true;
cursorMethods[0].dispatch("toggle");
assert(
  installStatus.textContent === "",
  "opening a method should clear the copy feedback",
);
install.close();
addMarketplace.dispatch("click");
assert(
  cursorMethods.every((card) => !card.open),
  "reopening the picker should collapse the previous method",
);

console.log("catalog filters ok");
