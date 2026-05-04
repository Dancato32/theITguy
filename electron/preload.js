const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('taskpilot', {
  // Window controls
  hideWindow: () => ipcRenderer.send('hide-window'),
  showWindow: () => ipcRenderer.send('show-window'),
  toggleWindow: () => ipcRenderer.send('toggle-window'),
  getBackendPort: () => ipcRenderer.invoke('get-backend-port'),

  // Tray status
  updateTrayStatus: (status) => ipcRenderer.send('update-tray-status', status),

  // Events from main
  onRunScan: (cb) => ipcRenderer.on('run-scan', cb),
  onActivateReactiveMode: (cb) => ipcRenderer.on('activate-reactive-mode', cb),

  // Remove listeners
  removeAllListeners: (channel) => ipcRenderer.removeAllListeners(channel),
})
