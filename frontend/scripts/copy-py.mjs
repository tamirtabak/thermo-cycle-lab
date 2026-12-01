// Copy the Python solver into public/py so the browser can run it in Pyodide.
import { cpSync, mkdirSync, readdirSync, statSync, writeFileSync, rmSync } from 'node:fs'
import { join, relative } from 'node:path'

const src = new URL('../../backend/thermo', import.meta.url).pathname
const dst = new URL('../public/py/thermo', import.meta.url).pathname
rmSync(dst, { recursive: true, force: true })
mkdirSync(dst, { recursive: true })
const files = []
const walk = (d) => {
  for (const f of readdirSync(d)) {
    const p = join(d, f)
    if (statSync(p).isDirectory()) { if (f !== '__pycache__') walk(p) }
    else if (f.endsWith('.py')) files.push(relative(src, p))
  }
}
walk(src)
for (const f of files) cpSync(join(src, f), join(dst, f), { recursive: true })
writeFileSync(join(dst, '..', 'manifest.json'), JSON.stringify(files.map((f) => 'thermo/' + f)))
console.log(`copied ${files.length} solver files`)
