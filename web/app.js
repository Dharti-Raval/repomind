const $ = (s) => document.querySelector(s),
  view = $("#view"),
  statusBox = $("#status");
const esc = (x) =>
  String(x)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const panel = (x) => '<div class="panel">' + x + "</div>",
  heading = (x) => "<h3>" + esc(x) + "</h3>";
let d,
  key,
  paths,
  thread = [],
  active,
  waiting = false;
const tabs = [
  "Overview",
  "Files",
  "Assistant",
  "Architecture",
  "Quality",
  "Documentation",
  "Onboarding",
];
async function api(path, data) {
  const r = await fetch(
    path,
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  const j = await r.json();
  if (!r.ok)
    throw Error(
      typeof j.detail === "string"
        ? j.detail
        : "Check your input and try again.",
    );
  return j;
}
$("#help").onclick = () => $("dialog").showModal();
$("#close").onclick = () => $("dialog").close();
api("/health").then(
  (h) =>
    ($("#privacy").textContent =
      (h.chat
        ? "Questions and relevant excerpts go to the configured model."
        : "Optional Qwen generation runs in your browser. Your question goes to RepoMind for search. Only the model download contacts Hugging Face.") +
      (h.embeddings ? " Source chunks may go to an embedding provider." : "")),
);
document.querySelectorAll(".examples button").forEach(
  (b) =>
    (b.onclick = () => {
      $("#url").value = "https://github.com/" + b.textContent;
      $("#import").requestSubmit();
    }),
);
$("#import").onsubmit = async (e) => {
  e.preventDefault();
  const busy = (x) =>
    document
      .querySelectorAll("#home button,#url")
      .forEach((b) => (b.disabled = x));
  busy(true);
  statusBox.className = "busy";
  statusBox.textContent = "Connecting to GitHub…";
  try {
    key = (await api("/api/jobs", { url: $("#url").value })).id;
    while (true) {
      const j = await api("/api/jobs/" + key);
      if (j.state === "error") throw Error(j.status);
      if (j.state === "ready") {
        d = j.result;
        break;
      }
      statusBox.textContent = j.status;
      await new Promise((r) => setTimeout(r, 700));
    }
    paths = Object.keys(d.files);
    $("#title").innerHTML =
      '<a href="/" class="chip right">+ New analysis</a><h2>' +
      esc(d.repo) +
      "</h2><small>" +
      esc(d.branch) +
      " · " +
      d.sha.slice(0, 9) +
      " · " +
      paths.length +
      " of " +
      d.eligible +
      " eligible files · " +
      d.chunks +
      (d.truncated ? " chunks · index capped · " : " chunks · ") +
      esc(d.embedding) +
      "</small>";
    $("#home").hidden = true;
    $("#workspace").hidden = false;
    render(0);
  } catch (err) {
    statusBox.className = "";
    statusBox.textContent = err.message;
  } finally {
    busy(false);
  }
};
function file(p, line = 1, end = line, label = p) {
  return (
    '<button class="path" data-file="' +
    paths.indexOf(p) +
    '" data-line="' +
    (line || 1) +
    '" data-end="' +
    (end || 1) +
    '">' +
    esc(label) +
    "</button>"
  );
}
const askBtn = (q) =>
  '<button class="chip" data-q="' + esc(q) + '">' + esc(q) + "</button>";
document.addEventListener("click", (e) => {
  const a = e.target.dataset;
  if (a.tab != null) render(+a.tab);
  if (a.file != null) {
    render(1);
    source(paths[+a.file], +a.line, +a.end);
  }
  if (a.q) {
    render(2);
    $("#question").value = a.q;
    if (a.finding != null) $("#question").dataset.finding = a.finding;
    $("#ask").requestSubmit();
  }
});
function render(i) {
  active = i;
  $("nav").innerHTML = tabs
    .map(
      (x, n) =>
        '<button data-tab="' +
        n +
        '" class="' +
        (i === n ? "active" : "") +
        '">' +
        x +
        "</button>",
    )
    .join("");
  $("nav .active").scrollIntoView({ block: "nearest", inline: "nearest" });
  [
    overview,
    files,
    assistant,
    graph,
    quality,
    () => guide("docs"),
    () => guide("onboarding"),
  ][i]();
}
const tags = (items) =>
  '<div class="row">' +
  items.map((x) => '<span class="tag">' + esc(x) + "</span>").join("") +
  "</div>";
const counts = (obj) =>
  tags(Object.entries(obj).map(([k, n]) => k + " · " + n));
function overview() {
  const stats = {
    "Files read": paths.length,
    Symbols: paths.reduce((a, p) => a + d.facts[p].symbols.length, 0),
    Connections: d.links.length,
    "Review items": d.issues.length,
  };
  view.innerHTML =
    '<div class="stats">' +
    Object.entries(stats)
      .map(
        ([k, n]) =>
          '<div class="tile muted">' + k + "<strong>" + n + "</strong></div>",
      )
      .join("") +
    "</div>" +
    panel(
      heading("Repository description") +
        esc(d.intro) +
        heading("Languages by file") +
        counts(d.languages) +
        heading("Top-level directories") +
        counts(d.directories) +
        askBtn("Explain the architecture and startup flow"),
    ) +
    panel(
      heading("Starting points") +
        "<p>Ranked by entry filename, main guard and incoming imports. Static hints cannot confirm runtime order.</p>" +
        d.focus
          .slice(0, 8)
          .map((p) => file(p, 1, 1, p + " · " + d.facts[p].kind))
          .join("") +
        heading("Declared packages and imported modules") +
        tags(
          [
            ...new Set([
              ...d.packages.map((x) => x.name),
              ...paths.flatMap((p) => d.facts[p].imports),
            ]),
          ].slice(0, 30),
        ) +
        heading("Configuration and manifests") +
        (paths
          .filter((p) => ["Config", "Manifest"].includes(d.facts[p].kind))
          .map((p) => file(p))
          .join("") || "None identified."),
    );
}
function files() {
  view.innerHTML =
    '<div class="split"><aside class="panel"><input class="search" id="filter" placeholder="Filter files or symbols" aria-label="Filter files"><div class="list"></div></aside><div class="panel" id="source"></div></div>';
  $("#filter").oninput = () => {
    const q = $("#filter").value.toLowerCase();
    $(".list").innerHTML =
      paths
        .filter((p) =>
          [p, ...d.facts[p].symbols.map((s) => s.name)].some((x) =>
            x.toLowerCase().includes(q),
          ),
        )
        .map((p) => file(p))
        .join("") || "No matches";
  };
  $("#filter").oninput();
  source(d.focus[0], 1, 1);
}
function source(p, a, b) {
  const url =
    "https://github.com/" +
    d.repo +
    "/blob/" +
    d.sha +
    "/" +
    p.split("/").map(encodeURIComponent).join("/") +
    "#L" +
    a +
    "-L" +
    b;
  $("#source").innerHTML =
    '<a class="right path" target="_blank" rel="noopener" href="' +
    esc(url) +
    '">GitHub ↗</a>' +
    heading(p) +
    tags([d.facts[p].language, d.facts[p].kind]) +
    '<div class="code">' +
    d.files[p]
      .split("\n")
      .map(
        (x, i) =>
          '<div class="' +
          (i + 1 >= a && i + 1 <= b ? "highlight" : "") +
          '"><small>' +
          (i + 1) +
          "</small><span>" +
          esc(x) +
          "</span></div>",
      )
      .join("") +
    "</div>" +
    "<details><summary>Symbols and local call candidates</summary>" +
    d.facts[p].symbols
      .map((x) => file(p, x.start, x.end, x.name + " · L" + x.start))
      .join("") +
    d.facts[p].calls
      .map((x) => file(p, x.line, x.line, "Call · " + x.name + " L" + x.line))
      .join("") +
    "</details>";
  const box = $(".code");
  if ($(".highlight"))
    box.scrollTop = $(".highlight").offsetTop - box.offsetTop - 80;
}
let ai,
  loading,
  generation,
  message = "";
function progress(text) {
  message = text;
  if ($("#ai-status")) $("#ai-status").textContent = text;
}
async function enableAI() {
  if (loading) {
    loading.abort();
    return;
  }
  if (ai) {
    ai = null;
    message = "";
    assistant();
    return;
  }
  loading = new AbortController();
  message = "Preparing model…";
  assistant();
  try {
    const module = await import("./ai.mjs");
    await module.load(progress, loading.signal);
    ai = module;
    message = "Qwen is ready. Check answers against the cited lines.";
  } catch (err) {
    console.warn(
      "Browser model unavailable",
      err.name,
      err.message?.split("https:")[0],
    );
    message = loading.signal.aborted
      ? "Download cancelled."
      : "Model unavailable. Check browser storage, memory and connection. Search is still available.";
  } finally {
    loading = null;
    if (active === 2) assistant();
  }
}
function assistant() {
  const draft = $("#question")?.value || "";
  view.innerHTML =
    heading("Ask about " + d.repo) +
    "<p>" +
    (d.chat
      ? "Model interpretations can be wrong. Verify the excerpts."
      : "Free on-device AI · Qwen2.5-Coder runs in this browser. First use downloads 491 MB from Hugging Face. Use Wi-Fi and allow about 2 GB of free memory. You can search without downloading.") +
    (d.chat
      ? ""
      : '</p><div class="row"><button class="chip" id="enable-ai">' +
        (loading
          ? "Cancel download"
          : ai
            ? "Use evidence only"
            : "Enable free AI") +
        '</button><small role="status" id="ai-status">' +
        esc(message) +
        "</small></div><p>") +
    '</p><div class="row">' +
    [
      "What does this project do?",
      "Explain the architecture",
      "Where is authentication implemented?",
    ]
      .map(askBtn)
      .join("") +
    '</div><div id="thread" aria-live="polite"></div><form id="ask"><input id="question" aria-label="Question" placeholder="Ask about a feature, symbol or file…" maxlength="500" required><button class="primary">Ask →</button></form>';
  $("#thread").innerHTML =
    thread
      .map(({ q, r }) =>
        panel(
          heading(q) +
            "<small>" +
            esc(r.mode) +
            '</small><p class="answer">' +
            esc(r.answer) +
            "</p>" +
            r.refs
              .map(
                (x) =>
                  file(
                    x.path,
                    x.start,
                    x.end,
                    x.path + " · L" + x.start + "–" + x.end,
                  ) +
                  "<details><summary>Excerpt</summary><pre>" +
                  esc(x.text) +
                  "</pre></details>",
              )
              .join(""),
        ),
      )
      .join("") +
    (waiting
      ? generation
        ? '<div id="pending"><small>Generating on your device. This can take a few minutes.</small> <button id="stop">Stop</button><pre>' +
          esc(generation.source.text.slice(0, 550)) +
          "</pre></div>"
        : "Searching sources…"
      : "");
  if ($("#stop")) $("#stop").onclick = () => generation.abort();
  if ($("#enable-ai")) {
    $("#enable-ai").onclick = enableAI;
    $("#enable-ai").disabled = waiting;
  }
  $("#question").value = draft;
  $("#thread").scrollTop = $("#thread").scrollHeight;
  $("#ask button").disabled = waiting;
  $("#ask").onsubmit = async (e) => {
    e.preventDefault();
    const q = $("#question").value.trim();
    const finding = $("#question").dataset.finding;
    if (!q || waiting) return;
    $("#question").value = "";
    waiting = true;
    assistant();
    try {
      let r = await api("/api/jobs/" + key + "/ask", {
        question: q,
        finding: finding == null ? null : +finding,
        history: thread.slice(-2).map((x) => x.q),
      });
      if (ai && r.refs.length) {
        generation = new AbortController();
        generation.source = r.refs[0];
        if (active === 2) assistant();
        try {
          r = await ai.explain(q, r, d, generation.signal);
        } catch {
          /* Keep the retrieval response on device failure. */
        }
        if (r.mode === "Local evidence")
          r.mode = generation.signal.aborted
            ? "Stopped · source evidence"
            : "No verified explanation · source evidence";
        generation = null;
      }
      thread.push({ q, r });
    } catch (err) {
      thread.push({ q, r: { mode: "Error", answer: err.message, refs: [] } });
    }
    waiting = false;
    if (active === 2) assistant();
  };
}

function graph() {
  view.innerHTML =
    heading("Architecture map") +
    '<p>Arrows connect imports or matching HTTP paths to their targets. Open a node to inspect the evidence.</p><div class="row"><input class="search" id="filter" placeholder="Filter by directory or file" aria-label="Filter graph"><select aria-label="Relationship type" id="kind"><option>All connections</option><option>import</option><option>HTTP candidate</option><option>Database</option><option>Entry candidate</option></select></div><div id="map"></div>';
  function refresh() {
    const type = $("#kind").value;
    const match = (p) =>
      p.toLowerCase().includes($("#filter").value.toLowerCase()) &&
      (type !== "Database" || d.facts[p].database) &&
      (type !== "Entry candidate" || d.facts[p].kind === type);
    const edges = d.links.filter(
      (e) =>
        (match(e.source) || match(e.target)) &&
        (!["import", "HTTP candidate"].includes(type) || type === e.kind),
    );
    const nodes = paths.filter(match);
    $("#map").innerHTML =
      panel(
        heading(
          "Connections · " + Math.min(edges.length, 24) + " of " + edges.length,
        ) +
          (edges
            .slice(0, 24)
            .map(
              (e) =>
                '<div class="map">' +
                file(e.source, e.line, e.line, e.source + " · L" + e.line) +
                "<center><small>" +
                esc(e.kind) +
                '</small><svg viewBox="0 0 100 12"><path d="M0 6H97L90 1M97 6L90 11" stroke="#8668eb" fill="none" stroke-width="2"/></svg></center>' +
                file(e.target) +
                "</div>",
            )
            .join("") || "No matching connections. Try a different filter."),
      ) +
      panel(
        heading("Components and route candidates") +
          nodes
            .map(
              (p) =>
                file(
                  p,
                  1,
                  1,
                  p +
                    " · " +
                    d.facts[p].kind +
                    (d.facts[p].database ? " · Database" : ""),
                ) +
                d.facts[p].routes
                  .map((r) => file(p, r.line, r.line, r.method + " " + r.url))
                  .join(""),
            )
            .join(""),
      );
  }
  $("#filter").oninput = $("#kind").onchange = refresh;
  refresh();
}
function quality() {
  view.innerHTML =
    heading("Quality review") +
    "<p>Heuristic findings require manual review. " +
    esc(d.audit) +
    ".</p><details><summary>Dependencies (" +
    d.packages.length +
    ")</summary>" +
    d.packages
      .map((x) =>
        file(x.path, x.line, x.line, x.name + " " + x.version + " · " + x.path),
      )
      .join("") +
    '</details><div class="row"><select id="severity" aria-label="Severity"><option>All levels</option><option>high</option><option>medium</option><option>low</option><option>info</option></select></div><div id="issues"></div>';
  $("#severity").onchange = () => {
    $("#issues").innerHTML =
      d.issues
        .filter(
          (x) =>
            $("#severity").selectedIndex === 0 ||
            x.severity === $("#severity").value,
        )
        .map((x) =>
          panel(
            '<span class="tag ' +
              x.severity +
              '">' +
              x.severity +
              "</span>" +
              heading(x.title) +
              esc(x.detail) +
              file(
                x.path,
                x.line,
                x.line,
                x.path + (x.line ? " · L" + x.line : ""),
              ) +
              '<button class="chip" data-finding="' +
              d.issues.indexOf(x) +
              '" data-q="Explain this finding · ' +
              esc(x.title) +
              '">Review evidence →</button>',
          ),
        )
        .join("") || "No matching findings in the checked files.";
  };
  $("#severity").onchange();
}
function guide(type) {
  view.innerHTML =
    '<div class="row controls"><button class="primary" id="download">Export Markdown</button><button class="chip" id="print">Print / Save PDF</button></div>' +
    panel(
      d[type]
        .split("\n")
        .map((x) =>
          x.startsWith("#")
            ? heading(x.replace(/^#+ /, ""))
            : "<div>" + esc(x) + "</div>",
        )
        .join(""),
    );
  $("#print").onclick = () => window.print();
  $("#download").onclick = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([d[type]], { type: "text/markdown" }),
    );
    a.download = d.repo.split("/")[1] + "-" + type + ".md";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
}
