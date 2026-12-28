"use strict";
const $ = id => document.getElementById(id);
const tabs = [...document.querySelectorAll("nav button")];
const panel = $("panel");
const pct = v => (v * 100).toFixed(2) + "%";
const delta = v => (v > 0 ? "+" : "") + v.toFixed(2) + " pp";
const ms = ns => (ns / 1e6).toFixed(3) + " ms";
const reasons = {
  "accuracy.floor": "Accuracy below floor",
  "accuracy.loss": "Accuracy regression",
  "latency.ratio": "Latency regression"
};
let report, candidate, active = "recall";

function add(parent, tag, text, css) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (css) el.className = css;
  parent.append(el);
  return el;
}

function table(headers) {
  const grid = add(add(panel, "div", undefined, "scroll"), "table");
  const row = grid.insertRow();
  headers.forEach(h => add(row, "th", h));
  return values => {
    const tr = grid.insertRow();
    values.forEach(value => add(tr, "td", value));
    return tr;
  };
}

function showPanel() {
  tabs.forEach(tab => tab.setAttribute("aria-pressed", tab.dataset.panel === active));
  const {reference:a, candidate:b, policy:p, timing:t, changes} = report;
  panel.replaceChildren();
  const title = add(panel, "div", undefined, "intro");
  if (active === "recall") {
    add(title, "h3", "Recall by digit");
    add(title, "span", "Maximum loss · " + p.max_recall_loss_pp + " pp per class", "note");
    const row = table(["Digit", "Test rows", "Reference", "Candidate", "Recall", "Change"]);
    panel.querySelectorAll("th")[4].className = "bar";
    b.confusion.forEach((counts, i) => {
      const n = counts.reduce((x,y) => x+y);
      const left = a.confusion[i][i] / n, right = counts[i] / n;
      const tr = row([i, n, pct(left), pct(right), "", delta(100 * (right-left))]);
      tr.cells[4].className = "bar";
      const bar = add(tr.cells[4], "meter");
      bar.value = right;
      bar.setAttribute("aria-label", "Digit " + i + " recall");
      if (report.failures.includes("recall." + i)) tr.cells[5].className = "bad";
    });
  } else if (active === "changes") {
    add(title, "h3", changes.length + " changed predictions");
    const select = add(title, "select");
    select.setAttribute("aria-label", "Filter predictions");
    ["All changes","New errors","Fixes","Both incorrect"].forEach(name => select.add(new Option(name)));
    const row = table(["Test row","Truth","Reference","Candidate","Outcome"]);
    const entries = changes.map(c => {
      const kind = c.before === c.truth ? 1 : c.after === c.truth ? 2 : 3;
      const tr = row([c.row,c.truth,c.before,c.after,["","New error","Fix","Still wrong"][kind]]);
      if (kind === 1) tr.cells[4].className = "bad";
      return {tr, kind};
    });
    const count = add(panel, "p", "", "note");
    select.onchange = () => {
      let n = 0;
      entries.forEach(({tr,kind}) => {
        tr.hidden = select.selectedIndex !== 0 && select.selectedIndex !== kind;
        if (!tr.hidden) n++;
      });
      count.textContent = n + " matching rows · one-based positions in optdigits.tes";
    };
    select.onchange();
  } else if (active === "timing") {
    add(title, "h3", "Paired inference");
    add(title, "span", "Maximum median ratio · " + p.max_ratio + "×", "note");
    add(panel, "p", p.pairs + " pairs of " + p.batch + " digits. Execution order alternates after three warm-ups. Wall time varies with host load.", "note");
    const row = table(["Pair","First","Reference","Candidate","Ratio"]);
    t.pairs_ns.forEach(([x,y],i) => row([i+1,i%2?"Candidate":"Reference",ms(x),ms(y),(y/x).toFixed(3)+"×"]));
  } else {
    add(title, "h3", "Exact replay · both runs");
    add(panel, "p", "Verified local trainer, data split, model, predictions, MIT source notice and CC BY 4.0 attribution. SHA-256 digests below.", "note");
    for (const [role, run] of [["Pinned reference", a], ["Candidate", b]]) {
      add(panel, "h3", role + " · " + run.recipe.k + " prototypes per digit · seed " + run.recipe.seed);
      add(panel, "code", run.sha256);
      const details = add(panel, "details");
      add(details, "summary", "Inspect file digests");
      Object.entries(run.files).forEach(([name,hash]) => add(details,"code", name + " · " + hash));
      add(panel, "p", "");
    }
    add(panel, "p", "UCI DOI 10.24432/C50P49 · 3,823 training rows · 1,797 test rows", "note");
  }
}

