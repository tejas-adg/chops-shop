// Deno client: one reconnecting SSH tunnel + WebSocket, and a loopback-only submit API.
type Config = {
  token: string;
  ssh: string;
  identity: string;
  knownHosts: string;
  hosts: string[];
  user: string;
  hostKeyAlias: string;
};
const cfg = JSON.parse(await Deno.readTextFile(Deno.args[0])) as Config;
if (
  !/^[a-f0-9]{64}$/.test(cfg.token) || !cfg.hosts.length ||
  !cfg.hosts.every((h) => /^[a-z0-9][a-z0-9.-]*$/i.test(h)) ||
  !/^[a-z][a-z0-9_-]*$/i.test(cfg.user)
) throw new Error("Invalid local bridge configuration");
const delay = (ms: number) =>
  new Promise<void>((resolve) => setTimeout(resolve, ms));
const bytes = new TextEncoder();
type Pending = {
  note: string;
  done: (status: number) => void;
  sent: boolean;
  sentAt: number;
  timer: ReturnType<typeof setTimeout>;
};
const pending = new Map<string, Pending>();
let socket: WebSocket | undefined;
let ready = false;
let lastReply = 0;
let shuttingDown = false;
let activeTunnel: Deno.ChildProcess | undefined;

function finish(id: string, status: number) {
  const item = pending.get(id);
  if (!item) return;
  pending.delete(id);
  clearTimeout(item.timer);
  item.done(status);
}
function drain() {
  if (!ready || socket?.readyState !== WebSocket.OPEN) return;
  // One in flight: preserves submission order across reconnects.
  const next = pending.entries().next().value;
  if (!next || next[1].sent) return;
  const [id, item] = next;
  socket.send(JSON.stringify({ type: "append", id, note: item.note }));
  item.sent = true;
  item.sentAt = Date.now();
}
async function connect() {
  const ws = new WebSocket("ws://127.0.0.1:18763/workbench");
  socket = ws;
  return await new Promise<void>((resolve) => {
    let ended = false;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const timer = setInterval(() => {
      const first = pending.values().next().value;
      if (
        Date.now() - lastReply > 6500 ||
        (first?.sent && Date.now() - first.sentAt > 7000)
      ) ws.close();
      else if (ready && ws.readyState === WebSocket.OPEN) {
        ws.send('{"type":"ping"}');
      }
    }, 2000);
    lastReply = Date.now();
    const end = () => {
      if (ended) return;
      ended = true;
      clearInterval(timer);
      if (retry !== undefined) clearTimeout(retry);
      ready = false;
      for (const item of pending.values()) item.sent = false;
      resolve();
    };
    ws.onopen = () => ws.send(cfg.token);
    ws.onerror = end;
    ws.onclose = end;
    ws.onmessage = ({ data }) => {
      const msg = JSON.parse(String(data));
      lastReply = Date.now();
      if (msg.type === "ready") {
        ready = true;
        drain();
      }
      if (msg.type === "ack" || msg.type === "rejected") {
        finish(msg.id, msg.type === "ack" ? 200 : 422);
        drain();
      }
      if (msg.type === "retry" && pending.has(msg.id)) {
        retry = setTimeout(() => {
          const item = pending.get(msg.id);
          if (item) item.sent = false;
          drain();
        }, 1000);
      }
    };
  });
}
async function tunnelForever() {
  let wait = 500, index = 0;
  while (!shuttingDown) {
    const host = cfg.hosts[index % cfg.hosts.length];
    const child = new Deno.Command(cfg.ssh, {
      args: [
        "-N",
        "-T",
        "-i",
        cfg.identity,
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "ServerAliveInterval=5",
        "-o",
        "ServerAliveCountMax=2",
        "-o",
        "ConnectTimeout=4",
        "-o",
        "ExitOnForwardFailure=yes",
        "-o",
        "UserKnownHostsFile=" + cfg.knownHosts,
        "-o",
        "HostKeyAlias=" + cfg.hostKeyAlias,
        "-L",
        "127.0.0.1:18763:127.0.0.1:18763",
        cfg.user + "@" + host,
      ],
      stdin: "null",
      stdout: "null",
      stderr: "null",
    }).spawn();
    activeTunnel = child;
    let exited = false;
    const died = child.status.then(() => {
      exited = true;
      socket?.close();
    });
    const started = Date.now();
    while (!exited && !shuttingDown) {
      await Promise.race([delay(700), died]);
      if (exited || shuttingDown) break;
      await Promise.race([connect(), died]);
      // Reuse an intact tunnel if only the WebSocket endpoint restarted.
    }
    if (!exited) {
      try {
        child.kill();
      } catch { /* already exited */ }
    }
    await died;
    if (shuttingDown) break;
    if (Date.now() - started < 6000) index++;
    else wait = 500;
    await delay(wait);
    wait = Math.min(wait * 2, 6000);
  }
}
const controller = new AbortController();
for (const sig of ["SIGINT", "SIGBREAK"] as const) {
  Deno.addSignalListener(sig, () => {
    shuttingDown = true;
    socket?.close();
    try {
      activeTunnel?.kill();
    } catch {
      /* already exited */
    }
    controller.abort();
  });
}
const server = Deno.serve({
  hostname: "127.0.0.1",
  port: 18764,
  signal: controller.signal,
}, async (req) => {
  if (
    req.headers.has("origin") ||
    req.headers.get("authorization") !== "Bearer " + cfg.token
  ) {
    return new Response(null, { status: 403 });
  }
  const path = new URL(req.url).pathname;
  if (path === "/health" && req.method === "GET") {
    return Response.json({ connected: ready, queued: pending.size }, {
      status: ready ? 200 : 503,
    });
  }
  if (path !== "/note" || req.method !== "POST") {
    return new Response(null, { status: 404 });
  }
  if (pending.size >= 16) return new Response(null, { status: 429 });
  const reader = req.body?.getReader();
  if (!reader) return new Response(null, { status: 422 });
  const payload = new Uint8Array(2048);
  let length = 0;
  try {
    while (true) {
      const part = await Promise.race([
        reader.read(),
        delay(3000).then(() => null),
      ]);
      if (
        part === null ||
        (!part.done && length + part.value.length > payload.length)
      ) {
        void reader.cancel();
        return new Response(null, { status: part === null ? 408 : 413 });
      }
      if (part.done) break;
      payload.set(part.value, length);
      length += part.value.length;
    }
  } catch {
    return new Response(null, { status: 400 });
  }
  let note: string;
  try {
    note = new TextDecoder("utf-8", { fatal: true }).decode(
      payload.subarray(0, length),
    ).trim();
  } catch {
    return new Response(null, { status: 422 });
  }
  if (
    !note || bytes.encode(note).length > 2048 || /[\x00-\x1f\x7f]/.test(note)
  ) {
    return new Response(null, { status: 422 });
  }
  if (pending.size >= 16) return new Response(null, { status: 429 });
  const id = crypto.randomUUID();
  const status = await new Promise<number>((done) => {
    const timer = setTimeout(() => {
      finish(id, 503);
      drain();
    }, 45000);
    pending.set(id, { note, done, timer, sent: false, sentAt: 0 });
    drain();
  });
  return Response.json({ acknowledged: status === 200 }, { status });
});
tunnelForever().catch(() => {
  try {
    activeTunnel?.kill();
  } catch { /* already exited */ }
  Deno.exit(1);
});
await server.finished;
