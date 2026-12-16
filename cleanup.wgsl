// SIFT cleanup uses the same local basket frame as the collision solver.
// Distances in metres. count shares the final 16-byte row with the landing point.
struct Parameters {
    center: vec4f, right: vec4f, up: vec4f, front: vec4f,
    landing: vec3f, count: u32
}
@group(0) @binding(0) var<uniform> p: Parameters;
@group(0) @binding(1) var<storage, read_write> points: array<vec4f>;
@group(0) @binding(2) var<storage, read_write> velocity: array<vec4f>;
@group(0) @binding(3) var<storage, read_write> cells: array<atomic<u32>>;
@group(0) @binding(4) var<storage, read_write> report: array<atomic<u32>>;
@group(0) @binding(5) var<storage, read_write> cargo: array<vec4f>;

fn localPoint(pos: vec3f) -> vec3f {
    let d = pos - p.center.xyz;
    return vec3f(dot(d,p.right.xyz), dot(d,p.up.xyz), dot(d,p.front.xyz));
}

fn inBasket(q: vec3f) -> bool {
    return abs(q.x) <= .056 && q.z >= -.067 && q.z <= .068 && q.y >= -.003 && q.y <= .059;
}

// Density 1600 kg/m³. Two atomics with a carry keep the nanogram total
// independent of execution order, including loads heavier than 4.295 grams.
fn weigh(radius: f32) {
    let r = radius * 1000.;
    let mass = u32(round(6702064.328 * r*r*r));
    let low = atomicAdd(&report[7000], mass);
    if (low > 0xffffffffu - mass) { atomicAdd(&report[7001], 1u); }
}

@compute @workgroup_size(256)
fn Survey(@builtin(global_invocation_id) id: vec3u) {
    if (id.x >= p.count) { return; }
    let g = points[id.x];
    if (g.w <= 0.) { return; }
    let c = vec3i(floor((g.xyz + vec3f(.25,0,.175))*vec3f(200,250,200)));
    if (all(c >= vec3i(0)) && all(c < vec3i(100,22,70))) {
        atomicAdd(&cells[u32(c.x + c.z*100 + c.y*7000)], 1u);
    }
    if (inBasket(localPoint(g.xyz))) {
        weigh(g.w);
        atomicAdd(&report[7002], 1u);
    }
}

@compute @workgroup_size(128)
fn Resolve(@builtin(global_invocation_id) id: vec3u) {
    if (id.x >= 7000u) { return; }
    var h = 0u;
    // A gap or a single isolated grain ends the connected column.
    for (var k = 0u; k < 22u; k++) {
        let n = atomicLoad(&cells[id.x + 7000u*k]);
        if (n < 2u) { break; }
        h = 4000u*k + min(n*320u, 4000u);
    }
    atomicStore(&report[id.x], h);
}

@compute @workgroup_size(256)
fn Extract(@builtin(global_invocation_id) id: vec3u) {
    let i = id.x;
    if (i >= p.count) { return; }
    let g = points[i];
    if (g.w <= 0. || any(abs(g.xyz-p.center.xyz) > vec3f(.125))) { return; }
    let q = localPoint(g.xyz);
    if (inBasket(q)) {
        let slot = atomicAdd(&report[7002], 1u);
        cargo[slot] = vec4f(q,g.w);
        weigh(g.w);
        // Preserve other particle IDs, including learned history and colours.
        points[i].w = 0.;
        // The contact solvers store velocity, spin and recurrent state in
        // one 48-byte record. A zero-radius slot is excluded by all their passes.
        if(arrayLength(&velocity)==3u*arrayLength(&points)){velocity[3u*i]=vec4f();}
        else{velocity[i]=vec4f();}
    } else if (abs(q.x) <= .061 && abs(q.z) <= .073 && q.y >= -.008 && q.y <= .064) {
        if(arrayLength(&velocity)!=3u*arrayLength(&points)){velocity[i].w = 0.;} // wake only immediate neighbours of the departing load
    }
}

fn noise(input: u32) -> f32 {
    var v = input;
    v ^= v >> 16u; v *= 0x7feb352du; v ^= v >> 15u; v *= 0x846ca68bu; v ^= v >> 16u;
    return f32(v) / 4294967296.;
}

// Once detached from the main tray, grains slide in the tilted scoop and
// follow the same ballistic presentation path as CleanupBed.compute.
@compute @workgroup_size(256)
fn Pour(@builtin(global_invocation_id) id: vec3u) {
    let i = id.x;
    if (i >= p.count) { return; }
    var q = points[i];
    // Grains up to 3 mm past the nominal leading edge still belong to the
    // basket. Keep those attached too until the caller starts the pour.
    let t = max(0., p.center.w - .095*max(0.,.065-q.z)/.13);
    let a = 9.80665*.76;
    let travel = max(0., .066-q.z);
    let flight = max(0., t - sqrt(2.*travel/a));
    q.z += min(travel, .5*a*t*t);
    var world = p.center.xyz + p.right.xyz*q.x + p.up.xyz*q.y + p.front.xyz*q.z;
    if (flight > 0.) {
        let dish = p.right.w > .5;
        let angle = noise(i+7285u)*6.2831853;
        let radial = sqrt(noise(i+107u))*(.72+.28*noise(i+41u));
        let extent = select(vec2f(.047,.041),vec2f(.038,.025),dish);
        let lateral = radial*extent*vec2f(cos(angle),sin(angle)) + p.right.xz*(q.x*.22);
        let floorY = p.landing.y + q.w + min(.0055,f32(p.count)*.00000053)*noise(i+369u)*(1.-radial*radial);
        let y = max(floorY,world.y-.5*9.80665*flight*flight);
        var xz = mix(world.xz,p.landing.xz+lateral,min(1.,flight*6.5));
        if (dish) {
            let offset = xz - vec2f(p.up.w,p.front.w);
            xz -= 2.*sign(offset)*max(vec2f(0.),abs(offset)-vec2f(.083,.044));
        } else {
            let offset = xz - vec2f(p.up.w,p.front.w);
            let dist = max(length(offset),1e-6);
            let inner = clamp(.063+.1*y,.063,.078)-q.w;
            xz -= offset*(1.45*max(0.,dist-inner)/dist);
        }
        world = vec3f(xz.x,y,xz.y);
    }
    cargo[i] = vec4f(world,q.w);
}

// Keep the deposit untouched. Spread the grains only above the can rim.
@compute @workgroup_size(256)
fn Toss(@builtin(global_invocation_id) id: vec3u) {
    let i=id.x;
    if(i>=arrayLength(&points)){return;}
    let q=points[i];
    let elapsed=max(0.,p.center.w-.072*noise(i+119u));
    let speed=2.08+.32*noise(i+711u);
    let peak=speed/9.80665;
    let fall=max(0.,elapsed-peak);
    let t=elapsed-.14*fall*fall/peak;
    let h=max(0.,t*(speed-4.903325*t));
    let a=6.2831853*noise(i+921u);
    let r=.071*noise(i+103u)*smoothstep(.17,.292,h);
    cargo[i]=q+vec4f(r*cos(a),h,r*sin(a),0.);
}
