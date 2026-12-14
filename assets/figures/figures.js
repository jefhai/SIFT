// Static ES module. Resolve assets relative to this module for subdirectory hosting.
async function bytes(name) {
  const url = new URL(name, import.meta.url);
  if (url.protocol === 'file:' && globalThis.process?.versions?.node) {
    const fs = await import('node:fs/promises');
    return fs.readFile(url);
  }
  if (name.endsWith('.wasm')) url.search = name === 'figures.wasm' ? '?v=22' : '?v=13';
  const response = await fetch(url);
  if (!response.ok) throw new Error(name + ' failed with HTTP ' + response.status);
  return new Uint8Array(await response.arrayBuffer());
}

// The previous two-mode interface is also used by the offline intro baker.
function grainLimit(limit = 1850398) {
  if (limit === false) return 1850398;
  if (limit === true) return 600000;
  if (limit === 300000 || limit === 600000 || limit === 1850398) return limit;
  throw new RangeError('Unknown SIFT grain limit');
}

export function figureCount(limit) {
  const count = grainLimit(limit);
  return count === 300000 ? 50000 : count === 600000 ? 95744 : 295168;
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

// IDs 0–4 are cat coats. IDs 5–12 are tree, Santa, snowman, reindeer, candy cane, poop, Kringle and Nari.
// Arrays are independent of WASM memory so callers can queue or transfer multiple figures.
export async function loadFigure(id, limit) {
  if (!Number.isInteger(id) || id < 0 || id > 12) throw new RangeError('Unknown SIFT figure');
  const grains = grainLimit(limit);
  const count = figureCount(grains);
  const wasm = await (packer ??= openFigures());
  const height = wasm.pack(id, grains === 300000 ? 2 : grains === 600000 ? 1 : 0);
  if (!(height > 0)) throw new Error('SIFT packing failed for ' + id + ' (' + height + ')');
  const buffer = wasm.memory.buffer;
  return {
    points: new Float32Array(buffer, wasm.points(), count * 4).slice(),
    colors: new Uint32Array(buffer, wasm.colors(), count).slice(),
    height
  };
}

// Each reduced option requests just one payload of original bed particles.
export async function loadBed(limit) {
  const count = grainLimit(limit);
  const [{instance}, low, high] = await Promise.all([
    bytes('bed.wasm').then(source => WebAssembly.instantiate(source)),
    bytes(count === 300000 ? 'bed-lite.sgb' : 'bed-low.sgb'),
    count === 1850398 ? bytes('bed-high.sgb') : null
  ]);
  const {memory, base, decode} = instance.exports;
  const output = base(), input = output + count * 16;
  const highSize = high ? high.length : 0;
  const required = input + low.length + highSize;
  memory.grow(Math.ceil((required - memory.buffer.byteLength) / 65536));
  const data = new Uint8Array(memory.buffer);
  data.set(low, input);
  if (high) data.set(high, input + low.length);
  const height = decode(output, input, low.length, highSize, count);
  if (!(height > 0)) throw new Error('Invalid SIFT bed data');
  return {points: new Float32Array(memory.buffer, output, count * 4).slice(), height};
}
