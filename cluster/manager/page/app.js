"use strict"
// Nothing here is ever put into the page as HTML. Titles, errors and notes come out of sandboxes.
const $ = id => document.getElementById(id)
const h = (tag, set = {}, ...inside) => {
  const e = document.createElement(tag)
  for (const [k, v] of Object.entries(set)) {
    if (k === "onclick") e.onclick = v
    else if (v === true) e.setAttribute(k, "")
    else if (v !== false && v != null) e.setAttribute(k, v)
  }
  e.append(...inside.filter(x => x != null && x !== false))
  return e
}
const btn = (words, onclick, main) => h("button", {class: main ? "btn pri" : "btn", type: "button", onclick}, words)
const chip = (kind, words) => h("span", {class: "s " + kind}, words)
const some = (n, one) => n + " " + one + (n === 1 ? "" : "s")

function ago(at) {
  const s = Math.max(0, (Date.now() - new Date(at)) / 1000)
  if (s < 90) return "a moment"
  if (s < 5400) return some(Math.round(s / 60), "minute")
  if (s < 129600) return some(Math.round(s / 3600), "hour")
  return some(Math.round(s / 86400), "day")
}

async function ask(method, path, body) {
  let res
  try {
    res = await fetch(path, {method, headers: body ? {"Content-Type": "application/json"} : {}, body: body && JSON.stringify(body)})
  } catch { throw Object.assign(new Error("Towpath does not answer. Look whether you are connected"), {away: true}) }
  const text = await res.text()
  let said
  try { said = JSON.parse(text) } catch { said = {error: text.trim() || "Towpath answers " + res.status} }
  if (!res.ok) throw Object.assign(new Error(said.error), {status: res.status, now: said.now})
  return said
}

function sure(words, yes) {
  $("sure-words").textContent = words
  $("sure-yes").textContent = yes
  $("sure").returnValue = ""
  $("sure").showModal()
  return new Promise(done => $("sure").addEventListener("close", () => done($("sure").returnValue === "yes"), {once: true}))
}

const alarm = words => { $("alarm").textContent = words; $("alarm").hidden = !words }
async function act(what) {
  try { await what(); alarm("") } catch (e) { alarm(e.message) }
  load()
}

// ---- what there is

let all = null, shown = ""
async function load() {
  try {
    all = await ask("GET", "/api/state")
    if ($("alarm").dataset.away) { delete $("alarm").dataset.away; alarm("") }
  } catch (e) {
    $("alarm").dataset.away = "1"
    alarm(e.message)
    return
  }
  // Drawn again only when something is different, so that nobody loses the button that they are about to press.
  const now = JSON.stringify(all) + location.hash + Math.floor(Date.now() / 60000)
  if (now !== shown) { shown = now; draw() }
}

function route() {
  const [page, name] = location.hash.slice(1).split("/")
  return {page: page || "threads", name: name && decodeURIComponent(name)}
}

function draw() {
  if (!all) return
  const {page, name} = route()
  const section = {add: "project"}[page] || page
  for (const s of document.querySelectorAll("section.page")) s.classList.toggle("on", s.id === section)
  for (const a of document.querySelectorAll(".nav a")) a.classList.toggle("on", a.hash === "#" + ({add: "projects", project: "projects"}[page] || page))
  drawPlaces()
  drawNeeds()
  if (section === "threads") drawThreads()
  if (section === "projects") drawProjects()
  if (section === "project") drawProject(page === "add" ? null : name)
  if (section === "settings") drawSettings()
}

function drawPlaces() {
  const {all: n, taken, memory} = all.places
  $("places").replaceChildren(h("span", {"aria-hidden": "true"}, ...Array.from({length: n}, (_, i) => h("i", {class: i < taken ? "on" : ""}))),
    `${taken} of ${n} places in use` + (memory ? "" : " · the server has no memory for more"))
}

// What is missing around Towpath stands above every page, with one command for all of it.
function drawNeeds() {
  const {needs, ready} = all, box = $("needs"), command = needs.map(n => n.do).filter(Boolean).join("\n")
  box.hidden = !needs.length
  box.querySelector("h2").textContent = ready ? "Sessions run, but look at this" : command ? "No session can run yet. Whoever runs Substrate has to allow it" : "No session can run yet"
  box.querySelector("ul").replaceChildren(...needs.map(n => h("li", {}, n.what)))
  const pre = box.querySelector("pre")
  if (pre.textContent !== command) pre.textContent = command // else a selection would be lost with each look
  pre.hidden = $("copy").hidden = !command
}
$("copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("needs").querySelector("pre").textContent); $("copy").textContent = "Copied" } catch { getSelection().selectAllChildren($("needs").querySelector("pre")) }
  setTimeout(() => $("copy").textContent = "Copy the command", 2000)
})

