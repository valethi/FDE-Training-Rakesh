const list = document.querySelector("#jobs");
const message = document.querySelector("#message");
let token = ""; // kept in memory only, so it is gone when the page closes

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
  });
  const body = await response.json();
  if (!response.ok) throw new Error(body.error.message);
  return body;
}

function button(label, job, action) {
  const element = document.createElement("button");
  element.textContent = label;
  element.setAttribute("aria-label", `${label} job ${job.id}: ${job.description}`);
  element.addEventListener("click", async () => {
    element.disabled = true; // prevents a second click while the first is on its way
    try {
      if (!(await action())) return;
      await load();
      message.textContent = `Job ${job.id} updated.`;
    } catch (error) {
      message.textContent = error.message;
    } finally {
      element.disabled = false;
    }
  });
  return element;
}

function show(job) {
  const item = document.createElement("li");
  const cost = (job.cost_pence / 100).toLocaleString("en-GB", { style: "currency", currency: "GBP" });
  item.append(`${job.description}, ${cost}, ${job.status.replaceAll("_", " ")} `); // text, never HTML
  if (job.status === "awaiting_approval") {
    item.append(
      button("Approve", job, () => api(`/api/jobs/${job.id}/approval`, { method: "POST" })),
      button("Refuse", job, () => {
        const reason = prompt("Reason for refusing");
        if (reason === null) return false;
        return api(`/api/jobs/${job.id}/refusal`, { method: "POST", body: JSON.stringify({ reason }) });
      }),
    );
  }
  return item;
}

async function load() {
  const jobs = await api("/api/jobs");
  list.replaceChildren(...jobs.map(show));
  message.textContent = jobs.length ? "" : "There are no jobs yet.";
}

document.querySelector("#sign-in").addEventListener("submit", async (event) => {
  event.preventDefault();
  token = document.querySelector("#token").value;
  message.textContent = "Loading…";
  try {
    await load();
  } catch (error) {
    list.replaceChildren();
    message.textContent = error.message;
  }
});
