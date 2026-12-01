import { useRef, useState } from 'react'
import { Modal } from './TableViewer.jsx'

// Saved projects live in this browser (localStorage). "Download file" and
// "Open file" move a project between browsers or computers as JSON.
const KEY = 'cyclelab.projects'
const AUTO = 'cyclelab.autosave'

const read = () => { try { return JSON.parse(localStorage.getItem(KEY) || '[]') } catch { return [] } }
const write = (list) => { try { localStorage.setItem(KEY, JSON.stringify(list)); return true } catch { return false } }

export function loadAutosave() {
  try { return JSON.parse(localStorage.getItem(AUTO) || 'null') } catch { return null }
}
export function autosave(snapshot) {
  try { localStorage.setItem(AUTO, JSON.stringify(snapshot)) } catch { /* private mode: skip */ }
}

const stamp = (t) => new Date(t).toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })

function download(project) {
  const blob = new Blob([JSON.stringify({ app: 'cycle-lab', version: 1, ...project }, null, 1)], { type: 'application/json' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = (project.name || 'cycle').replace(/[^\w\- ]+/g, '').trim().replace(/\s+/g, '-') + '.cycle.json'
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}

export function SaveDialog({ snapshot, defaultName, onSaved, onClose }) {
  const [name, setName] = useState(defaultName)
  const [msg, setMsg] = useState('')
  const project = () => ({ name: name.trim() || defaultName, savedAt: Date.now(), ...snapshot })
  const save = () => {
    const p = project()
    const list = read().filter((x) => x.name !== p.name)
    if (write([p, ...list])) { onSaved(p.name); onClose() } else setMsg('This browser blocked saving. Use "Download file" instead.')
  }
  return (
    <Modal title="Save project" onClose={onClose}>
      <label className="fld one">
        <span>Name</span>
        <input autoFocus value={name} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && save()} />
      </label>
      <p className="hint">Saves all five cycles with their diagrams and inputs. A project with the same name is replaced.</p>
      {msg && <div className="err">{msg}</div>}
      <div className="btns">
        <button className="btn pri" onClick={save}>Save in this browser</button>
        <button className="btn" onClick={() => download(project())}>Download file</button>
      </div>
    </Modal>
  )
}

export function OpenDialog({ onOpen, onClose }) {
  const [list, setList] = useState(read)
  const [msg, setMsg] = useState('')
  const file = useRef(null)
  const remove = (name) => { const l = list.filter((x) => x.name !== name); write(l); setList(l) }
  const fromFile = async (f) => {
    try {
      const p = JSON.parse(await f.text())
      if (!p.all || !p.cycle) throw new Error('not a Cycle Lab project')
      onOpen(p); onClose()
    } catch (e) { setMsg(`Could not open ${f.name}: ${e.message}.`) }
  }
  return (
    <Modal title="Open project" onClose={onClose}>
      {list.length ? (
        <table className="mt proj">
          <tbody>
            {list.map((p) => (
              <tr key={p.name}>
                <td><b>{p.name}</b><div className="hint">{p.cycle} · {stamp(p.savedAt)}</div></td>
                <td className="acts">
                  <button className="btn pri" onClick={() => { onOpen(p); onClose() }}>Open</button>
                  <button className="btn" onClick={() => download(p)} title="Download as a file">↓</button>
                  <button className="btn" onClick={() => remove(p.name)} title="Delete from this browser">✕</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : <p className="hint">No saved projects in this browser yet.</p>}
      {msg && <div className="err">{msg}</div>}
      <div className="btns">
        <button className="btn" onClick={() => file.current.click()}>Open file…</button>
        <input ref={file} type="file" accept=".json,application/json" hidden onChange={(e) => e.target.files[0] && fromFile(e.target.files[0])} />
      </div>
    </Modal>
  )
}
