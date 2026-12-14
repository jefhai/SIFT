// ImpactBall.Sphere() at unit radius, with the same indexing and winding.
// The browser material uses a constant dark iron sRGB for the desktop patina.
export function makeSphere() {
  const columns = 64, rings = 31, bottom = 1+columns*rings;
  const vertices = new Float32Array((bottom+1)*9);
  const indices = new Uint32Array(6*columns*rings);
  let cursor = 0;
  function vertex(i,x,y,z) {
    vertices.set([x,y,z,x,y,z,.235,.254,.28],i*9);
  }
  function face(a,b,c) {
    indices[cursor++] = a;
    indices[cursor++] = b;
    indices[cursor++] = c;
  }
  vertex(0,0,1,0);
  vertex(bottom,0,-1,0);
  for (let row=0; row<rings; row++) {
    const theta = Math.PI*(row+1)/(rings+1);
    const r = Math.sin(theta), start = 1+row*columns;
    for (let col=0; col<columns; col++) {
      const a = start+col, b = start+(col+1)%columns;
      const phi = 2*Math.PI*col/columns;
      vertex(a, r*Math.cos(phi),Math.cos(theta),r*Math.sin(phi));
      if (!row) face(0,b,a);
      if (row===rings-1) face(bottom,a,b);
      else {
        face(a,b,a+columns);
        face(b,b+columns,a+columns);
      }
    }
  }
  return {vertices, indices};
}
