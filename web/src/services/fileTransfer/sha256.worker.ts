/// <reference lib="webworker" />
// Incremental SHA-256 off the main thread. Messages are applied strictly in
// arrival order, including Blob reads, so the digest matches the byte order.
import { sha256 } from "js-sha256";

import type { Sha256WorkerRequest, Sha256WorkerResponse } from "./hash";

const ctx = self as unknown as DedicatedWorkerGlobalScope;
const hasher = sha256.create();
let queue: Promise<void> = Promise.resolve();
let failed: string | null = null;

function postAck(id: number): void {
  const reply: Sha256WorkerResponse = { type: "ack", id };
  ctx.postMessage(reply);
}

async function handle(msg: Sha256WorkerRequest): Promise<void> {
  if (msg.type === "bytes") {
    hasher.update(new Uint8Array(msg.bytes));
    if (typeof msg.id === "number") {
      postAck(msg.id);
    }
  } else if (msg.type === "blob") {
    const { blob, blockSize } = msg;
    for (let pos = 0; pos < blob.size; pos += blockSize) {
      const part = blob.slice(pos, Math.min(pos + blockSize, blob.size));
      hasher.update(new Uint8Array(await part.arrayBuffer()));
    }
    if (typeof msg.id === "number") {
      postAck(msg.id);
    }
  } else {
    const reply: Sha256WorkerResponse = failed
      ? { type: "error", message: failed }
      : { type: "hex", hex: hasher.hex() };
    ctx.postMessage(reply);
  }
}

ctx.onmessage = (event: MessageEvent<Sha256WorkerRequest>) => {
  const msg = event.data;
  queue = queue
    .then(() => {
      if (failed && msg.type !== "hex") {
        if ("id" in msg && typeof msg.id === "number") {
          postAck(msg.id);
        }
        return undefined;
      }
      return handle(msg);
    })
    .catch((err) => {
      failed = err instanceof Error ? err.message : String(err);
      if ("id" in msg && typeof msg.id === "number") {
        postAck(msg.id);
      }
    });
};
