const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('desk', {
  onWake: cb => ipcRenderer.on('wake', () => cb()),
  onSleep: cb => ipcRenderer.on('sleep', () => cb()),
  hide: () => ipcRenderer.send('hide')
})