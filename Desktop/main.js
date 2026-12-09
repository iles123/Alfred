const { app, BrowserWindow, Tray, Menu, globalShortcut, screen, session, ipcMain, nativeImage } = require('electron')
const path = require('path')
const http = require('http')
const fs = require('fs')

const DEV = process.argv.includes('--dev')
const WIN = { width: 380, height: 420, top: 16 }        // overlay size + gap from the top edge
let win, tray

// tiny .env loader (no dependency): reads Desktop/.env into process.env
function loadEnv() {
  const file = path.join(__dirname, '.env')
  if (!fs.existsSync(file)) return
  for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const m = line.match(/^\s*([\w.]+)\s*=\s*(.*)\s*$/)
    if (m && !(m[1] in process.env)) process.env[m[1]] = m[2].replace(/^['"]|['"]$/g, '')
  }
}
loadEnv()

const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css',
  '.json': 'application/json', '.png': 'image/png', '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon', '.woff2': 'font/woff2', '.txt': 'text/plain' }

// serves the built web app from the "app" folder on a private local port
function serveApp(cb) {
  const root = path.join(__dirname, 'app')
  const server = http.createServer((req, res) => {
    let p = decodeURIComponent(req.url.split('?')[0])
    if (p.endsWith('/')) p += 'index.html'
    const file = path.join(root, p)
    if (!file.startsWith(root) || !fs.existsSync(file)) { res.writeHead(404); return res.end() }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' })
    fs.createReadStream(file).pipe(res)
  })
  server.listen(0, '127.0.0.1', () => cb(server.address().port))
}

function createWindow() {
  const { x, y, width } = screen.getPrimaryDisplay().workArea
  win = new BrowserWindow({
    width: WIN.width, height: WIN.height,
    x: Math.round(x + (width - WIN.width) / 2), y: y + WIN.top,  // top-centre of the screen
    frame: false, transparent: true, alwaysOnTop: true, skipTaskbar: true,
    resizable: false, hasShadow: false, show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      autoplayPolicy: 'no-user-gesture-required'
    }
  })
  win.setAlwaysOnTop(true, 'screen-saver')
  win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true })
  if (DEV) win.loadURL('http://localhost:3000')
  else serveApp(port => win.loadURL('http://127.0.0.1:' + port))
}

// keep him centred at the top even if the display layout changes
function placeWindow() {
  const { x, y, width } = screen.getPrimaryDisplay().workArea
  const [w] = win.getSize()
  win.setPosition(Math.round(x + (width - w) / 2), y + WIN.top)
}

function activate() {
  placeWindow()
  win.show()
  win.focus()
  win.webContents.send('wake')
}

function hideWindow() {
  if (!win) return
  win.webContents.send('sleep')
  win.hide()
}

function toggle() {
  if (win && win.isVisible()) hideWindow()
  else activate()
}

app.whenReady().then(() => {
  session.defaultSession.setPermissionRequestHandler((wc, p, cb) => cb(p === 'media'))
  session.defaultSession.setPermissionCheckHandler((wc, p) => p === 'media')
  if (process.platform === 'darwin') app.dock.hide()

  createWindow()

  tray = new Tray(nativeImage.createFromPath(path.join(__dirname, 'icon.png')).resize({ width: 18, height: 18 }))
  tray.setToolTip('Alfred')
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: 'Wake Alfred', click: activate },
    { label: 'Hide Alfred', click: hideWindow },
    { label: 'Quit', click: () => app.quit() }
  ]))

  globalShortcut.register('Control+Alt+A', toggle)                  // hotkey toggles show/hide
  app.setLoginItemSettings({ openAtLogin: !DEV && app.isPackaged })  // start with the computer (packaged builds)
  ipcMain.on('hide', hideWindow)
  screen.on('display-metrics-changed', placeWindow)                 // stay at top-centre

  startWakeword()                                                   // optional "Hello Alfred"
})

// turn the wake word on only when it's actually configured
function startWakeword() {
  const key = process.env.PICOVOICE_KEY
  const ppn = path.join(__dirname, 'hello-alfred.ppn')
  if (!key || !fs.existsSync(ppn)) return
  Promise.resolve(require('./wakeword').start(activate))
    .catch(e => console.error('Wake word disabled:', e.message))
}

app.on('window-all-closed', e => e.preventDefault())                // stay alive in the tray
app.on('will-quit', () => globalShortcut.unregisterAll())