function render() {
  const {reference:a, candidate:b, policy:p, timing:t, failures} = report;
  const pass = report.verdict === "pass";
  $("decision").className = pass ? "" : "block";
  $("label").textContent = candidate.name + " · " + b.sha256.slice(0,12);
  $("verdict").textContent = pass ? "Release passed" : "Release blocked";
  const digits = failures.filter(f => f.startsWith("recall.")).map(f => f.split(".")[1]);
  const issues = failures.map(f => reasons[f]).filter(Boolean);
  if (digits.length) issues.push("Recall loss on " + digits.join(", "));
  $("reason").textContent = pass ? "Both runs replayed exactly. All thresholds met." : issues.join(" · ");
  $("metrics").replaceChildren();
  for (const values of [
    ["TEST ACCURACY",pct(b.correct/b.count),pct(a.correct/a.count)+" reference · "+delta(report.accuracy_delta_pp)],
    ["PAIRED LATENCY",t.median_ratio.toFixed(3)+"×",ms(t.reference_ns)+" → "+ms(t.candidate_ns)+" per batch"],
    ["REPLAY","Byte-exact",a.recipe.k+" → "+b.recipe.k+" prototypes per digit"]
  ]) {
    const card = add($("metrics"),"article");
    ["small","b","p"].forEach((tag,i) => add(card,tag,values[i]));
  }
  add($("metrics").firstChild, "p", "Floor " + p.accuracy_floor_pp + "% · max loss " + p.max_loss_pp + " pp");
  add($("metrics").children[1], "p", "Limit " + p.max_ratio + "× · " + p.pairs + " pairs");
  add($("metrics").lastChild, "p", "Reference " + a.sha256.slice(0,12));
  showPanel();
  $("report").hidden = false;
}

async function run() {
  $("status").className = "";
  $("status").textContent = "Verifying archive and retraining…";
  $("report").hidden = true;
  $("example").disabled = $("upload").disabled = true;
  report = null;
  try {
    if (candidate.body.size > 131072) throw new Error("archive.size");
    const headers = {"Content-Type":"application/octet-stream"};
    if (candidate.demo) headers["X-Example"] = "1";
    const response = await fetch("/audit", {method:"POST", headers, body:candidate.body});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    report = result;
    render();
    $("status").textContent = "";
  } catch (err) {
    $("status").className = "error";
    $("status").textContent = "No decision · " + err.message + ". Import a valid Holdfast ZIP or choose an example.";
  } finally {
    $("example").disabled = $("upload").disabled = false;
  }
}

function example() {
  candidate = {name:"EXAMPLE K=" + $("example").value, body:"demo-" + $("example").value, demo:true};
  run();
}
$("upload").onclick = () => $("file").click();
$("file").onchange = e => {
  const file = e.target.files[0];
  if (!file) return;
  candidate = {name:file.name, body:file};
  e.target.value = "";
  $("example").value = "";
  run();
};
$("example").onchange = example;
$("retry").onclick = run;
tabs.forEach(tab => tab.onclick = () => {active = tab.dataset.panel; showPanel();});
$("save").onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(report,null,2)], {type:"application/json"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = "audit-" + report.candidate.sha256.slice(0,12) + ".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
};
example();
