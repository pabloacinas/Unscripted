export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") node.className = v;
    else if (k === "style" && typeof v === "object") Object.assign(node.style, v);
    else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2).toLowerCase(), v);
    else if (k === "dataset" && typeof v === "object") Object.assign(node.dataset, v);
    else if (v === true) node.setAttribute(k, "");
    else node.setAttribute(k, String(v));
  }
  for (const ch of children.flat()) {
    if (ch === undefined || ch === null || ch === false) continue;
    node.append(typeof ch === "string" || typeof ch === "number" ? document.createTextNode(String(ch)) : ch);
  }
  return node;
}

export function toast(message, { error = false, duration = 3600 } = {}) {
  const region = document.getElementById("toast-region");
  if (!region) return;
  const item = el("div", { class: `toast${error ? " toast-error" : ""}` }, message);
  region.append(item);
  setTimeout(() => item.remove(), duration);
}

export function confirmDialog(title, message, okLabel = "Confirmar") {
  return new Promise((resolve) => {
    const dlg = document.getElementById("confirm-dialog");
    const t = document.getElementById("confirm-title");
    const m = document.getElementById("confirm-message");
    const ok = document.getElementById("confirm-ok");
    const cancel = document.getElementById("confirm-cancel");
    if (!dlg) return resolve(true);

    t.textContent = title;
    m.textContent = message;
    ok.textContent = okLabel;

    const cleanup = (val) => {
      ok.removeEventListener("click", onOk);
      cancel.removeEventListener("click", onCancel);
      dlg.removeEventListener("cancel", onCancel);
      if (dlg.open) dlg.close();
      resolve(val);
    };
    const onOk = () => cleanup(true);
    const onCancel = (e) => {
      e?.preventDefault?.();
      cleanup(false);
    };
    ok.addEventListener("click", onOk);
    cancel.addEventListener("click", onCancel);
    dlg.addEventListener("cancel", onCancel);
    dlg.showModal();
  });
}

/**
 * Safe minimal Markdown renderer (no innerHTML injection) for local scientific reports.
 */
export function renderMarkdownSafe(markdownText) {
  const frag = document.createDocumentFragment();
  const lines = String(markdownText || "").replace(/\r\n/g, "\n").split("\n");
  let list = null;
  let tableRows = null;

  const flushList = () => {
    if (list) {
      frag.append(list);
      list = null;
    }
  };
  const flushTable = () => {
    if (!tableRows || !tableRows.length) return;
    const tbl = el("table");
    const thead = el("thead");
    const tbody = el("tbody");
    tableRows.forEach((cells, idx) => {
      if (idx === 1 && cells.every((c) => /^:?-{2,}:?$/.test(c.trim()))) return;
      const tr = el("tr", {}, cells.map((c) => el(idx === 0 ? "th" : "td", {}, ...inlineNodes(c.trim()))));
      (idx === 0 ? thead : tbody).append(tr);
    });
    tbl.append(thead, tbody);
    frag.append(el("div", { class: "table-wrap" }, tbl));
    tableRows = null;
  };

  const inlineNodes = (text) => {
    const parts = [];
    const regex = /(\*\*[^*]+\*\*|`[^`]+`)/g;
    let last = 0;
    let m;
    while ((m = regex.exec(text)) !== null) {
      if (m.index > last) parts.push(text.slice(last, m.index));
      const token = m[0];
      if (token.startsWith("**")) parts.push(el("strong", {}, ...inlineNodes(token.slice(2, -2))));
      else if (token.startsWith("`")) parts.push(el("code", {}, token.slice(1, -1)));
      last = m.index + token.length;
    }
    if (last < text.length) parts.push(text.slice(last));
    return parts;
  };

  for (const raw of lines) {
    const line = raw.trimEnd();
    if (!line.trim()) {
      flushList();
      flushTable();
      continue;
    }
    if (line.trim().startsWith("|") && line.trim().endsWith("|")) {
      flushList();
      if (!tableRows) tableRows = [];
      tableRows.push(line.trim().slice(1, -1).split("|"));
      continue;
    }
    flushTable();
    const h = line.match(/^(#{1,4})\s+(.*)$/);
    if (h) {
      flushList();
      frag.append(el(`h${h[1].length}`, {}, ...inlineNodes(h[2])));
      continue;
    }
    const li = line.match(/^[-*]\s+(.*)$/);
    if (li) {
      if (!list) list = el("ul");
      list.append(el("li", {}, ...inlineNodes(li[1])));
      continue;
    }
    const bq = line.match(/^>\s+(.*)$/);
    if (bq) {
      flushList();
      frag.append(el("blockquote", {}, ...inlineNodes(bq[1])));
      continue;
    }
    flushList();
    frag.append(el("p", {}, ...inlineNodes(line)));
  }
  flushList();
  flushTable();
  return frag;
}
