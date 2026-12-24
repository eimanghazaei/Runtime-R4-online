import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const manifest = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8'));
const lock = JSON.parse(readFileSync(join(root, 'package-lock.json'), 'utf8'));
const expectedDocusaurus = manifest.dependencies['@docusaurus/core'];
const exactOverrides = new Map(
  Object.entries(manifest.overrides).filter(([, version]) => /^\d+\.\d+\.\d+$/.test(version)),
);
const errors = [];

for (const [path, entry] of Object.entries(lock.packages)) {
  const packageName = path.match(/(?:^|\/)node_modules\/(@docusaurus\/[^/]+|[^/]+)$/)?.[1];
  if (!packageName) continue;
  if (packageName.startsWith('@docusaurus/') && entry.version !== expectedDocusaurus) {
    errors.push(`${path}: Docusaurus ${entry.version} differs from ${expectedDocusaurus}`);
  }
  if (exactOverrides.has(packageName) && entry.version !== exactOverrides.get(packageName)) {
    errors.push(`${path}: ${entry.version} differs from override ${exactOverrides.get(packageName)}`);
  }
}

if (errors.length) {
  console.error(errors.join('\n'));
  process.exitCode = 1;
} else {
  console.log('Website dependency lock graph is consistent');
}
