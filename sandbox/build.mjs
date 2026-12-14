import {buildCampuses} from './campus_build.mjs';
import { build } from 'esbuild';
import { gzipSync } from 'node:zlib';
import { readFileSync, writeFileSync, mkdirSync, copyFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';
import { createHash } from 'node:crypto';
process.chdir(dirname(fileURLToPath(import.meta.url)));
const root = '..';
const output = resolve(root, '.tmp/sandbox-public');
const read = (f) => readFileSync(root + '/' + f);
const str = (f) => readFileSync(f, 'utf8');
const model = read('realtime/Bentonville.glb');
if (
  createHash('sha256').update(model).digest('hex') !==
  JSON.parse(read('reports/realtime.json')).readback.sha256
)
  throw Error('Check the GLB and its readback report');
const parts = [];
for (let i = 0; i < model.length; i += 6 * 1024 * 1024)
  parts.push(gzipSync(model.subarray(i, i + 6 * 1024 * 1024), { level: 5 }));
const fonts = ['@fontsource-variable/manrope', '@fontsource/ibm-plex-mono'];
const licenses = ['three','@dimforge/rapier3d-compat', ...fonts].map((x) => str('node_modules/' + x + '/LICENSE')).join('\n');
const rooms=JSON.parse(read('reports/interior_layouts.json'));
const use=JSON.parse(read('reports/interior_uses.json'));
if(use.kinds.length!==17412 || rooms.layout.length!==17412 || rooms.layout.some(a=>!a.length))
  throw Error('Incomplete room allocation');
const volume6=JSON.parse(read('reports/volume6.json'));
if (volume6.buildings.length!==19367 || volume6.buildings.some((a,i)=>a.id!==i+1))
  throw Error('Incomplete Pass 6 registry');
const config = {
  volume6,
  trim6:JSON.parse(read('reports/trim6.json')),
  treecuts6:JSON.parse(read('reports/treecuts6.json')),
  parked:JSON.parse(read('reports/streetscape.json')).vehicles_local_e_n_deg_paint,
  traffic:JSON.parse(read('reports/traffic.json')),
  ridge:read('reports/ridge.bin').toString('base64'),
  verges:read('reports/verges.bin').toString('base64'),
  finishes:Object.fromEntries(readdirSync('../realtime/finishes').filter(x=>x.endsWith('.jpg')).sort()
    .map(x=>[x.slice(0,-4),read('realtime/finishes/'+x).toString('base64')])),

  creeks:read('realtime/Creeks.glb').toString('base64'),
  interiors:{layout:rooms.layout},
  use:{names:use.names,kinds:use.kinds,heroes:use.heroes},
  survey: JSON.parse(read('reports/ground_visits.json')).sites,
  plat: JSON.parse(read('reports/clarendon_roads.json')).overlay,
  changes: JSON.parse(read('reports/changes.json')),
  sites: JSON.parse(read('reports/cameras.json')),
  tours: JSON.parse(read('reports/tours.json')),
  lights: JSON.parse(read('reports/streetscape.json')).lights,
  drive: JSON.parse(read('reports/drive.json')),
  habitat: read('reports/habitat.bin').toString('base64'),
  credit: read('CREDITS.md').toString() + '\n' + read('SOURCES.md').toString() + '\n' + licenses,
  prefix: 'city-' + createHash('sha256').update(model).digest('hex').slice(0, 12) + '-',
  size: model.length,
  parts: parts.length,
};
const result = await build({
  absWorkingDir: process.cwd(),
  entryPoints: ['viewer.js'],
  bundle: true,
  minify: true,
  target: 'es2020',
  format: 'iife',
  write: false,
  legalComments: 'inline',
});
const page = str('index.html')
  .replace('{{poster}}', read('gallery/clarendon.jpg').toString('base64'))
  .replace(
    '{{font}}',
    readFileSync('node_modules/' + fonts[0] + '/files/manrope-latin-wght-normal.woff2').toString(
      'base64',
    ),
  )
  .replace(
    '{{mono}}',
    readFileSync('node_modules/' + fonts[1] + '/files/ibm-plex-mono-latin-500-normal.woff2').toString(
      'base64',
    ),
  );
function render(data) {
  const code =
    'window.explorer=' + JSON.stringify({ ...config, ...data }) + ';' + result.outputFiles[0].text;
  return page.replace(
    '<!--BUNDLE-->',
    () => '<script>' + code.replace(/<\/script/gi, '<\\/script') + '</script>',
  );
}
mkdirSync(output + '/tiles', { recursive: true });
for (const file of readdirSync(root + '/master/tiles'))
  if (/^\d+_\d+\.jpg$/.test(file))
    copyFileSync(root + '/master/tiles/' + file, output + '/tiles/' + file);
const {campuses,bundles}=buildCampuses(read,output);
config.campuses=campuses;
parts.forEach((chunk, i) => writeFileSync(output + '/' + config.prefix + i + '.bin', chunk));
writeFileSync(output + '/index.html', render({}));
if (process.argv.includes('--offline')) {
  mkdirSync(root + '/packages', { recursive: true });
  const hd = {};
  for (const tile of ['391168_4025344','389120_4019200','390144_4019200','389120_4021248','390144_4021248','391168_4026368','392192_4026368','392192_4023296'])
    hd[tile] = read('master/tiles/' + tile + '.jpg').toString('base64');
  writeFileSync(
    root + '/packages/BentonvilleWalk.html',
    render({ campusData:bundles, blobs: parts.map((p) => p.toString('base64')), tiles: hd }),
  );
}
console.log('Ready in ' + output);
