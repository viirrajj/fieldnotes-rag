const intro = document.querySelector("#chat-intro")
const messages = document.querySelector("#messages")
const form = document.querySelector("#composer")
const questionInput = document.querySelector("#question")
const sendButton = document.querySelector(".send-button")
const sourceCards = document.querySelector("#source-cards")
const sourcesEmpty = document.querySelector("#sources-empty")
const sourceCount = document.querySelector("#source-count")
const sourceFoot = document.querySelector("#source-foot")
const docList = document.querySelector("#doc-list")
const upload = document.querySelector("#doc-upload")

function escapeHtml(value) {
  return value.replace(/[&<>"']/g, character => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[character])
}

function showSources(sources) {
  sourceCards.innerHTML = sources.map(source => `<article class="source-card" id="source-${escapeHtml(String(source.number))}"><div class="source-card-head"><span class="source-number">${source.number}</span><div><strong>${escapeHtml(source.title)}</strong><small>${escapeHtml(source.filename)} · ${Math.round(source.score * 100)}% match</small></div></div><p>${escapeHtml(source.text.length > 260 ? `${source.text.slice(0, 257).trimEnd()}…` : source.text)}</p></article>`).join("")
  sourcesEmpty.classList.add("hidden")
  sourceFoot.hidden = false
  sourceCount.textContent = `${sources.length} PASSAGE${sources.length === 1 ? "" : "S"}`
}

function addMessage(role, content = "") {
  const node = document.createElement("article")
  node.className = `message ${role}`
  node.innerHTML = `<div class="avatar">${role === "user" ? "↗" : "f."}</div><div class="message-content"></div>`
  node.querySelector(".message-content").textContent = content
  messages.append(node)
  return node.querySelector(".message-content")
}

function linkCitations(element, content) {
  const escaped = escapeHtml(content).replace(/\[(\d+)\]/g, '<a href="#source-$1">[$1]</a>')
  element.innerHTML = `${escaped}<span class="typing-cursor"></span>`
}

async function ask(question) {
  const clean = question.trim()
  if (!clean) return
  intro.classList.add("hidden")
  addMessage("user", clean)
  const answerNode = addMessage("assistant")
  sendButton.disabled = true
  questionInput.disabled = true
  questionInput.value = ""
  questionInput.style.height = "auto"
  let answer = ""
  try {
    const response = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: clean }) })
    if (!response.ok || !response.body) throw new Error("The chat service could not answer this request.")
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ""
    while (true) {
      const { value, done } = await reader.read()
      buffer += decoder.decode(value || new Uint8Array(), { stream: !done })
      const lines = buffer.split("\n")
      buffer = lines.pop() || ""
      for (const line of lines) {
        if (!line) continue
        const event = JSON.parse(line)
        if (event.type === "meta") showSources(event.sources)
        if (event.type === "token") {
          answer += event.text
          linkCitations(answerNode, answer)
          messages.scrollTop = messages.scrollHeight
        }
      }
      if (done) break
    }
  } catch (error) {
    answer = error.message || "Something went wrong. Try again."
    answerNode.textContent = answer
  } finally {
    sendButton.disabled = false
    questionInput.disabled = false
    questionInput.focus()
    messages.scrollTop = messages.scrollHeight
  }
}

async function loadLibrary() {
  try {
    const response = await fetch("/api/library")
    const data = await response.json()
    document.querySelector("#doc-count").textContent = String(data.documents.length).padStart(2, "0")
    document.querySelector("#passage-count").textContent = `${data.passage_count} passages ready`
    document.querySelector("#index-mode").textContent = data.embedding_enabled ? "VECTOR INDEX" : "LOCAL INDEX"
    docList.innerHTML = data.documents.map(document => `<div class="doc-item"><span class="doc-icon">▤</span><span><strong>${escapeHtml(document.title)}</strong><small>${document.passages} passages</small></span></div>`).join("")
  } catch {
    document.querySelector("#passage-count").textContent = "Library unavailable"
  }
}

form.addEventListener("submit", event => { event.preventDefault(); ask(questionInput.value) })
questionInput.addEventListener("input", () => { questionInput.style.height = "auto"; questionInput.style.height = `${Math.min(questionInput.scrollHeight, 150)}px` })
questionInput.addEventListener("keydown", event => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); form.requestSubmit() } })
document.querySelectorAll(".suggestions button").forEach(button => button.addEventListener("click", () => ask(button.dataset.question)))
document.querySelector("#new-chat").addEventListener("click", () => { messages.innerHTML = ""; intro.classList.remove("hidden"); sourcesEmpty.classList.remove("hidden"); sourceCards.innerHTML = ""; sourceCount.textContent = "—"; sourceFoot.hidden = true; questionInput.value = ""; questionInput.focus() })
upload.addEventListener("change", async () => {
  if (!upload.files[0]) return
  const body = new FormData()
  body.append("file", upload.files[0])
  try {
    const response = await fetch("/api/documents", { method: "POST", body })
    const data = await response.json()
    if (!response.ok) throw new Error(data.detail)
    await loadLibrary()
    upload.value = ""
  } catch (error) {
    document.querySelector("#passage-count").textContent = error.message || "Upload failed"
  }
})
sourceCards.addEventListener("click", event => { const link = event.target.closest("a"); if (link) { event.preventDefault(); document.querySelector(link.getAttribute("href"))?.scrollIntoView({ behavior: "smooth", block: "center" }) } })
document.querySelector("#source-foot").hidden = true
loadLibrary()
