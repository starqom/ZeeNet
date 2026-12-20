/** Check pnpm v9 lock entries against npm metadata without installing code. */
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { setTimeout as delay } from 'node:timers/promises'

const lock = readFileSync(process.argv[2] ?? 'web/pnpm-lock.yaml', 'utf8').replaceAll('\r\n', '\n')
if (!lock.startsWith("lockfileVersion: '9.0'") || /(?:git\+|tarball:|\blink:|\bfile:|@clerk\/|vite@7\.(?:1\.11|3\.7)\b|axios@1\.12\.2\b)/.test(lock))
  throw Error('Unsupported or blocked source in lock')
const section = lock.split('\npackages:\n')[1].split('\nsnapshots:\n')[0]
const entries = [...section.matchAll(/^  '?((?:@[\w.-]+\/)?[\w.-]+)@([\w.+-]+)'?:\n    resolution: \{integrity: (sha512-[A-Za-z0-9+/=]+)\}/gm)]
if (!entries.length || entries.length !== section.match(/^  \S/gm).length)
  throw Error('Unrecognized lock entry')
const hooks = []
let next = 0
async function worker() {
  while (next < entries.length) {
    const [, name, version, hash] = entries[next++]
    const url = 'https://registry.npmjs.org/' + name.replace('/', '%2f') + '/' + version
    let meta
    for (let attempt = 1; attempt <= 4; attempt++) {
      try {
        const res = await fetch(url, {redirect:'error', signal:AbortSignal.timeout(20000)})
        if (!res.ok) throw Error(name + ' HTTP ' + res.status)
        meta = await res.json()
        break
      } catch (error) {
        if (attempt === 4) throw error
        await delay(attempt * 1200)
      }
    }
    if (meta.name !== name || meta.version !== version || meta.dist?.integrity !== hash)
      throw Error('Unexpected package metadata: ' + name)
    for (const phase of ['preinstall','install','postinstall'])
      if (meta.scripts?.[phase]) hooks.push({name,version,phase,command:meta.scripts[phase]})
  }
}
await Promise.all(Array.from({length:6}, worker))
console.log(JSON.stringify({lock:createHash('sha256').update(lock).digest('hex'), checked:entries.length, hooks},null,2))
