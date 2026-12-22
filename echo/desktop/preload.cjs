const {contextBridge, ipcRenderer} = require('electron');
const subscribe = (channel, callback) => {
  if (typeof callback !== 'function') return;
  const listener = (_event, data) => callback(data);
  ipcRenderer.on(channel, listener);
  return () => ipcRenderer.removeListener(channel, listener);
};
contextBridge.exposeInMainWorld('squareHost', {
  status: () => ipcRenderer.invoke('host-status'),
  configure: data => ipcRenderer.invoke('host-configure', data),
  test: () => ipcRenderer.invoke('host-test'),
  onStatus: cb => subscribe('host-status-update', cb)
});
contextBridge.exposeInMainWorld('squareDesktop', {
  connect: cb => { subscribe('echo-event', cb); ipcRenderer.send('echo-ready'); },
  dismiss: id => ipcRenderer.send('echo-dismiss', id),
  result: (id, scores, reason) => ipcRenderer.send('echo-result', id, scores, reason),
  drag: (id, kind, x, y) => ipcRenderer.send('echo-drag', id, kind, x, y),
  pin: (id, value) => ipcRenderer.send('echo-pin', id, value)
});

// Explicit, bounded workspace operations. Native host verifies the sender.
contextBridge.exposeInMainWorld('squareWorkspace', {
  status: () => ipcRenderer.invoke('legacy-status'),
  select: () => ipcRenderer.invoke('legacy-select'),
  run: request => ipcRenderer.invoke('legacy-run', request),
  cancel: () => ipcRenderer.invoke('legacy-cancel'),
  openPrivate: () => ipcRenderer.invoke('legacy-private')
});

// Ears: local one-utterance transcription; no audio or automatic commands.
contextBridge.exposeInMainWorld('squareEars', {
  status: () => ipcRenderer.invoke('ears-status'),
  start: () => ipcRenderer.invoke('ears-start'),
  cancel: () => ipcRenderer.invoke('ears-cancel'),
  onState: cb => subscribe('ears-state', cb)
});
