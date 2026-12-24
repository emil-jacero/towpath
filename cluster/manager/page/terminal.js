"use strict"
// The terminal is GoTTY's, and its files come from the same pod as this page. Only its connection leads into the sandbox.
const name = decodeURIComponent(location.pathname.split("/")[2])
const $ = id => document.getElementById(id)
$("title").textContent = name

// What GoTTY's own server would tell its page.
Object.assign(window, {
  gotty_auth_token: "", gotty_term: "xterm", gotty_ws_query_args: "", gotty_confirm_close: false, gotty_mobile_keys: true, gotty_themes: {},
  gotty_preferences: {"font-size": matchMedia("(max-width:640px)").matches ? 12 : 14},
})

// GoTTY always draws with WebGL, and on a screen with two dots for each point, as on a phone, all came out twice as large and
// cut off. Without WebGL it lets the browser write the text.
const context = HTMLCanvasElement.prototype.getContext
HTMLCanvasElement.prototype.getContext = function (kind, ...more) { return /^webgl/.test(kind) ? null : context.call(this, kind, ...more) }

async function look() {
  try {
    const all = await (await fetch("/api/state")).json()
    const t = all.threads.find(t => t.name === name)
    if (!t) return
    $("title").textContent = t.title
    $("state").textContent = [t.project, t.phase, {"works": "works", "waits-for-you": "waits for you", "asks-permission": "asks permission", "failed": "failed", "closed": "closed"}[t.state]].filter(Boolean).join(" · ")
    document.title = t.title + " · Towpath"
  } catch {}
}

// When the connection ends, such as when the pod is replaced, the page waits until the session is there and begins anew.
let began = 0
window.WebSocket = class extends WebSocket {
  constructor(...how) {
    super(...how)
    this.addEventListener("open", () => { began = Date.now() })
    this.addEventListener("close", () => {
      $("wait").textContent = "The connection was lost. Connecting again …"
      $("wait").hidden = false
      // One that ends at once would end at once again.
      setTimeout(() => open(true), began && Date.now() - began > 5000 ? 500 : 5000)
    })
  }
}

async function open(again) {
  let now
  try {
    const res = await fetch(`/api/threads/${encodeURIComponent(name)}/terminal`, {method: "POST"})
    now = await res.json()
    if (!res.ok) { $("wait").textContent = now.error; return }
  } catch { now = {why: "Towpath does not answer"} }
  if (!now.ready) {
    $("wait").textContent = "Not yet: " + now.why + "."
    setTimeout(() => open(again), 1500)
    return
  }
  if (again) { location.reload(); return }
  $("wait").hidden = true
  $("terminal").hidden = false
  document.body.append(Object.assign(document.createElement("script"), {src: "/gotty/js/gotty.js"}))
}
look()
setInterval(() => { if (!document.hidden) look() }, 5000)
open()
