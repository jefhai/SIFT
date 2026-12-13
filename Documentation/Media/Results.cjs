// Rebuild both README figures with node Documentation/Media/Results.cjs
// Only Node's built-in modules are required. All inputs are archived results.
'use strict'
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const source = path.resolve(__dirname, '../../Approaches/10-EXAMM-7/Results')
const read = name => fs.readFileSync(path.join(source, name), 'utf8').trim()
const json = name => JSON.parse(read(name))
const mean = values => values.reduce((a, b) => a + b, 0) / values.length
const number = x => x.toLocaleString('en-US')
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-8, a + ' differs from ' + b)

function csv(file) {
    const [header, ...lines] = read(file).split(/\r?\n/)
    const keys = header.split(',')
    return lines.map(line => {
        const parts = line.split(',')
        assert.equal(parts.length, keys.length)
        return Object.fromEntries(keys.map((key, i) => [key, parts[i]]))
    })
}

const ink = '#123044', muted = '#466070', rule = '#C8D8DD'
const teal = '#007565', blue = '#385C98', amber = '#AC5314'
const esc = s => String(s).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
const fmt = n => Number(n.toFixed(2))
const fields = []
function text(x, y, value, size=16, weight=400, color=ink, anchor='start') {
    fields.push('<text x="'+fmt(x)+'" y="'+y+'" fill="'+color+'" font-size="'+size+
        '" font-weight="'+weight+'" text-anchor="'+anchor+'">'+esc(value)+'</text>')
}
function ruleLine(x1, y1, x2, y2, color=rule) {
    fields.push('<path d="M'+fmt(x1)+' '+y1+' L'+fmt(x2)+' '+y2+'" stroke="'+color+'" fill="none"/>')
}
function bar(x, y, width, color, outline=false) {
    const paint = outline ? 'fill="#F2F7FA" stroke="'+color+'" stroke-width="2" stroke-dasharray="5 3"' :
        'fill="'+color+'"'
    fields.push('<rect x="'+x+'" y="'+(y-10)+'" width="'+fmt(width)+'" height="20" '+paint+'/>')
}
function grid(x, width, top, bottom, ticks) {
    ticks.forEach((tick, i) => {
        const pos = x + width * i/(ticks.length-1)
        ruleLine(pos, top, pos, bottom, i === 0 ? '#91ABB8' : '#DFE9EC')
        text(pos, bottom+20, tick, 14, 400, muted, 'middle')
    })
}
function heading(title, sub) {
    fields.length = 0
    fields.push('<rect x="0" y="0" width="960" height="6" fill="'+teal+'"/>')
    text(30, 47, title, 28, 700)
    text(30, 76, sub, 17, 400, muted)
    ruleLine(30, 97, 930, 97)
}
function footer(y, line1, line2) {
    fields.push('<rect x="0" y="'+y+'" width="960" height="83" fill="#EAF2F4"/>')
    text(30, y+32, line1, 17, 700)
    text(30, y+59, line2, 16, 400, muted)
}
function save(name, title, description, height) {
    const svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="'+height+
            '" viewBox="0 0 960 '+height+'" role="img" aria-labelledby="title description">',
        '<title id="title">'+esc(title)+'</title>',
        '<desc id="description">'+esc(description)+'</desc>',
        '<rect width="960" height="'+height+'" fill="#FAFCFD"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
        ...fields, '</g>', '</svg>', ''
    ].join('\n')
    assert.ok(!/NaN|Infinity|undefined/.test(svg))
    fs.writeFileSync(path.join(__dirname, name+'.svg'), svg, 'utf8')
}

