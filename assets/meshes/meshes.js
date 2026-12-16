// Local-space Unity geometry. Nine floats per vertex: xyz, unit normal, sRGB.
function decode(buffer) {
  const data = new DataView(buffer);
  const text = new TextDecoder('ascii');
  let p = 0;
  const name = n => {
    const result = text.decode(new Uint8Array(buffer, p, n));
    p += n;
    return result;
  };
  const u32 = () => { p += 4; return data.getUint32(p - 4, true); };
  if (name(4) !== 'SFM2') throw new Error('Unexpected SIFT mesh bundle version');
  const count = u32();
  const shapes = Object.create(null);
  let previous = new Float32Array(0);
  for (let i = 0; i < count; i++) {
    const key = name(data.getUint8(p++));
    const nv = u32(), ni = u32(), unique = u32();
    const shared = (nv - unique) * 9;
    if (shared < 0 || shared > previous.length || unique * 21 + ni > data.byteLength - p ||
        ni % 3 || shapes[key])
      throw new Error('Invalid SIFT mesh record: ' + key);
    const vertices = new Float32Array(nv * 9);
    const indices = new Uint32Array(ni);
    if (shared) vertices.set(previous.subarray(previous.length - shared), unique*9);
    const packed = new Uint8Array(unique*21);
    for (let lane = 0; lane < 21; lane++) {
      for (let j = lane; j < packed.length; j += 21) packed[j] = data.getUint8(p++);
    }
    const src = new DataView(packed.buffer);
    for (let j = 0, b = 0; b < packed.length; j += 9, b += 21) {
      vertices[j]     = src.getFloat32(b, true);
      vertices[j + 1] = src.getFloat32(b + 4, true);
      vertices[j + 2] = src.getFloat32(b + 8, true);
      vertices[j + 3] = src.getInt16(b + 12, true) / 32767;
      vertices[j + 4] = src.getInt16(b + 14, true) / 32767;
      vertices[j + 5] = src.getInt16(b + 16, true) / 32767;
      vertices[j + 6] = packed[b + 18] / 255;
      vertices[j + 7] = packed[b + 19] / 255;
      vertices[j + 8] = packed[b + 20] / 255;
    }
    previous = vertices;
    let last = 0;
    for (let j = 0; j < ni; j++) {
      let u = 0, shift = 0, byte;
      do {
        if (shift > 28) throw new Error('Invalid SIFT index encoding');
        byte = data.getUint8(p++);
        u |= (byte & 127) << shift;
        shift += 7;
      } while (byte & 128);
      last += (u >>> 1) ^ -(u & 1);
      if (last < 0 || last >= nv) throw new Error('Out-of-range SIFT index: ' + key);
      indices[j] = last;
    }
    shapes[key] = {vertices, indices};
  }
  if (p !== data.byteLength || !shapes.scoop12) throw new Error('Incomplete SIFT mesh bundle');
  shapes.scoop = shapes.scoop12;
  return shapes;
}

export async function loadMeshes() {
  const response = await fetch(new URL('./meshes.bin?v=38', import.meta.url));
  if (!response.ok) throw new Error('SIFT mesh request failed: ' + response.status);
  const bytes = await response.arrayBuffer();
  const magic = new Uint8Array(bytes);
  // A server may already have decoded gzip using Content-Encoding.
  if (magic[0] !== 31 || magic[1] !== 139) return decode(bytes);
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return decode(await new Response(stream).arrayBuffer());
}
