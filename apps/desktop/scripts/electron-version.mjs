// npm, native rebuilds and electron-builder must target the same release.
export function electronVersion(pkg) {
  const pin = pkg.devDependencies?.electron
  if (typeof pin !== 'string' || !/^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$/.test(pin)) {
    throw new Error('Expected an exact Electron devDependency in apps/desktop/package.json')
  }
  if (pkg.build?.electronVersion !== undefined) {
    throw new Error('Remove build.electronVersion. The Electron devDependency controls packaging.')
  }
  return pin
}

export function electronBuilderArgs(pkg, dist, distVersion) {
  const pin = electronVersion(pkg)
  const args = [`-c.electronVersion=${pin}`]
  if (dist) {
    if (distVersion?.trim().replace(/^v/, '') !== pin) {
      throw new Error(`Electron dist reports ${distVersion}, expected ${pin}. Run npm ci before packaging.`)
    }
    args.push(`-c.electronDist=${dist}`)
  }
  return args
}
