'use strict';
const { contextBridge, ipcRenderer, webUtils } = require('electron');

contextBridge.exposeInMainWorld('api', {
  initialFile: () => ipcRenderer.invoke('initial-file'),
  openDialog: () => ipcRenderer.invoke('open-dialog'),
  pickVideo: (folder) => ipcRenderer.invoke('pick-video', folder),
  loadPath: (p) => ipcRenderer.invoke('load-path', p),
  recent: () => ipcRenderer.invoke('recent'),
  saveSpiel: (args) => ipcRenderer.invoke('save-spiel', args),
  savePng: (args) => ipcRenderer.invoke('save-png', args),
  showInFolder: (p) => ipcRenderer.invoke('show-in-folder', p),
  setDirty: (v) => ipcRenderer.invoke('set-dirty', v),
  closeNow: () => ipcRenderer.invoke('close-now'),
  toggleFullscreen: () => ipcRenderer.invoke('toggle-fullscreen'),
  setFullscreen: (v) => ipcRenderer.invoke('set-fullscreen', v),
  version: () => ipcRenderer.invoke('app-version'),
  loadSettings: () => ipcRenderer.invoke('load-settings'),
  saveSettings: (s) => ipcRenderer.invoke('save-settings', s),
  pathForFile: (file) => { try { return webUtils.getPathForFile(file); } catch { return file && file.path; } },
  onOpenPath: (cb) => ipcRenderer.on('open-path', (_e, p) => cb(p)),
  onSaveAndClose: (cb) => ipcRenderer.on('save-and-close', () => cb()),
  onFullscreen: (cb) => ipcRenderer.on('fullscreen', (_e, v) => cb(v)),
  onUnpackProgress: (cb) => ipcRenderer.on('unpack-progress', (_e, v) => cb(v)),
  consentGet: () => ipcRenderer.invoke('consent-get'),
  consentSet: (id, e) => ipcRenderer.invoke('consent-set', id, e),
  consentUser: () => ipcRenderer.invoke('consent-user'),
  updateState: () => ipcRenderer.invoke('update-state'),
  updateCheck: () => ipcRenderer.invoke('update-check'),
  updateInstall: (playing) => ipcRenderer.invoke('update-install', playing),
  onUpdate: (cb) => ipcRenderer.on('update-info', (_e, v) => cb(v))
});