function gpu() {
    const rows = csv('GPU/summary.csv')
    const frames = csv('GPU/frames.csv')
    const device = read('GPU/device.txt').split(/\r?\n/)[0].replace(/^NVIDIA GeForce /, '')
    const strokes = ['straight','tilt','arc']
    const models = [['TRACE-Auto','Compact TRACE',blue],['EXAMM6','EXAMM - 6',amber],['EXAMM7','EXAMM - 7',teal]]
    assert.equal(rows.length, 9)
    assert.equal(frames.length, 9*220)
    const scores = models.map(([id, label, color], k) => {
        const trials = strokes.map((stroke, j) => {
            const r = rows.find(x => x.model === id && x.path === stroke)
            assert.ok(r && +r.frames === 220 && +r.grains === 1850398 && +r.order === (k-j+3)%3)
            const sample = frames.filter(x => x.model === id && x.path === stroke)
            assert.equal(sample.length, +r.frames)
            near(mean(sample.map(x => +x.gpu_ms)), +r.mean_gpu_ms)
            assert.ok(r.dig_over_50pct && Number.isSafeInteger(+r.dig_over_50pct) &&
                +r.dig_over_50pct >= 0 && +r.dig_over_50pct <= +r.dig_pairs)
            return r
        })
        return {label, color, time:mean(trials.map(r => +r.mean_gpu_ms)),
                severe:trials.map(r => +r.dig_over_50pct)}
    })
    const title = 'GPU frame time and grain compression'
    heading(title, device+'   ·   '+number(+rows[0].grains)+' grains   ·   '+rows[0].frames+
        ' frames per run   ·   One run per solver and stroke')
    text(30,130,'Solver',17,700)
    text(201,130,'Mean GPU time per frame (ms)',17,700)
    text(774,130,'Severe overlaps at frame 74',17,700,ink,'middle')
    const columns = [679,793,923]
    ;['Straight','Tilt','Arc'].forEach((name, i) => text(columns[i],156,name,15,700,muted,'end'))
    const width = 300
    const max = Math.ceil(Math.max(...scores.map(s => s.time))/10)*10
    grid(201,width,165,302,Array.from({length:6}, (_, i) => max*i/5))
    ruleLine(596,115,596,323)
    scores.forEach(({label,color,time,severe}, i) => {
        const y = 183 + 50*i
        text(30,y+6,label,18,700)
        const w = width*time/max
        bar(201,y,w,color)
        text(212+w,y+6,time.toFixed(2),18,700)
        severe.forEach((v, j) => text(columns[j],y+6,number(v),18,700,ink,'end'))
    })
    const delta = (scores[2].time / scores[0].time - 1)*100
    footer(342,
        'EXAMM - 7 used '+Math.abs(delta).toFixed(1)+'% '+(delta >= 0 ? 'more' : 'less')+
            ' GPU time than Compact TRACE across the three strokes.',
        'Severe pairs overlap by more than half their summed radii. Timings exclude rendering. No repeat trials.')
    save('GPU',title,'Solver times on '+device+' and severe pair counts for straight, tilt and arc. '+
        scores.map(s => s.label+' averaged '+s.time.toFixed(2)+' ms with '+s.severe.join(', ')+' pairs.').join(' '),425)
    return scores
}

function sand() {
    const graph = json('Sand/Graph.json'), uniform = json('Sand/Uniform.json')
    assert.equal(graph.source, uniform.source)
    const panels = ['Sand','Sand-3D'].map((dataset, i) => {
        const run = file => file.comparisons.find(c => c.dataset === dataset && c.protocol === '300 autoregressive')
        const a = run(graph), b = run(uniform)
        assert.equal(a.test_sha256, b.test_sha256)
        assert.equal(a.trajectories, b.trajectories)
        assert.equal(a.trajectories, [30,100][i])
        const {measured, published, goal_30pct_lower_rollout_rmse:goal} = a.metrics.roll_avg
        const control = b.metrics.roll_avg.measured
        assert.equal(b.metrics.roll_avg.published, published)
        near(published*.70,goal.threshold_from_printed_mean)
        for (const [model, expected] of [['Graph',measured],['Uniform',control]]) {
            const rows = csv('Sand/'+model+'-'+(i+2)+'/trajectories.csv')
            assert.equal(rows.length, a.trajectories)
            near(mean(rows.map(r => +r.roll_avg)), expected)
        }
        return {label:(i+2)+'D Sand', n:a.trajectories, reduction:100*(1-measured/control),
            values:[control,measured,published,goal.threshold_from_printed_mean]}
    })
    const title = 'Position error on the Sand test sets'
    heading(title,'EXAMM - 7   ·   300 predicted steps per scene   ·   Mean rollout RMSE in dataset units   ·   Lower is better')
    const names = ['Uniform weights','Learned graph','Published TRACE','30% goal']
    const colors = [amber,teal,blue,ink]
    text(30,130,'Model or target',17,700)
    names.forEach((name,i) => text(30,173+46*i,name,17,700))
    const width = 246
    const max = Math.ceil(Math.max(...panels.flatMap(p => p.values))*5)/5
    panels.forEach(({label,n,values}, i) => {
        const x = 208 + i*373
        text(x,130,label+'   ·   '+n+' scenes',18,700)
        grid(x,width,147,330,Array.from({length:5}, (_,j) => (max*j/4).toFixed(2)))
        values.forEach((v,j) => {
            const y = 167+46*j, w = v*width/max
            bar(x,y,w,colors[j],j===3)
            text(x+w+10,y+6,v.toFixed(5),17,700)
        })
    })
    const [a,b] = panels
    assert.ok(a.reduction>0 && b.reduction>0)
    footer(369,
        'Learned weights reduced error by '+a.reduction.toFixed(2)+'% in 2D and '+b.reduction.toFixed(2)+'% in 3D versus uniform weights.',
        'The goal is 30% below the rounded TRACE means in Tables A.3 and A.4. Both local models ran on CPU.')
    save('Sand',title,'Mean rollout position RMSE. Lower is better. '+
        panels.map(p => p.label+' with '+p.n+' scenes. '+p.values.map((v,i)=>names[i]+' '+v.toFixed(5)).join(', ')+'.').join(' '),452)
    return panels
}

console.log('GPU.svg',gpu())
console.log('Sand.svg',sand())
