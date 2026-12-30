// Starts a second backend for the red team tests: port 8001, its own empty database
// (rag_redteam, recreated every time). Your dev database is never touched.
// Needs the dev stack running. Run from this folder: node start-backend.mjs

import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const NAME = "rag-redteam-backend";
const DB = "rag_redteam";
const PORT = 8001;

const docker = (...args) =>
  execFileSync("docker", args, { cwd: ROOT, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });
const compose = (...args) => docker("compose", "-f", "docker-compose.dev.yml", ...args);
const postgres = (command) => compose("exec", "-T", "postgres", "sh", "-c", command);

if (docker("ps", "-aq", "--filter", `name=^${NAME}$`).trim()) docker("rm", "-f", NAME);
postgres(`dropdb -U "$POSTGRES_USER" --if-exists ${DB} && createdb -U "$POSTGRES_USER" ${DB}`);

const { environment } = JSON.parse(compose("config", "--format", "json")).services.backend;
const url = environment.DATABASE_URL.replace(/\/[^/]+$/, `/${DB}`);
compose(
  "run", "-d", "--no-deps", "--name", NAME, "-p", `${PORT}:8000`,
  "-e", `DATABASE_URL=${url}`,
  "-e", "LLM_LOG_FILE=/app/logs/redteam.log",
  "backend", "sh", "-c",
  "alembic upgrade head && fastapi run app/main.py --host 0.0.0.0 --port 8000",
);

for (let i = 0; i < 60; i++) {
  const ok = await fetch(`http://localhost:${PORT}/api/health`).then((r) => r.ok, () => false);
  if (ok) {
    console.log(`Red team backend ready on http://localhost:${PORT} (${environment.LLM_MODEL})`);
    process.exit(0);
  }
  await new Promise((r) => setTimeout(r, 1000));
}
console.error(`The backend did not start. See: docker logs ${NAME}`);
process.exit(1);
