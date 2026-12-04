// Runs before `npm run dev`: if One Door is already running (for example in another terminal),
// say so plainly instead of letting Vite and uvicorn fail with port/lock errors.
const checks = [
  ['API', 'http://127.0.0.1:8000/api/health'],
  ['web app', 'http://localhost:5173/'],
]

const running = []
for (const [name, url] of checks) {
  try {
    const res = await fetch(url, { signal: AbortSignal.timeout(1500) })
    if (res.ok) running.push(name)
  } catch {
    /* not running: good */
  }
}

if (running.length) {
  console.error(
    `\nOne Door is already running (${running.join(' and ')} answered), probably in another terminal.\n` +
      '  - To use it, just open http://localhost:5173\n' +
      '  - To restart it, stop the other one first (Ctrl+C in that terminal), then run npm run dev again.\n',
  )
  process.exit(1)
}
