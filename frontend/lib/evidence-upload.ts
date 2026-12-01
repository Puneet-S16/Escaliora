const MAX_LIMIT = 100 * 1024 * 1024;
const DEFAULT_LIMIT = 20 * 1024 * 1024;
const uploadHeaders = ["content-type", "cookie", "origin", "x-evidence-name"] as const;

function failure(status: number, detail: string) {
  return Response.json({ detail }, { status, headers: { "Cache-Control": "no-store" } });
}

export async function forwardEvidenceUpload(request: Request, destination: URL, configuredLimit?: string) {
  const limit = configuredLimit === undefined ? DEFAULT_LIMIT : Number(configuredLimit);
  if (!Number.isSafeInteger(limit) || limit < 1 || limit > MAX_LIMIT) {
    return failure(503, "Evidence uploads are temporarily unavailable.");
  }
  const declared = new Set<bigint>();
  for (const name of ["content-length", "x-evidence-size"]) {
    const value = request.headers.get(name);
    if (value === null) continue;
    if (!/^\d{1,20}$/.test(value)) return failure(400, "Invalid upload length.");
    declared.add(BigInt(value));
  }
  if (declared.size > 1) return failure(400, "Upload length does not match the selected file.");
  const count = declared.values().next().value;
  if (count !== undefined && count > BigInt(limit)) {
    return failure(413, "File exceeds the evidence upload limit.");
  }

  const headers = new Headers();
  for (const name of uploadHeaders) {
    const value = request.headers.get(name);
    if (value !== null) headers.set(name, value);
  }
  if (count !== undefined) headers.set("x-evidence-size", count.toString());

  let received = 0;
  let tooLarge = false;
  const body = request.body?.pipeThrough(new TransformStream<Uint8Array, Uint8Array>({
    transform(chunk, controller) {
      received += chunk.byteLength;
      if (received <= limit) {
        controller.enqueue(chunk);
      } else {
        tooLarge = true;
        controller.error(new Error("Evidence upload limit exceeded"));
      }
    },
  }));

  try {
    const options: RequestInit & { duplex: "half" } = {
      method: "POST",
      headers,
      body,
      duplex: "half",
      redirect: "error",
      signal: request.signal,
      cache: "no-store",
    };
    const response = await fetch(destination, options);
    return new Response(response.body, {
      status: response.status,
      headers: {
        "Cache-Control": "no-store",
        "Content-Type": response.headers.get("content-type") ?? "application/json",
      },
    });
  } catch {
    return tooLarge
      ? failure(413, "File exceeds the evidence upload limit.")
      : failure(503, "Evidence upload could not reach the server. Try again.");
  }
}
