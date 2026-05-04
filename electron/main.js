const { app, BrowserWindow, Tray, Menu, globalShortcut, ipcMain, nativeImage, shell } = require('electron')
const path = require('path')
const { spawn } = require('child_process')
const fs = require('fs')

let mainWindow = null
let tray = null
let pythonProcess = null
let isWindowVisible = false

const BACKEND_PORT = 8765
const isDev = process.env.NODE_ENV === 'development' || !app.isPackaged

// ─── Python backend startup ────────────────────────────────────────────────
function startPythonBackend() {
  const backendDir = isDev
    ? path.join(__dirname, '..', 'backend')
    : path.join(process.resourcesPath, 'backend')

  const pythonCmd = process.platform === 'win32' ? 'python' : 'python3'
  const scriptPath = path.join(backendDir, 'main.py')

  console.log('[theITguy] Starting Python backend:', scriptPath)

  pythonProcess = spawn(pythonCmd, [scriptPath], {
    cwd: backendDir,
    env: { ...process.env },
    stdio: ['pipe', 'pipe', 'pipe'],
  })

  pythonProcess.stdout.on('data', (data) => {
    console.log('[theITguy:py]', data.toString().trim())
  })

  pythonProcess.stderr.on('data', (data) => {
    console.error('[Python ERR]', data.toString().trim())
  })

  pythonProcess.on('exit', (code) => {
    console.log('[theITguy] Python process exited with code', code)
  })
}

// ─── Window creation ──────────────────────────────────────────────────────
function createWindow() {
  const { screen } = require('electron')
  const primaryDisplay = screen.getPrimaryDisplay()
  const { width, height } = primaryDisplay.workAreaSize

  mainWindow = new BrowserWindow({
    width: 420,
    height: 680,
    x: width - 440,
    y: height - 720,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    skipTaskbar: true,
    resizable: false,
    show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  })

  const startURL = isDev
    ? 'http://localhost:5173'
    : `file://${path.join(__dirname, '..', 'renderer', 'dist', 'index.html')}`

  mainWindow.loadURL(startURL)

  mainWindow.on('blur', () => {
    // Keep visible if user is interacting
  })

  mainWindow.on('closed', () => {
    mainWindow = null
  })

  if (isDev) {
    mainWindow.webContents.openDevTools({ mode: 'detach' })
  }
}

// ─── Tray setup ───────────────────────────────────────────────────────────
function createTray() {
  // Use a simple colored icon - create programmatically
  const iconSize = 16
  let trayIconPath = path.join(__dirname, '..', 'assets', 'tray-icon.png')

  // Fallback: create a simple icon if assets don't exist
  if (!fs.existsSync(trayIconPath)) {
    trayIconPath = path.join(__dirname, '..', 'assets', 'tray-icon.png')
  }

  try {
    tray = new Tray(trayIconPath)
  } catch (e) {
    // Create a 1x1 transparent icon as absolute fallback
    const img = nativeImage.createEmpty()
    tray = new Tray(img)
  }

  const contextMenu = Menu.buildFromTemplate([
    {
      label: '🤖 theITguy',
      enabled: false,
    },
    { type: 'separator' },
    {
      label: 'Show Dashboard',
      click: () => toggleWindow(),
    },
    {
      label: 'Run Full Scan',
      click: () => {
        showWindow()
        mainWindow?.webContents.send('run-scan')
      },
    },
    { type: 'separator' },
    {
      label: 'Quit Task Pilot',
      click: () => {
        app.isQuiting = true
        app.quit()
      },
    },
  ])

  tray.setToolTip('theITguy — AI Computer Doctor')
  tray.setContextMenu(contextMenu)

  tray.on('click', () => toggleWindow())
  tray.on('double-click', () => toggleWindow())
}

function showWindow() {
  if (!mainWindow) createWindow()
  mainWindow.show()
  mainWindow.focus()
  isWindowVisible = true
}

function hideWindow() {
  if (mainWindow) {
    mainWindow.hide()
    isWindowVisible = false
  }
}

function toggleWindow() {
  if (isWindowVisible) {
    hideWindow()
  } else {
    showWindow()
  }
}

// ─── App lifecycle ────────────────────────────────────────────────────────
app.whenReady().then(() => {
  // Start Python backend first
  startPythonBackend()

  // Wait briefly for backend to initialize
  setTimeout(() => {
    createWindow()
    createTray()

    // Global hotkey: Ctrl+Shift+Space — reactive mode
    globalShortcut.register('CommandOrControl+Shift+Space', () => {
      if (isWindowVisible) {
        hideWindow()
      } else {
        showWindow()
        mainWindow?.webContents.send('activate-reactive-mode')
      }
    })
  }, 2000)
})

app.on('window-all-closed', (e) => {
  e.preventDefault() // Keep running in tray
})

app.on('before-quit', () => {
  if (pythonProcess) {
    pythonProcess.kill()
  }
  globalShortcut.unregisterAll()
})

app.on('activate', () => {
  showWindow()
})

// ─── IPC handlers ─────────────────────────────────────────────────────────
ipcMain.on('hide-window', () => hideWindow())
ipcMain.on('show-window', () => showWindow())
ipcMain.on('toggle-window', () => toggleWindow())

ipcMain.handle('get-backend-port', () => BACKEND_PORT)

ipcMain.on('update-tray-status', (event, status) => {
  // status: 'healthy' | 'warning' | 'critical'
  if (tray) {
    const tooltips = {
      healthy: 'theITguy — Your computer is healthy ✓',
      warning: 'theITguy — Monitoring an issue ⚠',
      critical: 'theITguy — Action needed! ✗',
    }
    tray.setToolTip(tooltips[status] || 'Task Pilot')
  }
})