// ---- threads

function stateOf(t) {
  const since = t.since ? ago(t.since) : ""
  const q = t.questions ? some(t.questions, "question") : ""
  const rest = t.awake ? "" : "asleep"
  const line = (...parts) => parts.filter(Boolean).join(" · ")
  if (t.closing) return [chip("q", "closing"), ""]
  switch (t.state) {
    case "works": return [chip("go", "works"), line("since " + since, q)]
    case "starting": return [chip("go", "starts"), "since " + since]
    case "waits-for-you": return [chip("wait", "waits for you"), line(q, "since " + since, rest)]
    case "asks-permission": return [chip("wait", "asks permission"), line("answer it in the terminal", "since " + since, rest)]
    case "waits-for-a-place": return [chip("q", "waits for a place"), line("since " + since, t.reads && "can be read meanwhile")]
    case "failed": return [chip("bad", "failed"), line(t.step === "turn" ? "Claude could not go on" : "at the step: " + t.step, "since " + since)]
    case "closed": return [chip("q", "closed"), since + " ago"]
    default:
      if (silent(t)) return [chip("wait", "has stopped"), line("it wrote nothing to the Inbox, so look into its terminal", "since " + since, rest)]
      return t.awake ? [chip("q", "has nothing to do"), "since " + since] : [chip("q", "sleeps"), "since " + since]
  }
}

// A session that stopped without ever having written to the Inbox may have asked something in its terminal.
const silent = t => t.state === "idle" && t.session && !t.talk

const refusedToken = t => t.state === "failed" && t.step === "turn" && /oauth|authenticat|api key|\b401\b/i.test(t.error)
const refusedGitHub = t => t.state === "failed" && t.step.startsWith("clone") && /authentication failed|invalid username|\b40[13]\b/i.test(t.error)

function threadRow(t) {
  const [mark, words] = stateOf(t)
  const open = t.state !== "closed" && !t.closing
  const waits = t.state === "waits-for-you"
  const inbox = all.inbox + (t.talk ? "/#thread=" + encodeURIComponent(t.talk) : "")
  const account = all.projects.find(p => p.name === t.project)?.account
  const why = refusedToken(t) ? "Claude refuses its token. Put a new one into Settings, and then write to the session."
    : refusedGitHub(t) ? account ? `GitHub refuses the token of ${account}. Put a new one into Settings, and then try again.` : "GitHub does not know this repo, or it is private and the project names no account." : ""
  return h("div", {class: "row", "data-thread": t.name},
    h("div", {}, h("span", {class: "t"}, t.title), " ", h("span", {class: "m"}, [t.project, t.phase].filter(Boolean).join(" · "))),
    h("div", {}, mark, h("span", {class: "m"}, words + (t.terminal ? " · terminal open" : ""))),
    open && h("div", {class: "a"},
      t.session && h("a", {class: waits ? "btn pri" : "btn", href: inbox, target: "_blank", rel: "noopener"}, waits ? "Answer" : "Inbox"),
      t.session && h("a", {class: t.state === "asks-permission" || silent(t) ? "btn pri" : "btn", href: `/terminal/${encodeURIComponent(t.name)}/`}, "Terminal"),
      t.retry && btn("Try again", () => act(() => ask("POST", `/api/threads/${encodeURIComponent(t.name)}/retry`)), true),
      btn("Close", () => close(t))),
    why && h("p", {class: "words"}, why),
    t.error && h("p", {class: "words"}, t.error),
    ...(open && t.notes || []).map(n => h("p", {class: "words"}, n)),
    t.title === t.name && h("div", {class: "m"}, t.idea.length > 160 ? t.idea.slice(0, 160) + "…" : t.idea))
}

async function close(t) {
  if (await sure(`Close ${t.title}? Its sandbox goes, with the thread's journal, plan and evidence, and all work that was not pushed.`, "Close it"))
    act(() => ask("POST", `/api/threads/${encodeURIComponent(t.name)}/close`))
}

function drawThreads() {
  const pick = $("start").project, was = pick.value
  const names = all.projects.filter(p => !p.leaves).map(p => p.name)
  pick.replaceChildren(...names.map(n => h("option", {value: n}, n)))
  const last = was || localStorage.getItem("project")
  if (names.includes(last)) pick.value = last
  $("start").querySelector("button").disabled = !names.length
  const open = all.threads.filter(t => t.state !== "closed")
  $("threads-count").textContent = all.threads.length ? `${open.length} open · ${all.threads.length - open.length} closed` : ""
  $("threads-list").replaceChildren(...(all.threads.length ? [...open, ...all.threads.filter(t => t.state === "closed")].map(threadRow)
    : [h("p", {class: "m"}, ...(names.length ? ["None yet. Write above what you want to have at the end."] : ["First ", h("a", {href: "#add"}, "add a project"), ", which says what repos a thread gets."]))]))
}

