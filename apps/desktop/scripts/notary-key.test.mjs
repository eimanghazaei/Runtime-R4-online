import assert from 'node:assert/strict'
import { existsSync, readFileSync, statSync } from 'node:fs'
import { dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { test } from 'vitest'
import { run, withNotaryKey } from './notary-key.mjs'

const synthetic = 'BEGIN PRIVATE KEY\ntest fixture only\nEND PRIVATE KEY'

test('parallel submissions use private, distinct files and clean up even on failure', async () => {
  const paths = []
  const results = await Promise.allSettled([true, false].map(fail =>
    withNotaryKey(synthetic, async key => {
      paths.push(key)
      await Promise.resolve()
      assert.equal(readFileSync(key, 'utf8'), synthetic)
      if (process.platform !== 'win32') {
        assert.equal(statSync(key).mode & 0o077, 0)
        assert.equal(statSync(dirname(key)).mode & 0o077, 0)
      }
      if (fail) throw new Error('test submission failed')
    })
  ))
  assert.equal(results[0].reason.message, 'test submission failed')
  assert.equal(results[1].status, 'fulfilled')
  assert.equal(new Set(paths).size, 2)
  for (const key of paths) assert.equal(existsSync(dirname(key)), false)
})

test('an existing file is borrowed and never deleted', async () => {
  const fixture = fileURLToPath(import.meta.url)
  await withNotaryKey(fixture, key => assert.equal(key, fixture))
  assert.ok(existsSync(fixture))
})

test('command failures do not expose arguments or child output', async () => {
  await assert.rejects(run(process.execPath, ['--invalid-synthetic-notary-argument']), error =>
    error.message.includes('failed') && !error.message.includes('synthetic-notary-argument')
  )
})
