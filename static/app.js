const el = (id) => document.getElementById(id);
let gameId = null;

async function call(method, path, body) {
  const options = { method, headers: {} };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error((data && data.detail && typeof data.detail === "string") ? data.detail : "Something went wrong.");
  }
  return data;
}

function showError(message) {
  el("error").textContent = message || "";
  el("error").hidden = !message;
}

function line(label, text) {
  const item = document.createElement("li");
  const who = document.createElement("strong");
  who.textContent = label;
  item.appendChild(who);
  item.appendChild(document.createTextNode(" " + text));
  return item;
}

function render(view) {
  gameId = view.id;
  el("category").textContent = view.category;
  el("count").textContent = view.used + " / " + view.max;
  const list = el("history");
  list.replaceChildren();
  for (const entry of view.history) {
    if (entry.kind === "ask") {
      list.appendChild(line("You asked:", entry.text));
      list.appendChild(line("Host:", entry.reply));
    } else if (entry.kind === "guess") {
      list.appendChild(line("You guessed:", entry.text));
      list.appendChild(line("Host:", entry.reply));
    } else if (entry.kind === "hint") {
      list.appendChild(line("Hint:", entry.reply));
    } else {
      list.appendChild(line("Host:", entry.reply));
    }
  }
  const over = view.status !== "playing";
  el("hint").hidden = !view.hint_ready;
  for (const control of el("move").querySelectorAll("input, button")) {
    control.disabled = over;
  }
  el("result").hidden = !over;
  if (view.status === "won") {
    el("result").textContent = "You won! It was the " + view.answer + ".";
  } else if (view.status === "lost") {
    el("result").textContent = "You lost. It was the " + view.answer + ".";
  }
}

async function run(task) {
  showError("");
  try {
    render(await task());
  } catch (problem) {
    showError(problem.message);
  }
}

el("move").addEventListener("submit", (event) => {
  event.preventDefault();
  const action = (event.submitter && event.submitter.dataset.action) || "ask";
  const text = el("text").value;
  run(async () => {
    const view = await call("POST", "/games/" + gameId + "/" + action, { text });
    el("text").value = "";
    return view;
  });
});

el("hint").addEventListener("click", () => run(() => call("POST", "/games/" + gameId + "/hint")));
el("new").addEventListener("click", () => run(() => call("POST", "/games")));

run(async () => (await call("GET", "/games/latest")) || call("POST", "/games"));
