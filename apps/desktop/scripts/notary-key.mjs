import { execFile } from 'node:child_process'
import { existsSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

export async function withNotaryKey(rawValue, submit) {
  const value = String(rawValue || '').trim()
  if (value && existsSync(value)) return submit(value)
  if (!value.includes('BEGIN PRIVATE KEY') || !value.includes('END PRIVATE KEY')) {
    throw new Error('APPLE_API_KEY must be a file path or inline .p8 key content')
  }

  const directory = mkdtempSync(join(tmpdir(), 'youtab-notary-'))
  try {
    const key = join(directory, 'key.p8')
    writeFileSync(key, value, { flag: 'wx', mode: 0o600 })
    return await submit(key)
  } finally {
    rmSync(directory, { recursive: true, force: true })
  }
}

export function run(command, args) {
  return new Promise((resolve, reject) => {
    execFile(command, args, (error) => {
      // execFile errors and tool output can echo credential arguments.
      if (error) reject(new Error(`${command} failed (${error.code ?? 'unknown status'})`))
      else resolve()
    })
  })
}
