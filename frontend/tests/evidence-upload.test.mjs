import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { once } from "node:events";
import { createServer } from "node:http";
import { test } from "node:test";
import { forwardEvidenceUpload } from "../lib/evidence-upload.ts";

const limit = 20 * 1024 * 1024;

async function upstream(t, handle) {
  const server = createServer(handle);
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  t.after(() => {
    server.closeAllConnections();
    return new Promise((resolve) => server.close(resolve));
  });
  return new URL(`http://127.0.0.1:${server.address().port}/upload`);
}

function request(body, headers = {}) {
  return new Request("http://localhost:3000/api/v1/complaints/sample/evidence", {
    method: "POST",
    duplex: "half",
    headers,
    body,
  });
}

test("rejects declared oversize and conflicting lengths before forwarding", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", () => {
    throw new Error("The private API must not receive the file");
  });
  const destination = new URL("http://127.0.0.1:1/upload");
  const rejected = await forwardEvidenceUpload(request("a", {
    "content-length": String(limit + 1),
    "x-evidence-size": String(limit + 1),
  }), destination);
  assert.equal(rejected.status, 413);
  assert.match((await rejected.json()).detail, /upload limit/);

  const mismatch = await forwardEvidenceUpload(request("a", {
    "content-length": "1",
    "x-evidence-size": "2",
  }), destination);
  assert.equal(mismatch.status, 400);
  assert.equal(fetch.mock.callCount(), 0);
});

test("streams all bytes of a valid upload above 10 MiB and preserves the session", async (t) => {
  const bytes = Buffer.alloc(11 * 1024 * 1024, "x");
  const destination = await upstream(t, async (incoming, response) => {
    const hash = createHash("sha256");
    for await (const chunk of incoming) hash.update(chunk);
    response.writeHead(201, { "Content-Type": "application/json" });
    response.end(JSON.stringify({
      sha256: hash.digest("hex"),
      cookie: incoming.headers.cookie,
      origin: incoming.headers.origin,
      filename: incoming.headers["x-evidence-name"],
      length: incoming.headers["x-evidence-size"],
      forwarded: incoming.headers["x-forwarded-for"],
    }));
  });
  const reply = await forwardEvidenceUpload(request(bytes, {
    "content-length": String(bytes.length),
    "cookie": "session=synthetic",
    "origin": "http://localhost:3000",
    "x-evidence-name": "synthetic.txt",
    "x-forwarded-for": "192.0.2.5",
  }), destination);
  assert.equal(reply.status, 201);
  assert.equal(reply.headers.get("cache-control"), "no-store");
  assert.deepEqual(await reply.json(), {
    sha256: createHash("sha256").update(bytes).digest("hex"),
    cookie: "session=synthetic",
    origin: "http://localhost:3000",
    filename: "synthetic.txt",
    length: String(bytes.length),
  });
});

test("bounds chunked uploads without trusting a declared size", async (t) => {
  let received = 0;
  const destination = await upstream(t, (incoming, response) => {
    incoming.on("data", (chunk) => { received += chunk.length; });
    incoming.on("error", () => {});
    incoming.on("end", () => response.end());
  });
  const body = new ReadableStream({
    start(controller) {
      controller.enqueue(new Uint8Array(32));
      controller.enqueue(new Uint8Array(16));
      controller.close();
    },
  });
  const reply = await forwardEvidenceUpload(request(body), destination, "40");
  assert.equal(reply.status, 413);
  assert.ok(received <= 40);
});

test("preserves the private API's format validation response", async (t) => {
  const destination = await upstream(t, (incoming, response) => {
    incoming.resume();
    incoming.on("end", () => {
      response.writeHead(415, { "Content-Type": "application/json" });
      response.end(JSON.stringify({ detail: "Upload a supported format." }));
    });
  });
  const reply = await forwardEvidenceUpload(request("bad"), destination);
  assert.equal(reply.status, 415);
  assert.deepEqual(await reply.json(), { detail: "Upload a supported format." });
});
