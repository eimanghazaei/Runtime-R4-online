// Cheerio 1 and css-select 4/5 still consume the type guards that domutils 4
// stopped re-exporting. Keep the patched traversal code and restore only the
// public predicates from its own domhandler. Also used by the docs install.
import { readFileSync, appendFileSync } from 'node:fs';
import { resolve } from 'node:path';

const root = resolve('node_modules/domutils');
const { version } = JSON.parse(readFileSync(resolve(root, 'package.json'), 'utf8'));
if (version !== '4.1.2') throw new Error('Review Cheerio compatibility for domutils ' + version);
const entry = resolve(root, 'dist/index.js');
const guards = 'export { isTag, isCDATA, isText, isComment, isDocument, hasChildren } from "domhandler";';
if (!readFileSync(entry, 'utf8').includes(guards)) {
  appendFileSync(entry, '\n' + guards + '\n');
}
