// Runs the project's virtualenv Python (Windows or Unix), falling back to `python`.
import { spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'

const candidates = ['.venv/Scripts/python.exe', '.venv/bin/python']
const py = candidates.find((p) => existsSync(p)) ?? 'python'
const r = spawnSync(py, process.argv.slice(2), { stdio: 'inherit' })
process.exit(r.status ?? 1)
