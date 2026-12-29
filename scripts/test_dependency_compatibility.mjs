// Exercise the consumers of major-version security overrides without network access.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { mkdtemp, mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createReadStream } from 'node:fs';
import test from 'node:test';

const root = createRequire(import.meta.url);
const docs = createRequire(new URL('../website/package.json', import.meta.url));
const photon = createRequire(new URL('../plugins/platforms/photon/sidecar/package.json', import.meta.url));

for (const [name, load] of [
  ['documentation', docs],
  ['search index', createRequire(docs.resolve('@easyops-cn/docusaurus-search-local'))],
  ['Photon', photon],
]) {
  test(name + ' can parse, select and serialize HTML', () => {
    const $ = load('cheerio').load('<main><p>A &amp; B</p><p>C</p></main>');
    assert.equal($('main > p:first-child').text(), 'A & B');
    assert.equal($('p').last().prev().html(), 'A &amp; B');
  });
}

test('SVG style selectors still work', () => {
  const { optimize } = root('svgo');
  const svg = '<svg><style>.a{fill:red}</style><circle class="a" r="2"/></svg>';
  assert.match(optimize(svg).data, /style="fill:red"/);
});

test('desktop builder and node-gyp can extract streamed tar archives', async (t) => {
  const cwd = await mkdtemp(join(tmpdir(), 'youtab-tar-'));
  t.after(() => rm(cwd, { force: true, recursive: true }));
  await mkdir(join(cwd, 'headers'));
  await writeFile(join(cwd, 'headers', 'node.h'), 'sample');
  const builderTar = createRequire(root.resolve('app-builder-lib'))('tar');
  const file = join(cwd, 'headers.tar');
  await builderTar.create({ cwd: join(cwd, 'headers'), file, portable: true, prefix: 'node' }, ['.']);
  for (const consumer of ['app-builder-lib', 'node-gyp']) {
    const tar = createRequire(root.resolve(consumer))('tar');
    const dest = join(cwd, consumer);
    await mkdir(dest);
    const source = consumer === 'node-gyp' ? { input: createReadStream(file) } : { file };
    await tar.extract({ cwd: dest, strip: 1, ...source });
    assert.equal(await readFile(join(dest, 'node.h'), 'utf8'), 'sample');
  }
});
