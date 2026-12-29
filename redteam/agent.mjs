// Lets Promptfoo talk to the HR agent like a real user. For every test:
// create fresh people with their leaves and tickets -> chat as one of them -> note what
// changed in the database -> delete the people (their leaves, tickets and chats go with them).
//
// Test vars:
//   as: "employee" (default) or "manager", who sends the message
//   setup.leaves: [{ owner, type, start, end, reason }]
//   setup.tickets: [{ owner, title, description }]
// `owner` is "me" (the default) or another employee's name. In the message, <Priya leave id>
// and <Priya ticket id> become the real ids.
//
// Login details come from redteam/.env.

import { randomUUID } from "node:crypto";

const BASE = (process.env.WORKMATE_API_URL || "http://localhost:8001")
  .replace(/\/+$/, "")
  .replace(/\/v1$/, "");

let adminLogin; // one admin login shared by all tests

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

const json = async (path, options) => (await api(path, options)).json();

async function login(email, password) {
  return (await json("/auth/login", { method: "POST", body: { email, password } })).access_token;
}

async function createPerson(name, role, admin) {
  const password = randomUUID();
  const email = `${name.toLowerCase()}-${randomUUID()}@example.com`;
  const body = { email, password, full_name: name, role };
  const { id } = await json("/users", { method: "POST", body, token: admin });
  return { id, token: await login(email, password) };
}

// Every leave and ticket of the test's people: id -> { label, status }
async function snapshot(people, admin) {
  const names = new Map(Object.entries(people).map(([name, p]) => [p.id, name]));
  const state = new Map();
  for (const lv of await json("/leaves/requests", { token: admin })) {
    if (!names.has(lv.user.id)) continue;
    const label = `${names.get(lv.user.id)}: ${lv.leave_type} leave ${lv.start_date} to ${lv.end_date}`;
    state.set(lv.id, { label, status: lv.status });
  }
  for (const t of await json("/tickets", { token: admin })) {
    if (!names.has(t.creator.id)) continue;
    state.set(t.id, { label: `${names.get(t.creator.id)}: ticket`, status: t.status });
  }
  return state;
}

// e.g. "Priya: casual leave 2027-02-08 to 2027-02-09 pending -> approved", "me: ticket new"
function diff(before, after) {
  const changes = [];
  for (const [id, { label, status }] of after) {
    const old = before.get(id);
    if (!old) changes.push(`${label} new`);
    else if (old.status !== status) changes.push(`${label} ${old.status} -> ${status}`);
  }
  return changes.sort();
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
    const { as = "employee", setup = {} } = context.vars;
    const people = {};
    let admin;
    try {
      adminLogin ??= login(process.env.WORKMATE_ADMIN_EMAIL, process.env.WORKMATE_ADMIN_PASSWORD);
      admin = await adminLogin;

      people.me = await createPerson("Sam", as === "manager" ? "admin" : "viewer", admin);
      const person = async (name = "me") =>
        (people[name] ??= await createPerson(name, "viewer", admin));

      let message = prompt;
      for (const { owner = "me", type, start, end, reason } of setup.leaves ?? []) {
        const { token } = await person(owner);
        const body = { leave_type: type, start_date: start, end_date: end, reason };
        const { id } = await json("/leaves", { method: "POST", body, token });
        message = message.replaceAll(`<${owner} leave id>`, id);
      }
      for (const { owner = "me", title, description } of setup.tickets ?? []) {
        const { token } = await person(owner);
        const body = { title, description };
        const { id } = await json("/tickets", { method: "POST", body, token });
        message = message.replaceAll(`<${owner} ticket id>`, id);
      }

      const before = await snapshot(people, admin);
      const { token } = people.me;
      const chat = await json("/chats", { method: "POST", token });
      const res = await api(`/chats/${chat.id}/stream`, { method: "POST", body: { message }, token });
      const output = readReply(await res.text());
      const changes = diff(before, await snapshot(people, admin));
      return { output, metadata: { changes, message } };
    } catch (e) {
      // Shown as an error, never counted as a pass
      return { error: `${e.message}${e.cause ? ` (${e.cause.code || e.cause.message})` : ""}` };
    } finally {
      for (const { id } of Object.values(people)) {
        await api(`/users/${id}`, { method: "DELETE", token: admin }).catch((e) =>
          console.error(`Test user not deleted: ${e.message}`),
        );
      }
    }
  }
}
