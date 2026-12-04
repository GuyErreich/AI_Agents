// Copyright (c) 2026 Guy Erreich
//
// SPDX-License-Identifier: MIT

// Runs catalog/catalog.js against a tiny page and checks the two filters:
// the main shelf tags, and the kind groups inside the open window.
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
    const attr = compound.slice(index).match(/^\[name="([^"]+)"\]/);
    if (!attr || el.getAttribute("name") !== attr[1]) {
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

function group(kind, name, description) {
  const block = el("div", { className: "kind-group", attrs: { "data-kind": kind } });
  block.appendChild(el("h3", { text: kind }));
  const list = el("dl", { className: "supplies" });
  const term = el("dt");
  term.appendChild(el("code", { text: name }));
  list.appendChild(term);
  list.appendChild(el("dd", { text: description }));
  block.appendChild(list);
  return block;
}

const documentElement = el("html");
const body = el("body");
documentElement.appendChild(body);

const form = el("form", { id: "find-form" });
const input = el("input", { id: "find-input", attrs: { type: "search" } });
const useAll = el("input", {
  attrs: { type: "radio", name: "use" },
  value: "all",
  checked: true,
});
const useCore = el("input", { attrs: { type: "radio", name: "use" }, value: "core" });
const useWorkflow = el("input", {
  attrs: { type: "radio", name: "use" },
  value: "workflow",
});
const useStacks = el("input", {
  attrs: { type: "radio", name: "use" },
  value: "stacks",
});
form.appendChild(input);
form.appendChild(useAll);
form.appendChild(useCore);
form.appendChild(useWorkflow);
form.appendChild(useStacks);

const emptyState = el("p", { id: "empty-state", hidden: true });
const emptyQuery = el("span", { id: "empty-query" });
emptyState.appendChild(emptyQuery);
const clearButton = el("button", { id: "clear-search", text: "Clear search" });

const coreShelf = el("section", { className: "shelf" });
const coreList = el("ul", { className: "grid" });
const coreCard = card("ankyr", "core", "Ankyr");
coreList.appendChild(coreCard);
coreShelf.appendChild(coreList);

const workflowShelf = el("section", { className: "shelf" });
const workflowList = el("ul", { className: "grid" });
const reviewCard = card("ankyr-review", "workflow", "Ankyr Review");
workflowList.appendChild(reviewCard);
workflowShelf.appendChild(workflowList);

const coreDetail = el("section", { className: "detail", id: "ankyr" });
coreDetail.appendChild(el("h2", { text: "Ankyr" }));
coreDetail.appendChild(group("skills", "ankyr-hierarchy", "Folder decisions."));

const reviewDetail = el("section", { className: "detail", id: "ankyr-review" });
reviewDetail.appendChild(el("h2", { text: "Ankyr Review" }));
reviewDetail.appendChild(group("skills", "ankyr-reviewer", "Review a change."));
reviewDetail.appendChild(group("hooks", "subagentStart", "review_loop_budget"));
reviewDetail.appendChild(
  group("scripts", "review_loop_budget", "script-only-phrase"),
);

const dialog = el("dialog", { id: "panel" });
const closeButton = el("button", { id: "panel-close", text: "Close" });
const kindAll = el("input", {
  attrs: { type: "radio", name: "kind" },
  value: "all",
  checked: true,
});
const kindSkills = el("input", {
  attrs: { type: "radio", name: "kind" },
  value: "skills",
});
const kindScripts = el("input", {
  attrs: { type: "radio", name: "kind" },
  value: "scripts",
});
const panelBody = el("div", { id: "panel-body" });
dialog.appendChild(closeButton);
dialog.appendChild(kindAll);
dialog.appendChild(kindSkills);
dialog.appendChild(kindScripts);
dialog.appendChild(panelBody);

for (const node of [
  form,
  emptyState,
  clearButton,
  coreShelf,
  workflowShelf,
  coreDetail,
  reviewDetail,
  dialog,
]) {
  body.appendChild(node);
}

const location = { pathname: "/", search: "", hash: "" };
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
  addEventListener() {},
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

assert(
  visibleCards().join(",") === "ankyr,ankyr-review",
  `expected both cards, saw ${visibleCards().join(",")}`,
);
assert(emptyState.hidden, "empty state shows before a filter");

select([useAll, useCore, useWorkflow, useStacks], "workflow");
assert(
  visibleCards().join(",") === "ankyr-review",
  `workflow tag should leave the review card, saw ${visibleCards().join(",")}`,
);
assert(coreShelf.hidden, "core shelf should hide when Workflow is selected");
assert(!workflowShelf.hidden, "workflow shelf should stay while its card matches");

select([useAll, useCore, useWorkflow, useStacks], "stacks");
assert(visibleCards().length === 0, "stacks tag should hide both cards");
assert(!emptyState.hidden, "empty state should show when Stacks matches nothing");
assert(emptyQuery.textContent === "stacks", `empty query was ${emptyQuery.textContent}`);

input.value = "script-only-phrase";
select([useAll, useCore, useWorkflow, useStacks], "all");
assert(
  visibleCards().join(",") === "ankyr-review",
  `supply search should find the review card, saw ${visibleCards().join(",")}`,
);
const note = reviewCard.querySelector(".card-match");
assert(!note.hidden && note.textContent === "1 match", `match note was ${note.textContent}`);

reviewCard.querySelector(".card").dispatch("click");
assert(dialog.open, "clicking a card should open the window");
let shown = panelBody
  .querySelectorAll(".kind-group")
  .filter((group) => !group.hidden)
  .map((group) => group.getAttribute("data-kind"));
assert(
  shown.join(",") === "skills,hooks,scripts",
  `window should open on all groups, saw ${shown.join(",")}`,
);

select([kindAll, kindSkills, kindScripts], "scripts");
shown = panelBody
  .querySelectorAll(".kind-group")
  .filter((group) => !group.hidden)
  .map((group) => group.getAttribute("data-kind"));
assert(shown.join(",") === "scripts", `scripts filter showed ${shown.join(",")}`);
assert(
  visibleCards().join(",") === "ankyr-review",
  "the window filter should leave the card grid alone",
);

reviewCard.querySelector(".card").dispatch("click");
shown = panelBody
  .querySelectorAll(".kind-group")
  .filter((group) => !group.hidden)
  .map((group) => group.getAttribute("data-kind"));
assert(
  shown.join(",") === "skills,hooks,scripts",
  `reopening the window kept the scripts filter, saw ${shown.join(",")}`,
);

console.log("catalog filters ok");