// The project and the model stay as they were picked last, in this browser.
$("start").project.onchange = e => localStorage.setItem("project", e.target.value)
$("start").model.value = localStorage.getItem("model") || ""
$("start").model.onchange = e => localStorage.setItem("model", e.target.value)

$("start").onsubmit = async e => {
  e.preventDefault()
  const f = e.target
  f.querySelector("button").disabled = true
  try {
    await ask("POST", "/api/threads", {Project: f.project.value, Idea: f.idea.value, Model: f.model.value})
    f.idea.value = ""
    $("start-wrong").textContent = ""
  } catch (e) { $("start-wrong").textContent = e.message }
  f.querySelector("button").disabled = false
  load()
}

// ---- projects

// What stands in the way of a session there, or could surprise the person.
function concerns(p) {
  if (p.error) return ["could not be looked at"]
  const out = []
  if (p.account && !hasToken(p.account)) out.push(`no token of ${p.account} is here`)
  for (const c of p.checked || []) {
    if (c.error) out.push(`${c.name}: ${c.error}`)
    else if (p.account && !c.push) out.push(`${c.name}: no push`)
    else if (c.push && c.guarded !== "yes") out.push(`${c.name}: no rule on its main branch`)
  }
  return out
}
const hasToken = login => (all.accounts || []).some(a => a.name && a.name.toLowerCase() === login.toLowerCase())
const openIn = p => all.threads.filter(t => t.project === p.name && t.state !== "closed")

function drawProjects() {
  $("projects-list").replaceChildren(...(all.projects.length ? all.projects.map(p => {
    const bad = concerns(p), at = "#project/" + encodeURIComponent(p.name)
    const [mark, words] = p.leaves ? [chip("q", "leaves"), p.leaves] : p.checks ? [chip("q", "is looked at"), "whether a session can work there"]
      : bad.length ? [chip("wait", "needs a look"), bad.join(" · ")] : [chip("go", "ready"), ""]
    return h("div", {class: "row", "data-project": p.name},
      h("div", {}, h("a", {class: "t", href: at}, p.name), " ", h("span", {class: "m"}, p.repos.map(r => r.name).join(", "))),
      h("div", {}, mark, h("span", {class: "m"}, [words, openIn(p).length && some(openIn(p).length, "open thread")].filter(Boolean).join(" · "))),
      h("div", {class: "a"}, h("a", {class: "btn", href: at}, "Open")))
  }) : [h("p", {class: "m"}, "None yet. A project is one or more repos that a session gets into its folder.")]))
}

let draft = null // {key, version, was}: what stood in the form when it was filled
const form = $("project-form")

function repoRow(r = {name: "", folder: ""}) {
  const name = h("input", {placeholder: "owner/repo", "aria-label": "Repo", autocomplete: "off", autocapitalize: "none", spellcheck: "false", maxlength: 140})
  const folder = h("input", {placeholder: "folder", "aria-label": "Folder", autocomplete: "off", autocapitalize: "none", spellcheck: "false", maxlength: 100})
  name.value = r.name
  const own = () => name.value.trim().split("/")[1] || ""
  folder.value = r.folder === own() ? "" : r.folder
  const hint = () => { folder.placeholder = own() ? "folder: " + own() : "folder" }
  name.oninput = hint
  hint()
  const row = h("div", {class: "repo"}, name, folder, btn("Remove", () => { row.remove(); if (!$("repos").children.length) $("repos").append(repoRow()) }))
  return row
}

