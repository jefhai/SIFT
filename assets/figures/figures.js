// Static ES module. Resolve assets relative to this module for subdirectory hosting.
async function bytes(name) {
  const url = new URL(name, import.meta.url);
  if (url.protocol === 'file:' && globalThis.process?.versions?.node) {
    const fs = await import('node:fs/promises');
    return fs.readFile(url);
  }
  const response = await fetch(url);
  if (!response.ok) throw new Error(name + ' failed with HTTP ' + response.status);
  return new Uint8Array(await response.arrayBuffer());
}

let packer;
async function openFigures() {
  try {
    const {instance} = await WebAssembly.instantiate(await bytes('figures.wasm'), {math: Math});
    return instance.exports;
  } catch (error) {
    packer = undefined;
    throw error;
  }
}

// IDs 0–4 are cat coats. IDs 5–10 are tree, Santa, snowman, reindeer, candy cane and poop.
// Arrays are independent of WASM memory so callers can queue or transfer multiple figures.
export async function loadFigure(id, small) {
  if (!Number.isInteger(id) || id < 0 || id > 10) throw new RangeError('Unknown SIFT figure');
  const wasm = await (packer ??= openFigures());
  const count = small ? 95744 : 295168;
  const height = wasm.pack(id, small ? 1 : 0);
  if (!(height > 0)) throw new Error('SIFT packing failed for ' + id + ' (' + height + ')');
  const buffer = wasm.memory.buffer;
  return {
    points: new Float32Array(buffer, wasm.points(), count * 4).slice(),
    colors: new Uint32Array(buffer, wasm.colors(), count).slice(),
    height
  };
}

// The larger chunk is requested only at full resolution. No bed particles are synthesized.
export async function loadBed(small) {
  const [{instance}, low, high] = await Promise.all([
    bytes('bed.wasm').then(source => WebAssembly.instantiate(source)),
    bytes('bed-low.sgb'),
    small ? null : bytes('bed-high.sgb')
  ]);
  const {memory, base, decode} = instance.exports;
  const count = small ? 600000 : 1850398;
  const output = base(), input = output + count * 16;
  const highSize = high ? high.length : 0;
  const required = input + low.length + highSize;
  memory.grow(Math.ceil((required - memory.buffer.byteLength) / 65536));
  const data = new Uint8Array(memory.buffer);
  data.set(low, input);
  if (high) data.set(high, input + low.length);
  const height = decode(output, input, low.length, highSize);
  if (!(height > 0)) throw new Error('Invalid SIFT bed data');
  return {points: new Float32Array(memory.buffer, output, count * 4).slice(), height};
}
