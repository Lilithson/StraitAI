(() => {
  const panel = document.getElementById("academic-ai");
  const launch = document.getElementById("ask-ai");
  const get = id => panel.querySelector("#ai-" + id);
  const stream = get("stream"), messages = get("messages"), welcome = get("welcome");
  const archive = get("archive"), list = archive.querySelector("ul"), history = get("history");
  const scope = get("course"), form = get("compose"), question = get("question");
  const progress = get("progress"), error = get("error"), submit = form.querySelector("button");
  const suggestions = welcome.querySelectorAll("button");
  let chat = null, busy = false, blocked = "", ready = false, disabled = "", noCourses = "";
  let submission;

  function state() {
    const locked = busy || !ready || Boolean(disabled || blocked || noCourses);
    question.disabled = locked;
    submit.disabled = locked || !question.value.trim();
    scope.disabled = busy || !ready || Boolean(chat || noCourses);
    for (const button of suggestions) button.disabled = locked;
    for (const button of [history, get("new"), get("more"), get("older")]) button.disabled = busy;
    archive.inert = busy;
  }

  function notice(message) {
    error.textContent = message || disabled || blocked || noCourses;
    error.hidden = !error.textContent;
  }

  async function run(label, action) {
    if (busy) return;
    busy = true;
    progress.textContent = label;
    progress.hidden = false;
    error.hidden = true;
    state();
    let problem;
    try {
      await action();
    } catch (err) {
      problem = err.message || "Unable to reach the assistant.";
    } finally {
      busy = false;
      progress.hidden = true;
      state();
      notice(problem);
    }
  }

  async function request(path = "", method = "GET", body) {
    const headers = { Accept: "application/json" };
    if (method !== "GET") {
      headers["X-CSRFToken"] = form.elements.csrfmiddlewaretoken.value;
      headers["Content-Type"] = "application/json";
    }
    let response;
    try {
      response = await fetch(panel.dataset.url + path, {
        method, headers, body: JSON.stringify(body), mode: "same-origin",
      });
    } catch {
      throw new Error("Connection lost. Check chat history before resending.");
    }
    if (!response.headers.get("content-type")?.includes("application/json")) {
      throw new Error("Unable to load the assistant. Refresh the dashboard and sign in again.");
    }
    const data = await response.json();
    // Only retire the idempotency key on a definite server response.
    if (method === "POST" && response.status !== 409) submission = null;
    if ("remaining" in data) {
      get("quota").textContent = data.remaining + " of " + data.limit + " left today";
      blocked = data.blocked;
    }
    if ("disabled" in data) disabled = data.disabled;
    if (!response.ok) throw new Error(data.error || "Please try again later.");
    return data;
  }

  function showArchive(open) {
    archive.hidden = !open;
    stream.hidden = form.hidden = scope.parentElement.hidden = open;
    history.setAttribute("aria-pressed", String(open));
    if (open) history.focus();
  }

  function reset() {
    chat = null;
    submission = null;
    messages.replaceChildren();
    get("older").hidden = true;
    welcome.hidden = false;
    question.value = "";
    stream.scrollTop = 0;
    showArchive(false);
    notice();
    state();
  }

  function element(tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  }

  function bubble(author, text, figures = []) {
    const article = document.createElement("article");
    if (author === "user") article.className = "mine";
    const who = author === "user" ? "You" : "Academic assistant";
    article.append(element("small", who), element("p", text));
    if (figures.length) {
      const details = document.createElement("details");
      const list = document.createElement("ul");
      for (const figure of figures) list.append(element("li", figure));
      details.append(element("summary", "Figures from StraitAI"), list);
      article.append(details);
    }
    return article;
  }

  function messageBubble(message) {
    return bubble(message.author, message.reading_text ?? message.text, message.figures);
  }

  function appendPage(data, earlier) {
    const items = data.messages.map(messageBubble);
    const previous = stream.scrollHeight;
    if (earlier) messages.prepend(...items);
    else messages.replaceChildren(...items);
    get("older").hidden = !data.more;
    stream.scrollTop = earlier ? stream.scrollHeight - previous : stream.scrollHeight;
    stream.focus({ preventScroll: true });
  }

  async function openChat(id) {
    const data = await request(id + "/");
    reset();
    chat = data.id;
    scope.value = data.offering || "";
    welcome.hidden = true;
    appendPage(data, false);
  }

  function historyItem(entry) {
    const li = document.createElement("li");
    const open = element("button", entry.title);
    const remove = element("button", "Delete");
    open.className = "secondary";
    open.disabled = !entry.available;
    const label = Array.from(scope.options).find(o => o.value === String(entry.offering || ""));
    open.append(element("small", (label?.text || "Unavailable") + " · " +
      new Date(entry.updated).toLocaleString("en", { dateStyle: "medium", timeStyle: "short" })));
    open.onclick = () => run("Opening chat…", () => openChat(entry.id));
    remove.className = "secondary delete";
    remove.setAttribute("aria-label", "Delete chat " + entry.title);
    remove.onclick = async () => {
      if (!window.confirm("Permanently delete this chat and its messages?")) return;
      await run("Deleting chat…", async () => {
        await request(entry.id + "/", "DELETE");
        if (entry.id === chat) reset();
        await loadHistory();
      });
    };
    li.append(open, remove);
    return li;
  }

  async function loadHistory(more = false) {
    const data = await request("?offset=" + (more ? list.children.length : 0));
    if (!more) list.replaceChildren();
    list.append(...data.history.map(historyItem));
    if (!list.children.length) list.append(element("li", "No saved chats yet."));
    get("more").hidden = !data.more;
    showArchive(true);
  }

  launch.hidden = false;
  launch.onclick = async () => {
    panel.showModal();
    launch.setAttribute("aria-expanded", "true");
    if (busy) return;
    await run("Loading assistant…", async () => {
      const data = await request();
      const selection = scope.value;
      scope.length = 1;
      for (const course of data.courses) scope.add(new Option(course.name, course.id));
      scope.value = selection;
      if (scope.selectedIndex === -1) {
        scope.selectedIndex = 0;
        reset();
      }
      noCourses = data.courses.length ? "" : "No courses are available for this account.";
      question.maxLength = data.max_input;
      ready = true;
    });
    if (!question.disabled && archive.hidden && panel.open) question.focus({ preventScroll: true });
  };
  get("close").onclick = () => panel.close();
  panel.onclose = () => {
    launch.setAttribute("aria-expanded", "false");
    launch.focus();
  };
  history.onclick = () => {
    if (archive.hidden) run("Loading chat history…", () => loadHistory());
    else {
      showArchive(false);
      history.focus();
    }
  };
  get("more").onclick = () => run("Loading history…", () => loadHistory(true));
  get("older").onclick = () => run("Loading messages…", async () => {
    appendPage(await request(chat + "/?offset=" + messages.children.length), true);
  });
  get("new").onclick = () => {
    reset();
    if (scope.disabled) get("close").focus();
    else scope.focus();
  };
  scope.onchange = () => { submission = null; };
  for (const button of suggestions) {
    button.onclick = () => {
      question.value = button.textContent.trim();
      submission = null;
      state();
      question.focus();
    };
  }
  question.oninput = () => { submission = null; state(); };
  question.onkeydown = event => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      if (!submit.disabled) form.requestSubmit();
    }
  };
  form.onsubmit = async event => {
    event.preventDefault();
    if (submit.disabled || busy) return;
    const text = question.value.trim();
    await run("Reviewing results…", async () => {
      submission ||= crypto.randomUUID();
      welcome.hidden = true;
      const pending = bubble("user", text);
      messages.append(pending);
      stream.scrollTop = stream.scrollHeight;
      try {
        const data = await request("send/", "POST", {
          question: text, request_id: submission, chat, offering: Number(scope.value) || null,
        });
        chat = data.id;
        messages.append(messageBubble(data.messages[1]));
        question.value = "";
        stream.scrollTop = pending.offsetTop - stream.offsetTop;
      } catch (err) {
        pending.remove();
        welcome.hidden = Boolean(chat);
        throw err;
      }
    });
    if (panel.open) {
      if (question.disabled) get("close").focus();
      else question.focus({ preventScroll: true });
    }
  };
})();
