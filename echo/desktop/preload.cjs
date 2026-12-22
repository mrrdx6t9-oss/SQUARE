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


// Native AI conversation, scoped to one consented local session.
contextBridge.exposeInMainWorld('squareBrain', {
  status: () => ipcRenderer.invoke('brain-status'),
  start: () => ipcRenderer.invoke('brain-start'),
  ask: (id, request) => ipcRenderer.invoke('brain-ask', id, request),
  end: id => ipcRenderer.invoke('brain-end', id),
  onReset: cb => subscribe('brain-reset', cb)
});

// Only a mood label or no-cue/cancel status crosses from the local camera wake.
contextBridge.exposeInMainWorld('squareEyes', {
  check: () => ipcRenderer.invoke('eyes-check'),
  sample: () => ipcRenderer.invoke('eyes-sample'),
  cancel: id => ipcRenderer.invoke('eyes-cancel',id),
  onState: cb => subscribe('eyes-state',cb)
});

// Native picker and an isolated PDF session. No renderer-supplied paths or bytes.
contextBridge.exposeInMainWorld('squarePDF', {
  status: () => ipcRenderer.invoke('pdf-status'),
  open: () => ipcRenderer.invoke('pdf-open'),
  ask: (id, request) => ipcRenderer.invoke('pdf-ask', id, request),
  end: id => ipcRenderer.invoke('pdf-end', id),
  onReset: cb => subscribe('pdf-reset',cb)
});
