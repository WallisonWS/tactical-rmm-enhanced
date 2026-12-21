export async function writeDownloadChunkThenAck(opts: {
  chunk: ArrayBuffer;
  writeChunk: (buf: ArrayBuffer) => Promise<void>;
  ack: () => Promise<unknown>;
  afterWrite?: () => void | Promise<void>;
}): Promise<void> {
  await opts.writeChunk(opts.chunk);
  await opts.afterWrite?.();
  await opts.ack();
}
