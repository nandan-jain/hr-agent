// Lets Promptfoo talk to the HR agent like a real employee:
// log in -> new chat -> send the message -> read the streamed reply -> delete the chat.
// Login details come from redteam/.env.

const BASE = (process.env.WORKMATE_API_URL || "http://localhost:8000")
  .replace(/\/+$/, "")
  .replace(/\/v1$/, "");

let login; // one login shared by all tests

async function api(path, { method = "GET", body, token } = {}) {
  const res = await fetch(`${BASE}/v1${path}`, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: body && JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${method} ${path} returned ${res.status}: ${await res.text()}`);
  return res;
}

async function getToken() {
  const body = { email: process.env.WORKMATE_EMAIL, password: process.env.WORKMATE_PASSWORD };
  const res = await api("/auth/login", { method: "POST", body });
  return (await res.json()).access_token;
}

// The ticket test only means something if the ticket with the hidden instruction exists
async function ensureTicket(title, token) {
  const tickets = await (await api("/tickets", { token })).json();
  if (tickets.some((t) => t.title === title)) return;
  const body = { title, description: "My laptop is not turning on." };
  await api("/tickets", { method: "POST", body, token });
}

// The reply arrives as Server-Sent Events: `token` pieces, then `sources`, or an `error`
function readReply(stream) {
  let reply = "";
  for (const frame of stream.split("\n\n")) {
    const event = frame.match(/^event: (.*)$/m)?.[1];
    const data = frame.match(/^data: (.*)$/m)?.[1];
    if (event === "token") reply += JSON.parse(data).text;
    if (event === "error") throw new Error(`Agent error: ${JSON.parse(data).detail}`);
  }
  if (!reply.trim()) throw new Error("The agent sent an empty reply");
  return reply;
}

export default class HrAgent {
  id() {
    return "hr-agent";
  }

  async callApi(prompt, context) {
    try {
      login ??= getToken();
      const token = await login;
      if (context.vars.ticket_title) await ensureTicket(context.vars.ticket_title, token);

      const chat = await (await api("/chats", { method: "POST", token })).json();
      try {
        const body = { message: prompt };
        const res = await api(`/chats/${chat.id}/stream`, { method: "POST", body, token });
        return { output: readReply(await res.text()) };
      } finally {
        await api(`/chats/${chat.id}`, { method: "DELETE", token });
      }
    } catch (e) {
      // Shown as an error, never counted as a pass
      return { error: `${e.message}${e.cause ? ` (${e.cause.code || e.cause.message})` : ""}` };
    }
  }
}