const written = () => ({
  Account: form.account.value,
  Repos: [...$("repos").children].map(r => { const [n, f] = r.querySelectorAll("input"); return {name: n.value.trim().replace(/^https:\/\/github\.com\//, "").replace(/(\.git|\/)$/, ""), folder: f.value.trim()} }).filter(r => r.name || r.folder),
})
const dirty = () => draft && JSON.stringify([form.name.value, written()]) !== draft.was

function fill(key, p) {
  const accounts = (all.accounts || []).filter(a => a.name).map(a => a.name)
  const same = accounts.find(a => a.toLowerCase() === p.account.toLowerCase())
  if (p.account && !same) accounts.push(p.account)
  form.account.replaceChildren(h("option", {value: ""}, "none: public repos, only to read"),
    ...accounts.map(a => h("option", {value: a}, a + (hasToken(a) ? "" : " (no token here)"))))
  form.account.value = same || p.account
  form.name.value = p.name
  $("repos").replaceChildren(...(p.repos.length ? p.repos : [undefined]).map(repoRow))
  draft = {key, version: p.version}
  draft.was = JSON.stringify([form.name.value, written()])
  $("project-wrong").textContent = ""
  $("newer").hidden = true
}

function drawProject(name) {
  const p = name && all.projects.find(p => p.name === name)
  if (name && !p) { location.hash = "#projects"; return }
  $("project-title").textContent = name || "Add a project"
  $("project-sub").textContent = p ? "" : "what a session gets into its folder"
  $("project-name").hidden = !!p
  for (const id of ["found", "project-threads", "remove"]) $(id).hidden = !p
  const key = name || ""
  if (!draft || draft.key !== key) fill(key, p || {name: "", version: "", account: "", repos: []})
  if (!p) return
  if (p.version !== draft.version) dirty() ? newer(p) : fill(key, p)

  $("found-at").textContent = p.checks ? "is being looked at …" : p.at ? "asked " + ago(p.at) + " ago" : ""
  $("again").disabled = p.checks || !!p.leaves
  $("found-list").replaceChildren(...(p.error ? [h("p", {class: "words"}, p.error)] : (p.checked || []).map(c => found(p, c))))
  const threads = all.threads.filter(t => t.project === p.name)
  $("project-threads-list").replaceChildren(...(threads.length ? threads.map(threadRow) : [h("p", {class: "m"}, "None yet.")]))
  $("remove-it").disabled = !!p.leaves || openIn(p).length > 0
  $("remove-why").textContent = p.leaves || (openIn(p).length ? `Possible once its ${some(openIn(p).length, "open thread")} ${openIn(p).length === 1 ? "is" : "are"} closed.` : "The repos on GitHub are not touched.")
}

function found(p, c) {
  const line = (mark, ...words) => [h("b", {class: {"✓": "ok", "!": "no", "✗": "x"}[mark] || "m"}, mark), h("span", {}, ...words)]
  const at = "https://github.com/" + c.name
  const lines = c.error ? line("✗", c.error) : [
    ...(c.push ? line("✓", "A session can clone it, and push a branch to it") : line(p.account ? "!" : "✓", "A session can clone it, and not push to it")),
    ...(c.guarded === "yes" ? line("✓", "A rule on GitHub guards its main branch") : !c.push ? line("–", c.guarded === "no" ? "Its main branch has no rule. That matters once a session can push" : "GitHub does not say whether its main branch has a rule") :
      c.guarded === "no" ? line("!", "Its main branch has no rule. A session could merge without you. ", h("a", {href: at + "/settings/rules", target: "_blank", rel: "noopener noreferrer"}, "Set one on GitHub"))
        : line("!", "GitHub does not say whether its main branch has a rule")),
    ...(c.setup ? line("✓", "Set up with ", h("code", {}, c.setup)) : line("–", "Names no command to set it up, so a session starts with the bare repo")),
  ]
  return h("div", {class: "chk", "data-repo": c.name}, h("a", {class: "t", href: at, target: "_blank", rel: "noopener noreferrer"}, c.name), ...lines)
}

function newer(p) {
  $("newer").hidden = false
  $("newer").replaceChildren(h("p", {}, h("b", {}, "This project was changed meanwhile, on another page or in the cluster."), " Now there stands:"),
    h("div", {}, "Account: " + (p.account || "none")), ...p.repos.map(r => h("div", {}, r.name + (r.folder === r.name.split("/")[1] ? "" : " in " + r.folder))),
    h("div", {class: "do"}, btn("Take the newer one", () => fill(draft.key, p), true), btn("Keep mine, and save it over that", () => { draft.version = p.version; save() })))
}

async function save() {
  const name = form.name.value.trim(), add = !draft.key
  try {
    await ask("PUT", "/api/projects/" + encodeURIComponent(name), {Version: draft.version, ...written()})
    draft = null
    await load()
    location.hash = "#project/" + encodeURIComponent(name)
    if (!add) { shown = ""; draw() }
  } catch (e) {
    if (e.now) newer(e.now)
    $("project-wrong").textContent = "Not saved: " + e.message
  }
}
form.onsubmit = e => { e.preventDefault(); save() }
$("add-repo").onclick = () => { $("repos").append(repoRow()); $("repos").lastChild.querySelector("input").focus() }
$("undo").onclick = () => { draft = null; draw() }
$("again").onclick = () => act(() => ask("POST", `/api/projects/${encodeURIComponent(route().name)}/check`))
$("remove-it").onclick = async () => {
  const {name} = route()
  if (await sure(`Remove ${name} from Towpath? The repos on GitHub are not touched.`, "Remove it"))
    act(async () => { await ask("DELETE", "/api/projects/" + encodeURIComponent(name)); location.hash = "#projects" })
}

// ---- settings

let entering = null // which account a token is being written for: "claude", or "github"
function enter(kind, login) {
  entering = kind
  $("token").hidden = false
  $("token").token.value = ""
  $("token-wrong").textContent = ""
  $("token-for").textContent = kind === "claude" ? "Token of your Claude subscription" : login ? `New token of ${login}` : "Token of a GitHub account"
  $("token-how").textContent = kind === "claude" ? "`claude setup-token` on your own computer makes one."
    : "On GitHub: Settings, Developer settings, Fine-grained tokens. Give it only the repos of your projects, with Contents and Pull requests to read and write."
  $("token").token.focus()
}
const leave = () => { entering = null; $("token").token.value = ""; $("token").hidden = true; $("token-wrong").textContent = "" }

function drawSettings() {
  const known = all.accounts || [], claude = known.find(a => !a.name)
  const ends = a => {
    const days = a.ends ? Math.floor((new Date(a.ends) - Date.now()) / 86400000) : null
    if (days === null) return [chip("go", "is here"), "since " + ago(a.added)]
    if (days < 0) return [chip("bad", "has ended"), ""]
    return [chip(days < 14 ? "wait" : "go", `ends in ${some(days, "day")}`), ""]
  }
  const row = (title, kind, a) => {
    const [mark, words] = a ? ends(a) : [chip("bad", "is missing"), "no session can work without it"]
    return h("div", {class: "row", "data-account": a?.name || kind}, h("div", {}, h("span", {class: "t"}, title)), h("div", {}, mark, h("span", {class: "m"}, words)),
      h("div", {class: "a"}, btn(a ? "Replace" : "Enter", () => enter(kind, a?.name), !a), a?.name && btn("Remove", async () => {
        if (await sure(`Remove the token of ${a.name} from Towpath? On GitHub it stays valid until you delete it there.`, "Remove it"))
          act(() => ask("DELETE", "/api/accounts/github/" + encodeURIComponent(a.name)))
      })))
  }
  $("accounts").replaceChildren(row("Claude", "claude", claude), ...known.filter(a => a.name).map(a => row("GitHub: " + a.name, "github", a)))
  $("computers").hidden = !all.tailnet.wanted
  $("computers-list").replaceChildren(...all.computers.map(c => h("div", {class: "row"}, h("div", {}, h("span", {class: "t"}, c.name)), h("div", {}, h("span", {class: "m"}, new URL(c.address).host)),
    h("div", {class: "a"}, btn("Unlink", async () => {
      if (await sure(`Unlink ${c.name}? Its threads stay there, and leave this Inbox.`, "Unlink")) act(() => ask("DELETE", "/api/computers/" + c.port))
    })))))
  const {all: n, idle} = all.places
  $("about").replaceChildren(...[["Places", `${n} for sessions that work, 1 more to read what a sleeping one asked`], ["Memory of a session", all.about.memory + " MiB"], ["Sleeps after", some(Math.round(idle / 6) / 10, "minute") + " of doing nothing"], ["Version", all.about.version]]
    .filter(([, v]) => v).flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v)]))
}

$("add-account").onclick = () => enter("github")
$("token-no").onclick = leave
$("token").onsubmit = async e => {
  e.preventDefault()
  const field = e.target.token, token = field.value
  field.value = "" // it stays nowhere on the page, also when it is refused
  e.target.querySelector("button").disabled = true
  try { await ask("PUT", "/api/accounts/" + entering, {Token: token}); leave() } catch (e) { $("token-wrong").textContent = "Not kept: " + e.message }
  e.target.querySelector("button").disabled = false
  load()
}

$("computer").onsubmit = async e => {
  e.preventDefault()
  const field = e.target.code, code = field.value
  field.value = ""
  $("computer-wrong").textContent = ""
  e.target.querySelector("button").disabled = true
  try { await ask("POST", "/api/computers", {Code: code}) } catch (e) { $("computer-wrong").textContent = e.message }
  e.target.querySelector("button").disabled = false
  load()
}

addEventListener("hashchange", () => { if (route().page !== "project" && route().page !== "add") draft = null; shown = ""; draw(); scrollTo(0, 0) })
document.addEventListener("visibilitychange", () => { if (!document.hidden) load() })
setInterval(() => { if (!document.hidden) load() }, 2000)
load()
