(() => {
  'use strict';

  const ASPECTS = ['16:9', '9:16', '4:3', '1:1', '21:9'];
  const BASE_MIN_CUTOFF = 1.6;
  const BASE_BETA = 0.28;
  const BASE_DZ = 0.010;
  const clientId = 'web-' + Math.random().toString(36).slice(2, 10);

  const canvas = document.getElementById('viewfinder');
  const ctx = canvas.getContext('2d');
  const statusDot = document.getElementById('statusDot');
  const statusText = document.getElementById('statusText');
  const fpsBadge = document.getElementById('fpsBadge');
  const rotBadge = document.getElementById('rotBadge');
  const recTimer = document.getElementById('recTimer');
  const focusText = document.getElementById('focusText');
  const gateOverlay = document.getElementById('gateOverlay');
  const gateStatus = document.getElementById('gateStatus');
  const httpsNotice = document.getElementById('httpsNotice');
  const httpsJump = document.getElementById('httpsJump');
  const codeGate = document.getElementById('codeGate');
  const codeInput = document.getElementById('codeInput');
  const btnSubmitCode = document.getElementById('btnSubmitCode');
  const codeError = document.getElementById('codeError');
  const busyNotice = document.getElementById('busyNotice');
  const btnRetrySession = document.getElementById('btnRetrySession');
  const btnStartCine = document.getElementById('btnStartCine');
  const btnLevelQuick = document.getElementById('btnLevelQuick');
  const btnTrackLock = document.getElementById('btnTrackLock');
  const btnCruise = document.getElementById('btnCruise');
  const btnClutch = document.getElementById('btnClutch');
  const btnCleanHud = document.getElementById('btnCleanHud');
  const cleanRestoreBtn = document.getElementById('cleanRestoreBtn');
  const btnMenu = document.getElementById('btnMenu');
  const menuPanel = document.getElementById('menuPanel');
  const speedReadout = document.getElementById('speedReadout');
  const speedSlider = document.getElementById('speedSlider');
  const joySensSlider = document.getElementById('joySensSlider');
  const joySensReadout = document.getElementById('joySensReadout');
  const altSpeedSlider = document.getElementById('altSpeedSlider');
  const altSpeedReadout = document.getElementById('altSpeedReadout');
  const altSensSlider = document.getElementById('altSensSlider');
  const altSensReadout = document.getElementById('altSensReadout');
  const gyroSensSlider = document.getElementById('gyroSensSlider');
  const gyroSensReadout = document.getElementById('gyroSensReadout');
  const gyroSmoothSlider = document.getElementById('gyroSmoothSlider');
  const gyroSmoothReadout = document.getElementById('gyroSmoothReadout');
  const btnAspect = document.getElementById('btnAspect');
  const btnCamMove = document.getElementById('btnCamMove');
  const btnCamLook = document.getElementById('btnCamLook');
  const btnScanOverlay = document.getElementById('btnScanOverlay');
  const camMoveSensSlider = document.getElementById('camMoveSensSlider');
  const camMoveSensReadout = document.getElementById('camMoveSensReadout');
  const camDistSlider = document.getElementById('camDistSlider');
  const camDistReadout = document.getElementById('camDistReadout');
  const camPip = document.getElementById('camPip');
  const camVideo = document.getElementById('camVideo');
  const camPipCanvas = document.getElementById('camPipCanvas');
  const camPipCtx = camPipCanvas ? camPipCanvas.getContext('2d') : null;
  const camPipDir = document.getElementById('camPipDir');
  const camPipPts = document.getElementById('camPipPts');
  const btnCamPipClose = document.getElementById('btnCamPipClose');
  const hudToast = document.getElementById('hudToast');
  const smartNotif = document.getElementById('smartNotif');
  const smartNotifText = document.getElementById('smartNotifText');
  const btnSmartNotifAction = document.getElementById('btnSmartNotifAction');
  const btnSmartNotifClose = document.getElementById('btnSmartNotifClose');
  const btnGrid = document.getElementById('btnGrid');
  const btnLevel = document.getElementById('btnLevel');
  const btnRollToggle = document.getElementById('btnRollToggle');
  const btnAutoSync = document.getElementById('btnAutoSync');
  const btnHandheld = document.getElementById('btnHandheld');
  const btnNoOis = document.getElementById('btnNoOis');
  const shakePowerSlider = document.getElementById('shakePowerSlider');
  const shakePowerReadout = document.getElementById('shakePowerReadout');
  const btnSound = document.getElementById('btnSound');
  const btnFlipY = document.getElementById('btnFlipY');
  const btnCal = document.getElementById('btnCal');
  const btnReset = document.getElementById('btnReset');
  const btnStop = document.getElementById('btnStop');
  const btnFull = document.getElementById('btnFull');
  const joystick = document.getElementById('joystick');
  const joyKnob = document.getElementById('joyKnob');
  const altJoystick = document.getElementById('altJoystick');
  const altKnob = document.getElementById('altKnob');
  const zoomReadout = document.getElementById('zoomReadout');
  const zoomMenuReadout = document.getElementById('zoomMenuReadout');
  const zoomSlider = document.getElementById('zoomSlider');
  const lensBtns = Array.from(document.querySelectorAll('.lens-btn'));
  const btnModePhoto = document.getElementById('btnModePhoto');
  const btnModeVideo = document.getElementById('btnModeVideo');
  const btnShutter = document.getElementById('btnShutter');
  const btnGallery = document.getElementById('btnGallery');
  const galleryThumb = document.getElementById('galleryThumb');
  const galleryTag = document.getElementById('galleryTag');
  const calOverlay = document.getElementById('calOverlay');
  const calTitle = document.getElementById('calTitle');
  const calDesc = document.getElementById('calDesc');
  const btnCalSkip = document.getElementById('btnCalSkip');
  const btnCalNext = document.getElementById('btnCalNext');
  const previewOverlay = document.getElementById('previewOverlay');
  const previewName = document.getElementById('previewName');
  const previewImg = document.getElementById('previewImg');
  const previewVideo = document.getElementById('previewVideo');
  const btnDownload = document.getElementById('btnDownload');
  const btnClosePreview = document.getElementById('btnClosePreview');

  const urlParams = new URLSearchParams(location.search);
  const readNumParam = (key, fallback, min, max) => {
    const raw = urlParams.get(key);
    if (raw === null) return fallback;
    const n = Number(raw);
    if (!Number.isFinite(n)) return fallback;
    return Math.min(max, Math.max(min, n));
  };
  const readBoolParam = (key, fallback) => {
    const raw = urlParams.get(key);
    if (raw === '1') return true;
    if (raw === '0') return false;
    return fallback;
  };
  const defaultAspectIdx = window.innerHeight > window.innerWidth ? 1 : 0;
  const aspectParam = urlParams.get('aspect');
  const parsedAspectIdx = aspectParam ? ASPECTS.indexOf(aspectParam) : -1;

  let ws = null;
  let streamWs = null;
  let streamRetryTimer = null;
  let streamActive = false;
  let streamNextTimer = null;
  let streamLastFrameAt = 0;
  let vfFrames = 0;
  let vfFps = 0;
  let vfFpsTs = performance.now();
  let connected = false;
  let rttMs = -1;
  let seq = 0;
  let cineStarted = false;
  const GRID_MODES = ['3x3', 'cross', 'phi', 'off'];
  const GRID_LABELS = { '3x3': 'Grid 3Ã—3', cross: 'Grid +', phi: 'Grid Phi', off: 'Grid Mati' };
  const rawGridParam = (urlParams.get('grid') || '').toLowerCase();
  let gridMode = '3x3';
  if (rawGridParam === '0' || rawGridParam === 'off') gridMode = 'off';
  else if (rawGridParam === 'cross' || rawGridParam === 'phi' || rawGridParam === '3x3') gridMode = rawGridParam;

  let rollEnabled = readBoolParam('roll', localStorage.getItem('cdid_roll_on') !== '0');
  let autoSync = readBoolParam('sync', localStorage.getItem('cdid_auto_sync') !== '0');
  let handheldSway = readBoolParam('handheld', false);
  let noOis = readBoolParam('noOis', localStorage.getItem('cdid_no_ois') === '1');
  let shakePower = readNumParam('shakePower', Number(localStorage.getItem('cdid_shake_power') || '3.0'), 0, 6);
  if (!Number.isFinite(shakePower) || shakePower < 0 || shakePower > 6) shakePower = 3.0;
  let zoomSpringPos = 0;
  let zoomSpringVel = 0;
  let soundEnabled = readBoolParam('sound', localStorage.getItem('cdid_sound_on') !== '0');
  let cleanHud = readBoolParam('clean', false);
  const initialMenuOpen = readBoolParam('menu', false);
  let menuIsOpen = false;
  let userPickedAspect = parsedAspectIdx >= 0;
  let aspectIdx = parsedAspectIdx >= 0 ? parsedAspectIdx : defaultAspectIdx;
  let isVideoMode = urlParams.get('mode') === 'video';
  let isRecording = false;
  let recPending = false;
  let recPendingTimer = null;
  let recStartedAt = 0;
  let targetZoom = readNumParam('zoom', 0, -8, 14);
  let sentZoom = 0;
  let zoomDiv = 0;

  let gyroReady = false;
  let invertY = readBoolParam('invertY', localStorage.getItem('cdid_invert_y') === '1');
  let joySpeed = readNumParam('joySpeed', Number(localStorage.getItem('cdid_joy_speed') || '1.0'), 0.2, 2.0);
  if (!Number.isFinite(joySpeed) || joySpeed < 0.2 || joySpeed > 2.0) joySpeed = 1.0;
  let joySens = readNumParam('joySens', Number(localStorage.getItem('cdid_joy_sens') || '75'), 30, 100);
  if (!Number.isFinite(joySens) || joySens < 30 || joySens > 100) joySens = 75;
  let altSpeed = readNumParam('altSpeed', Number(localStorage.getItem('cdid_alt_speed') || '1.0'), 0.2, 2.0);
  if (!Number.isFinite(altSpeed) || altSpeed < 0.2 || altSpeed > 2.0) altSpeed = 1.0;
  let altSens = readNumParam('altSens', Number(localStorage.getItem('cdid_alt_sens') || '75'), 20, 100);
  if (!Number.isFinite(altSens) || altSens < 20 || altSens > 100) altSens = 75;
  let gyroSens = readNumParam('gyroSens', Number(localStorage.getItem('cdid_gyro_sens') || '1.0'), 0.4, 2.5);
  if (!Number.isFinite(gyroSens) || gyroSens < 0.4 || gyroSens > 2.5) gyroSens = 1.0;
  let gyroSmooth = readNumParam('gyroSmooth', Number(localStorage.getItem('cdid_gyro_smooth') || '0.30'), 0.1, 0.6);
  if (!Number.isFinite(gyroSmooth) || gyroSmooth < 0.1 || gyroSmooth > 0.6) gyroSmooth = 0.30;
  let camMoveSens = readNumParam('camSens', Number(localStorage.getItem('cdid_cam_sens') || '1.0'), 0.4, 2.5);
  if (!Number.isFinite(camMoveSens) || camMoveSens < 0.4 || camMoveSens > 2.5) camMoveSens = 1.0;
  let camDistScale = readNumParam('camDist', Number(localStorage.getItem('cdid_cam_dist') || '1.2'), 0.5, 2.5);
  if (!Number.isFinite(camDistScale) || camDistScale < 0.5 || camDistScale > 2.5) camDistScale = 1.2;
  let showScanOverlay = localStorage.getItem('cdid_scan_overlay') !== '0';
  let cdidScan = { inliers: 0, dir: 'Diam', div: 0, pts: [] };
  let basePxPerRad = Number(localStorage.getItem('cdid_px_per_rad') || '360');
  if (!Number.isFinite(basePxPerRad) || basePxPerRad < 140 || basePxPerRad > 900) {
    basePxPerRad = 360;
  }

  let urlSyncTimer = null;
  function writeUrlParamsNow() {
    try {
      const url = new URL(location.href);
      const setOrDel = (k, v, isDefault) => {
        if (isDefault) url.searchParams.delete(k);
        else url.searchParams.set(k, v);
      };
      setOrDel('mode', 'video', !isVideoMode);
      setOrDel('aspect', ASPECTS[aspectIdx], !userPickedAspect);
      const zoomRounded = Math.round(targetZoom * 2) / 2;
      setOrDel('zoom', String(zoomRounded), zoomRounded === 0);
      setOrDel('grid', gridMode, gridMode === '3x3');
      setOrDel('roll', rollEnabled ? '1' : '0', rollEnabled === true);
      setOrDel('sync', '0', autoSync === true);
      setOrDel('handheld', '1', !handheldSway);
      setOrDel('noOis', '1', !noOis);
      setOrDel('shakePower', shakePower.toFixed(1), Math.abs(shakePower - 3.0) < 0.001);
      setOrDel('sound', soundEnabled ? '1' : '0', soundEnabled === true);
      setOrDel('invertY', '1', !invertY);
      setOrDel('clean', '1', !cleanHud);
      setOrDel('menu', '1', !menuIsOpen);
      setOrDel('joySpeed', joySpeed.toFixed(1), Math.abs(joySpeed - 1.0) < 0.001);
      setOrDel('joySens', String(Math.round(joySens)), Math.round(joySens) === 75);
      setOrDel('altSpeed', altSpeed.toFixed(1), Math.abs(altSpeed - 1.0) < 0.001);
      setOrDel('altSens', String(Math.round(altSens)), Math.round(altSens) === 75);
      setOrDel('gyroSens', gyroSens.toFixed(1), Math.abs(gyroSens - 1.0) < 0.001);
      setOrDel('gyroSmooth', gyroSmooth.toFixed(2), Math.abs(gyroSmooth - 0.30) < 0.001);
      setOrDel('camSens', camMoveSens.toFixed(1), Math.abs(camMoveSens - 1.0) < 0.001);
      setOrDel('camDist', camDistScale.toFixed(1), Math.abs(camDistScale - 1.2) < 0.001);
      if (url.toString() !== location.href) {
        history.replaceState(null, '', url.toString());
      }
    } catch (_err) {
      // Ignore history API errors.
    }
  }
  function syncUrlParams() {
    if (urlSyncTimer) clearTimeout(urlSyncTimer);
    urlSyncTimer = setTimeout(() => {
      urlSyncTimer = null;
      writeUrlParamsNow();
    }, 80);
  }

  let frameRect = null;
  let accDx = 0;
  let accDy = 0;
  let glideX = 0;
  let glideY = 0;
  let lastMotionTs = 0;
  let lastLoopTs = performance.now();
  const SHAKE_STEPS = 2;
  const OIS_SHAKE = 3.5;
  const OIS_RATE = 18;
  let shakeX = 0;
  let shakeY = 0;
  let shakeStep = 0;
  let shakeWalking = 0;
  let shakeNoiseX = 0;
  let shakeNoiseY = 0;
  let oisClock = 0;
  let oisNextJump = 0;
  let oisJitterX = 0;
  let oisJitterY = 0;
  let oisThud = 0;
  let oisThudX = 0;
  let oisStride = 0;
  let upGravity = null;
  let gotGenericMotion = false;
  let usingOldMotion = false;
  let stopGenericSensors = () => {};
  const IS_APPLE = /iPhone|iPad|iPod|Macintosh/.test(navigator.userAgent || '') &&
    ('ontouchend' in document || (typeof DeviceMotionEvent !== 'undefined' && typeof DeviceMotionEvent.requestPermission === 'function'));
  let calStage = 0;
  let calTimers = [];
  let measurePitch = false;
  let measureRad = 0;
  let measureDy = 0;

  let neutralRollDeg = null;
  let neutralYawDeg = null;
  let neutralPitchDeg = null;
  let neutralGravityPitchDeg = null;
  let phoneEstYawDeg = 0;
  let phoneEstPitchDeg = 0;
  let latestYawDeg = 0;
  let latestRollDeg = 0;
  let latestPitchDeg = 0;
  let targetRollDeg = 0;
  let virtualRollDeg = 0;
  let activeRollKey = null;
  let lastRollReleaseByKey = { Z: 0, C: 0 };
  let rollArmedAt = 0;
  let activeRollSince = 0;
  let wasLevelSnapped = true;
  let inGameRot = { yaw: 0, pitch: 0, roll: 0, conf: 0 };
  let targetState = { locked: false, x: 0.5, y: 0.5, conf: 0, w: 0.14, h: 0.16, vx: 0, vy: 0, state: 'idle' };

  // Phone Camera Visual Odometry ("Kamera Gerak" 108-point + No-Gyro "Kamera Putar") state
  const CAM_W = 160;
  const CAM_H = 120;
  let camMoveEnabled = false;
  let camLookMode = false;
  let hasGyroHardware = false;
  let gyroCheckTimer = null;
  let camStream = null;
  let camTimer = null;
  let camOffCanvas = null;
  let camOffCtx = null;
  let camPrevGray = null;
  let camKeys = new Set();
  let camMag = 0;
  let camDivSmooth = 0;
  let camStrafeSmooth = 0;
  let camGyroYawAcc = 0;
  let camGyroPitchAcc = 0;
  let camFocalPx = 138;
  let camFwdState = 0; // -1=S, 0=none, 1=W
  let camLatState = 0; // -1=A, 0=none, 1=D
  let camLowTexSince = 0;
  let camLowTexWarnAt = 0;
  let hudToastTimer = null;
  let smartNotifTimer = null;
  let smartNotifActionFn = null;
  let cineTipTimer = null;
  const shownTips = new Set();
  let prevTargetMode = 'idle';

  let clutchHeld = false;
  let clutchLocked = false;
  let clutchDownTs = 0;
  let clutchHoldTimer = null;

  let joyKeys = new Set();
  let joyMag = 0;
  let altKeys = new Set();
  let altMag = 0;
  let altDir = 0;
  let cruiseActive = false;
  let cruiseJoyKeys = new Set();
  let cruiseJoyMag = 0;
  let cruiseAltKeys = new Set();
  let cruiseAltMag = 0;
  let latestMedia = null;
  let previewImgBmp = null;
  let previewBitmapOwned = false;
  let frameInFlight = false;
  let flashAlpha = 0;

  let dragPointerId = null;
  let dragLastX = 0;
  let dragLastY = 0;
  let tapDownTs = 0;
  let tapStartX = 0;
  let tapStartY = 0;
  let tapMoved = false;
  let lastTapUpTs = 0;
  let pinchDist = null;
  let touchPoints = new Map();

  let focusReticle = null;
  let wakeLock = null;
  let audioCtx = null;

  // 1-Euro adaptive low-pass filter for crisp handheld motion without jitter.
  function createOneEuro(dCutoff = 1.0) {
    let prevX = null;
    let prevDx = 0;
    const alpha = (cutoff, dt) => {
      const r = 2 * Math.PI * cutoff * dt;
      return r / (r + 1);
    };
    return {
      filter(x, dt, minCutoff, beta) {
        if (prevX === null || dt <= 0) {
          prevX = x;
          prevDx = 0;
          return x;
        }
        const aD = alpha(dCutoff, dt);
        const dx = (x - prevX) / dt;
        const edx = aD * dx + (1 - aD) * prevDx;
        prevDx = edx;
        const cutoff = minCutoff + beta * Math.abs(edx);
        const a = alpha(cutoff, dt);
        const out = a * x + (1 - a) * prevX;
        prevX = out;
        return out;
      },
      reset() {
        prevX = null;
        prevDx = 0;
      },
    };
  }

  const yawFilter = createOneEuro(1.0);
  const pitchFilter = createOneEuro(1.0);

  function haptic(pattern) {
    try {
      if (navigator.vibrate) navigator.vibrate(pattern);
    } catch (_err) {
      // Ignore unsupported vibration API.
    }
  }

  function ensureAudio() {
    if (!soundEnabled) return null;
    try {
      if (!audioCtx) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return null;
        audioCtx = new AC();
      }
      if (audioCtx.state === 'suspended') audioCtx.resume().catch(() => {});
      return audioCtx;
    } catch (_err) {
      return null;
    }
  }

  function playShutterSound() {
    const ac = ensureAudio();
    if (!ac) return;
    const now = ac.currentTime;
    // Crisp mechanical click using short filtered noise burst + subtle low thump.
    const bufLen = Math.floor(ac.sampleRate * 0.045);
    const buf = ac.createBuffer(1, bufLen, ac.sampleRate);
    const ch = buf.getChannelData(0);
    for (let i = 0; i < bufLen; i += 1) {
      ch[i] = (Math.random() * 2 - 1) * Math.exp(-i / (ac.sampleRate * 0.011));
    }
    const src = ac.createBufferSource();
    src.buffer = buf;
    const bp = ac.createBiquadFilter();
    bp.type = 'bandpass';
    bp.frequency.setValueAtTime(1900, now);
    bp.Q.setValueAtTime(1.4, now);
    const g = ac.createGain();
    g.gain.setValueAtTime(0.32, now);
    g.gain.exponentialRampToValueAtTime(0.001, now + 0.05);
    src.connect(bp);
    bp.connect(g);
    g.connect(ac.destination);
    src.start(now);

    const osc = ac.createOscillator();
    const og = ac.createGain();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(160, now);
    osc.frequency.exponentialRampToValueAtTime(52, now + 0.045);
    og.gain.setValueAtTime(0.18, now);
    og.gain.exponentialRampToValueAtTime(0.001, now + 0.05);
    osc.connect(og);
    og.connect(ac.destination);
    osc.start(now);
    osc.stop(now + 0.055);
  }

  function playRecSound(isStarting) {
    const ac = ensureAudio();
    if (!ac) return;
    const now = ac.currentTime;
    const osc = ac.createOscillator();
    const g = ac.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(isStarting ? 880 : 620, now);
    osc.frequency.setValueAtTime(isStarting ? 1175 : 440, now + 0.055);
    g.gain.setValueAtTime(0.12, now);
    g.gain.exponentialRampToValueAtTime(0.001, now + 0.14);
    osc.connect(g);
    g.connect(ac.destination);
    osc.start(now);
    osc.stop(now + 0.15);
  }

  async function acquireWakeLock() {
    if (!cineStarted || document.hidden || !('wakeLock' in navigator)) return;
    try {
      if (wakeLock) return;
      wakeLock = await navigator.wakeLock.request('screen');
      wakeLock.addEventListener('release', () => {
        wakeLock = null;
      });
    } catch (_err) {
      wakeLock = null;
    }
  }

  function releaseWakeLock() {
    if (!wakeLock) return;
    try {
      wakeLock.release().catch(() => {});
    } catch (_err) {
      // Ignore release errors.
    }
    wakeLock = null;
  }

  function isClutchActive() {
    return clutchHeld || clutchLocked;
  }

  function renderClutchUi() {
    const active = isClutchActive();
    btnClutch.classList.toggle('chip-warn', active);
    btnClutch.setAttribute('aria-pressed', active ? 'true' : 'false');
    btnClutch.textContent = clutchLocked ? 'Gyro Terkunci' : (clutchHeld ? 'Tahan*' : 'Kunci Gyro');
  }

  function setCleanHud(next) {
    cleanHud = Boolean(next);
    document.body.classList.toggle('is-clean-hud', cleanHud);
    btnCleanHud.classList.toggle('is-active', cleanHud);
    btnCleanHud.setAttribute('aria-pressed', cleanHud ? 'true' : 'false');
    if (cleanHud) setMenuOpen(false);
    syncUrlParams();
  }

  const initialCode = (new URLSearchParams(location.search).get('code') || '').trim().toUpperCase();
  let accessCode = initialCode || (sessionStorage.getItem('cdid_access_code') || '').trim().toUpperCase();
  let authBlocked = false;
  let sessionBusy = false;
  let wsReconnectTimer = null;

  function withCode(path) {
    if (!accessCode) return path;
    const sep = path.includes('?') ? '&' : '?';
    return `${path}${sep}code=${encodeURIComponent(accessCode)}`;
  }

  function showCodeGate(message) {
    authBlocked = true;
    sessionBusy = false;
    codeGate.classList.remove('hidden');
    busyNotice.classList.add('hidden');
    btnStartCine.disabled = true;
    if (message) {
      codeError.textContent = message;
      codeError.classList.remove('hidden');
    } else {
      codeError.classList.add('hidden');
    }
    if (codeInput && !codeInput.value && accessCode) {
      codeInput.value = accessCode;
    }
  }

  function showBusyGate() {
    sessionBusy = true;
    authBlocked = false;
    codeGate.classList.add('hidden');
    busyNotice.classList.remove('hidden');
    btnStartCine.disabled = true;
  }

  function clearGateBlocks() {
    authBlocked = false;
    sessionBusy = false;
    codeGate.classList.add('hidden');
    busyNotice.classList.add('hidden');
    codeError.classList.add('hidden');
    btnStartCine.disabled = false;
  }

  function hideSmartNotif() {
    if (smartNotifTimer) {
      clearTimeout(smartNotifTimer);
      smartNotifTimer = null;
    }
    smartNotifActionFn = null;
    if (smartNotif) smartNotif.classList.add('hidden');
  }

  function showSmartNotif(text, actionLabel, onAction, durationMs = 9000) {
    if (!smartNotif || !smartNotifText) return;
    smartNotifText.textContent = text;
    if (btnSmartNotifAction) {
      if (actionLabel && typeof onAction === 'function') {
        smartNotifActionFn = onAction;
        btnSmartNotifAction.textContent = actionLabel;
        btnSmartNotifAction.classList.remove('hidden');
      } else {
        smartNotifActionFn = null;
        btnSmartNotifAction.classList.add('hidden');
      }
    }
    smartNotif.classList.remove('hidden');
    if (smartNotifTimer) clearTimeout(smartNotifTimer);
    smartNotifTimer = setTimeout(hideSmartNotif, durationMs);
  }

  if (btnSmartNotifAction) {
    btnSmartNotifAction.addEventListener('click', () => {
      const fn = smartNotifActionFn;
      hideSmartNotif();
      if (typeof fn === 'function') fn();
    });
  }
  if (btnSmartNotifClose) {
    btnSmartNotifClose.addEventListener('click', hideSmartNotif);
  }

  function scheduleCameraTip() {
    if (cineTipTimer) clearTimeout(cineTipTimer);
    cineTipTimer = setTimeout(() => {
      cineTipTimer = null;
      if (!cineStarted || camMoveEnabled || shownTips.has('cine_cam')) return;
      shownTips.add('cine_cam');
      if (window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        showSmartNotif(
          'Aktifkan Kamera Gerak untuk menggerakkan kamera Roblox saat HP maju, mundur, ke kiri, atau ke kanan.',
          'Nyalakan kamera',
          () => { void startCameraMotion(); },
          10000
        );
      } else if (httpsJump && httpsJump.href && httpsJump.href !== '#') {
        showSmartNotif(
          'Gunakan mode HTTPS agar kamera HP dan sensor gyro bisa aktif penuh.',
          'Buka HTTPS',
          () => { location.href = httpsJump.href; },
          10000
        );
      }
    }, 2800);
  }

  function showHudToast(msg, durationMs = 2400) {
    if (!hudToast) return;
    hudToast.textContent = msg;
    hudToast.classList.remove('hidden');
    if (hudToastTimer) clearTimeout(hudToastTimer);
    hudToastTimer = setTimeout(() => {
      hudToastTimer = null;
      hudToast.classList.add('hidden');
    }, durationMs);
  }

  function renderCamMoveUi() {
    if (btnCamMove) {
      btnCamMove.classList.toggle('is-active', camMoveEnabled);
      btnCamMove.setAttribute('aria-pressed', camMoveEnabled ? 'true' : 'false');
      setBtnTitle(btnCamMove, camMoveEnabled ? 'Kamera Aktif' : 'Kamera Gerak');
    }
    if (btnScanOverlay) {
    btnScanOverlay.classList.toggle('is-active', showScanOverlay);
    btnScanOverlay.setAttribute('aria-pressed', showScanOverlay ? 'true' : 'false');
    btnScanOverlay.addEventListener('click', () => {
      showScanOverlay = !showScanOverlay;
      localStorage.setItem('cdid_scan_overlay', showScanOverlay ? '1' : '0');
      btnScanOverlay.classList.toggle('is-active', showScanOverlay);
      btnScanOverlay.setAttribute('aria-pressed', showScanOverlay ? 'true' : 'false');
      haptic(8);
    });
  }

  if (btnCamLook) {
      btnCamLook.classList.toggle('is-active', camLookMode && camMoveEnabled);
      btnCamLook.setAttribute('aria-pressed', (camLookMode && camMoveEnabled) ? 'true' : 'false');
      setBtnTitle(btnCamLook, (camLookMode && camMoveEnabled) ? 'Putar Aktif' : 'Kamera Putar');
    }
    if (camPip) {
      camPip.classList.toggle('hidden', !camMoveEnabled);
      camPip.classList.toggle('is-moving', camMoveEnabled && camKeys.size > 0);
    }
  }

  function stopCameraMotion(silent) {
    camMoveEnabled = false;
    if (camTimer) {
      clearInterval(camTimer);
      camTimer = null;
    }
    if (camStream) {
      try {
        camStream.getTracks().forEach((t) => t.stop());
      } catch (_err) {}
      camStream = null;
    }
    if (camVideo) {
      try {
        camVideo.pause();
        camVideo.srcObject = null;
      } catch (_err) {}
    }
    camPrevGray = null;
    camKeys = new Set();
    camMag = 0;
    camDivSmooth = 0;
    camStrafeSmooth = 0;
    camGyroYawAcc = 0;
    camGyroPitchAcc = 0;
    camFwdState = 0;
    camLatState = 0;
    camLowTexSince = 0;
    if (camPipDir) camPipDir.textContent = 'Diam';
    if (camPipPts) camPipPts.textContent = '0 titik';
    renderCamMoveUi();
    if (!silent) haptic(8);
  }

  function analyzeCameraFrame() {
    if (!camMoveEnabled || !camVideo || camVideo.readyState < 2) return;
    if (!camOffCanvas) {
      camOffCanvas = document.createElement('canvas');
      camOffCanvas.width = CAM_W;
      camOffCanvas.height = CAM_H;
      camOffCtx = camOffCanvas.getContext('2d', { willReadFrequently: true });
    }
    if (!camOffCtx) return;

    camOffCtx.drawImage(camVideo, 0, 0, CAM_W, CAM_H);
    const imgData = camOffCtx.getImageData(0, 0, CAM_W, CAM_H).data;
    const currGray = new Uint8Array(CAM_W * CAM_H);
    for (let i = 0, p = 0; i < currGray.length; i += 1, p += 4) {
      currGray[i] = (imgData[p] * 77 + imgData[p + 1] * 150 + imgData[p + 2] * 29) >> 8;
    }

    const dYaw = camGyroYawAcc;
    const dPitch = camGyroPitchAcc;
    camGyroYawAcc = 0;
    camGyroPitchAcc = 0;

    if (!camPrevGray) {
      camPrevGray = currGray;
      return;
    }

    const prev = camPrevGray;
    const half = 2; // 5x5 patch
    const searchR = 8;
    const gridCols = 12;
    const gridRows = 9;
    const xStart = 14;
    const xEnd = CAM_W - 14;
    const yStart = 12;
    const yEnd = CAM_H - 12;
    const cellW = (xEnd - xStart) / gridCols;
    const cellH = (yEnd - yStart) / gridRows;
    const matches = [];

    // 108-cell (12x9) 2D corner selection + coarse-to-fine block matching + parabolic sub-pixel refinement.
    for (let gr = 0; gr < gridRows; gr += 1) {
      const cy0 = Math.floor(yStart + gr * cellH);
      const cy1 = Math.floor(yStart + (gr + 1) * cellH);
      for (let gc = 0; gc < gridCols; gc += 1) {
        const cx0 = Math.floor(xStart + gc * cellW);
        const cx1 = Math.floor(xStart + (gc + 1) * cellW);

        let bestCornerScore = 0;
        let px = -1;
        let py = -1;
        for (let y = cy0; y < cy1; y += 2) {
          for (let x = cx0; x < cx1; x += 2) {
            let gx2 = 0;
            let gy2 = 0;
            for (let oy = -1; oy <= 1; oy += 1) {
              const rOff = (y + oy) * CAM_W;
              for (let ox = -1; ox <= 1; ox += 1) {
                const idx = rOff + x + ox;
                const dx = prev[idx + 1] - prev[idx - 1];
                const dy = prev[idx + CAM_W] - prev[idx - CAM_W];
                gx2 += dx * dx;
                gy2 += dy * dy;
              }
            }
            const score = gx2 < gy2 ? gx2 : gy2;
            if (score > bestCornerScore) {
              bestCornerScore = score;
              px = x;
              py = y;
            }
          }
        }
        if (bestCornerScore < 80 || px < 0 || py < 0) continue;

        const patchSad = (dx, dy) => {
          const sx = px + dx;
          const sy = py + dy;
          if (sx < half || sx >= CAM_W - half || sy < half || sy >= CAM_H - half) return 999999;
          let s = 0;
          for (let oy = -half; oy <= half; oy += 1) {
            const pRow = (py + oy) * CAM_W;
            const cRow = (sy + oy) * CAM_W;
            for (let ox = -half; ox <= half; ox += 1) {
              s += Math.abs(currGray[cRow + sx + ox] - prev[pRow + px + ox]);
            }
          }
          return s;
        };

        let bestDx = 0;
        let bestDy = 0;
        let bestErr = patchSad(0, 0);
        // Coarse pass: [-8, -4, 0, 4, 8]
        for (let dy = -searchR; dy <= searchR; dy += 4) {
          for (let dx = -searchR; dx <= searchR; dx += 4) {
            if (dx === 0 && dy === 0) continue;
            const err = patchSad(dx, dy);
            if (err < bestErr) {
              bestErr = err;
              bestDx = dx;
              bestDy = dy;
            }
          }
        }
        // Fine pass: +-2 around coarse best
        const fCx = bestDx;
        const fCy = bestDy;
        const fineCache = new Map();
        for (let dy = fCy - 2; dy <= fCy + 2; dy += 1) {
          if (dy < -11 || dy > 11) continue;
          for (let dx = fCx - 2; dx <= fCx + 2; dx += 1) {
            if (dx < -11 || dx > 11) continue;
            const err = patchSad(dx, dy);
            fineCache.set(`${dx},${dy}`, err);
            if (err < bestErr) {
              bestErr = err;
              bestDx = dx;
              bestDy = dy;
            }
          }
        }

        if (bestErr / 25 > 30) continue;

        let subX = bestDx;
        let subY = bestDy;
        const el = fineCache.has(`${bestDx - 1},${bestDy}`) ? fineCache.get(`${bestDx - 1},${bestDy}`) : patchSad(bestDx - 1, bestDy);
        const er = fineCache.has(`${bestDx + 1},${bestDy}`) ? fineCache.get(`${bestDx + 1},${bestDy}`) : patchSad(bestDx + 1, bestDy);
        const denomX = el - 2 * bestErr + er;
        if (denomX > 1 && el < 900000 && er < 900000) {
          subX += Math.max(-0.5, Math.min(0.5, 0.5 * (el - er) / denomX));
        }
        const eu = fineCache.has(`${bestDx},${bestDy - 1}`) ? fineCache.get(`${bestDx},${bestDy - 1}`) : patchSad(bestDx, bestDy - 1);
        const ed = fineCache.has(`${bestDx},${bestDy + 1}`) ? fineCache.get(`${bestDx},${bestDy + 1}`) : patchSad(bestDx, bestDy + 1);
        const denomY = eu - 2 * bestErr + ed;
        if (denomY > 1 && eu < 900000 && ed < 900000) {
          subY += Math.max(-0.5, Math.min(0.5, 0.5 * (eu - ed) / denomY));
        }

        matches.push({
          px,
          py,
          xn: (px - CAM_W * 0.5) / (0.5 * Math.min(CAM_W, CAM_H)),
          yn: (py - CAM_H * 0.5) / (0.5 * Math.min(CAM_W, CAM_H)),
          un: subX / (0.5 * Math.min(CAM_W, CAM_H)),
          vn: subY / (0.5 * Math.min(CAM_W, CAM_H)),
          u: subX,
          v: subY,
          inlier: true,
        });
      }
    }

    camPrevGray = currGray;

    // 3-iteration IRLS isotropic 4-parameter similarity solver: (tx, ty, divS, rotTheta).
    const halfS = 0.5 * Math.min(CAM_W, CAM_H);
    let txN = 0;
    let tyN = 0;
    let divS = 0;
    let rotTheta = 0;
    let inliers = 0;

    if (matches.length >= 8) {
      const weights = new Float32Array(matches.length);
      weights.fill(1.0);
      for (let iter = 0; iter < 3; iter += 1) {
        let sumW = 0;
        let sumX = 0;
        let sumY = 0;
        let sumU = 0;
        let sumV = 0;
        for (let i = 0; i < matches.length; i += 1) {
          const m = matches[i];
          const w = weights[i];
          sumW += w;
          sumX += w * m.xn;
          sumY += w * m.yn;
          sumU += w * m.un;
          sumV += w * m.vn;
        }
        if (sumW < 1e-6) break;
        const meanX = sumX / sumW;
        const meanY = sumY / sumW;
        const meanU = sumU / sumW;
        const meanV = sumV / sumW;
        let sNum = 0;
        let rNum = 0;
        let den = 0;
        for (let i = 0; i < matches.length; i += 1) {
          const m = matches[i];
          const w = weights[i];
          const dx = m.xn - meanX;
          const dy = m.yn - meanY;
          const du = m.un - meanU;
          const dv = m.vn - meanV;
          sNum += w * (dx * du + dy * dv);
          rNum += w * (dx * dv - dy * du);
          den += w * (dx * dx + dy * dy);
        }
        if (den > 1e-6) {
          divS = sNum / den;
          rotTheta = rNum / den;
        }
        txN = meanU - divS * meanX + rotTheta * meanY;
        tyN = meanV - divS * meanY - rotTheta * meanX;

        for (let i = 0; i < matches.length; i += 1) {
          const m = matches[i];
          const ru = (m.un - (txN + divS * m.xn - rotTheta * m.yn)) * halfS;
          const rv = (m.vn - (tyN + divS * m.yn + rotTheta * m.xn)) * halfS;
          weights[i] = 1 / (1 + (ru * ru + rv * rv) / 0.64);
        }
      }

      for (let i = 0; i < matches.length; i += 1) {
        const m = matches[i];
        const ru = (m.un - (txN + divS * m.xn - rotTheta * m.yn)) * halfS;
        const rv = (m.vn - (tyN + divS * m.yn + rotTheta * m.xn)) * halfS;
        const ok = Math.hypot(ru, rv) < 1.5;
        m.inlier = ok;
        if (ok) inliers += 1;
      }
    }
    const tx = txN * halfS;
    const ty = tyN * halfS;

    const nowMs = performance.now();
    const lowTexture = inliers < 8;
    if (lowTexture) {
      if (!camLowTexSince) camLowTexSince = nowMs;
      if (nowMs - camLowTexSince > 2000 && nowMs - camLowTexWarnAt > 12000) {
        camLowTexWarnAt = nowMs;
        showSmartNotif(
          'Kamera Gerak butuh area lebih terang atau bertekstur agar gerak HP terbaca akurat.',
          '',
          null,
          4500
        );
      }
    } else {
      camLowTexSince = 0;
    }

    const divGain = camMoveSens * camDistScale;
    const latGain = 1.15 * camMoveSens * camDistScale;
    const rotGate = 1 / (1 + Math.pow(Math.abs(dYaw) / 0.055, 2) + Math.pow(Math.abs(dPitch) / 0.055, 2));
    let divRaw = 0;
    let strafeRaw = 0;

    if (!lowTexture) {
      divRaw = divS;
      if (camLookMode && cineStarted && !isClutchActive() && calStage === 0) {
        // No-gyro / Kamera Putar mode: visual translation drives look (yaw/pitch), similarity drives roll.
        if (Math.hypot(tx, ty) > 0.35) {
          glideX += -tx * 2.4 * gyroSens;
          glideY += (invertY ? 1 : -1) * ty * 2.2 * gyroSens;
        }
        const rollDegEst = rotTheta * (180 / Math.PI) * 1.4;
        if (Math.abs(rollDegEst) > 0.4) {
          targetRollDeg = Math.max(-55, Math.min(55, targetRollDeg * 0.88 + rollDegEst * 0.45));
        }
      } else {
        // Standard mode: gyro handles look; calibrated focal length compensates lateral strafe.
        if (Math.abs(dYaw) > 0.025 && inliers >= 16 && Math.abs(divS) < 0.06) {
          const estFocal = -tx / dYaw;
          if (estFocal > 80 && estFocal < 230) {
            camFocalPx += 0.08 * (estFocal - camFocalPx);
          }
        }
        const compTx = tx + dYaw * camFocalPx;
        strafeRaw = -compTx * rotGate;
      }
    }

    camDivSmooth += 0.42 * (divRaw * divGain - camDivSmooth);
    camStrafeSmooth += 0.36 * (strafeRaw * latGain - camStrafeSmooth);

    // Exact dimensionless radial expansion thresholds for accurate forward/backward motion.
    const fwdOn = 0.018;
    const fwdOff = 0.009;
    if (camFwdState === 0) {
      if (camDivSmooth > fwdOn) camFwdState = 1;
      else if (camDivSmooth < -fwdOn) camFwdState = -1;
    } else if (camFwdState === 1 && camDivSmooth < fwdOff) {
      camFwdState = 0;
    } else if (camFwdState === -1 && camDivSmooth > -fwdOff) {
      camFwdState = 0;
    }

    if (camLookMode) {
      camLatState = 0;
    } else {
      const latOn = 0.72;
      const latOff = 0.38;
      if (camLatState === 0) {
        if (camStrafeSmooth > latOn) camLatState = 1;
        else if (camStrafeSmooth < -latOn) camLatState = -1;
      } else if (camLatState === 1 && camStrafeSmooth < latOff) {
        camLatState = 0;
      } else if (camLatState === -1 && camStrafeSmooth > -latOff) {
        camLatState = 0;
      }
    }

    const nextKeys = new Set();
    const parts = [];
    if (camFwdState === 1) { nextKeys.add('W'); parts.push('Maju'); }
    else if (camFwdState === -1) { nextKeys.add('S'); parts.push('Mundur'); }
    if (camLatState === -1) { nextKeys.add('A'); parts.push('Kiri'); }
    else if (camLatState === 1) { nextKeys.add('D'); parts.push('Kanan'); }
    if (camLookMode && !lowTexture && Math.hypot(tx, ty) > 0.75) {
      parts.push('Putar');
    }

    camKeys = nextKeys;
    const fwdNorm = camFwdState !== 0 ? Math.pow(Math.min(1, Math.abs(camDivSmooth) / 0.085), 0.85) : 0;
    const latNorm = camLatState !== 0 ? Math.pow(Math.min(1, Math.abs(camStrafeSmooth) / 3.4), 0.85) : 0;
    camMag = Math.max(fwdNorm, latNorm);

    if (camPipDir) {
      camPipDir.textContent = lowTexture ? 'Gelap' : (parts.length ? parts.join(' + ') : 'Diam');
    }
    if (camPipPts) {
      camPipPts.textContent = `${inliers} titik`;
    }
    if (camPip) {
      camPip.classList.toggle('is-moving', nextKeys.size > 0);
    }

    if (camPipCtx && camPipCanvas) {
      const pw = camPipCanvas.width;
      const ph = camPipCanvas.height;
      const sx = pw / CAM_W;
      const sy = ph / CAM_H;
      camPipCtx.drawImage(camOffCanvas, 0, 0, pw, ph);
      camPipCtx.fillStyle = 'rgba(13, 14, 16, 0.30)';
      camPipCtx.fillRect(0, 0, pw, ph);

      // Draw live tracked corner points with long flow vectors.
      for (let i = 0; i < matches.length; i += 1) {
        const m = matches[i];
        const mx = m.px * sx;
        const my = m.py * sy;
        if (m.inlier) {
          camPipCtx.strokeStyle = 'rgba(16, 185, 129, 0.9)';
          camPipCtx.lineWidth = 1.25;
          camPipCtx.beginPath();
          camPipCtx.moveTo(mx, my);
          camPipCtx.lineTo(mx + m.u * sx * 4.5, my + m.v * sy * 4.5);
          camPipCtx.stroke();
          camPipCtx.fillStyle = '#10B981';
          camPipCtx.fillRect(mx - 1.2, my - 1.2, 2.4, 2.4);
        } else {
          camPipCtx.fillStyle = 'rgba(245, 158, 11, 0.55)';
          camPipCtx.fillRect(mx - 0.8, my - 0.8, 1.6, 1.6);
        }
      }

      const cx = pw / 2;
      const cy = ph / 2;
      if (nextKeys.size > 0) {
        const vx = Math.max(-28, Math.min(28, camLatState * 18 + camStrafeSmooth * 4));
        const vy = Math.max(-22, Math.min(22, -camFwdState * 16 - camDivSmooth * 4));
        camPipCtx.strokeStyle = '#5C9DFF';
        camPipCtx.lineWidth = 2.2;
        camPipCtx.beginPath();
        camPipCtx.moveTo(cx, cy);
        camPipCtx.lineTo(cx + vx, cy + vy);
        camPipCtx.stroke();
        camPipCtx.fillStyle = '#5C9DFF';
        camPipCtx.beginPath();
        camPipCtx.arc(cx + vx, cy + vy, 3, 0, Math.PI * 2);
        camPipCtx.fill();
      } else {
        camPipCtx.strokeStyle = 'rgba(248, 250, 252, 0.55)';
        camPipCtx.lineWidth = 1;
        camPipCtx.beginPath();
        camPipCtx.arc(cx, cy, 4, 0, Math.PI * 2);
        camPipCtx.stroke();
      }
    }
  }

  async function startCameraMotion() {
    if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showHudToast('Kamera butuh mode HTTPS');
      return false;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: 'environment' },
          width: { ideal: 320 },
          height: { ideal: 240 },
          frameRate: { ideal: 30 },
        },
        audio: false,
      });
      camStream = stream;
      if (camVideo) {
        camVideo.srcObject = stream;
        await camVideo.play().catch(() => {});
      }
      camMoveEnabled = true;
      camPrevGray = null;
      camGyroYawAcc = 0;
      camGyroPitchAcc = 0;
      if (!hasGyroHardware && !camLookMode) {
        camLookMode = true;
        showSmartNotif(
          'Sensor gyro tidak terdeteksi. Kamera Putar diaktifkan agar arah kamera tetap mengikuti gerak HP.',
          '',
          null,
          6500
        );
      }
      camTimer = setInterval(analyzeCameraFrame, 45);
      haptic(14);
      renderCamMoveUi();
      showHudToast('Kamera Gerak aktif');
      return true;
    } catch (err) {
      const denied = err && (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError');
      showHudToast(denied ? 'Izin kamera ditolak' : 'Kamera tidak tersedia');
      stopCameraMotion(true);
      return false;
    }
  }

  function handleSessionRejected(reason) {
    cineStarted = false;
    stopCameraMotion(true);
    disconnectStreamWs();
    releaseWakeLock();
    gateOverlay.classList.remove('is-hidden');
    if (reason === 'invalid_code') {
      sessionStorage.removeItem('cdid_access_code');
      showCodeGate('Kode salah.');
    } else if (reason === 'session_full') {
      showBusyGate();
    }
    if (ws) {
      try { ws.close(); } catch (_e) {}
    }
  }

  function sendJson(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      const payload = accessCode ? { ...obj, code: accessCode } : obj;
      ws.send(JSON.stringify(payload));
    }
  }

  function sendAction(action, aspect, extra) {
    seq += 1;
    const msg = { v: 1, type: 'action', seq, ts: Date.now(), action };
    if (aspect) msg.aspect = aspect;
    if (extra && typeof extra === 'object') Object.assign(msg, extra);
    sendJson(msg);
  }

  function renderTrackLockUi() {
    if (!btnTrackLock) return;
    btnTrackLock.classList.toggle('is-active', targetState.locked);
    btnTrackLock.setAttribute('aria-pressed', targetState.locked ? 'true' : 'false');
    btnTrackLock.textContent = targetState.locked ? 'Auto Fokus Aktif' : 'Auto Fokus';
  }

  function updateStatusUi(st) {
    connected = Boolean(st.connected);
    const label = connected ? (rttMs >= 0 ? `Terhubung Â· ${rttMs}ms` : 'Terhubung') : 'Menghubungkan...';
    statusText.textContent = label;
    gateStatus.textContent = label;
    statusDot.className = connected ? 'dot is-ok' : 'dot is-warn';

    if (!connected) {
      focusText.textContent = '-';
      focusText.className = 'focus-text';
    } else if (st.roblox_focused) {
      if (st.ui_state === 'menu_open') {
        focusText.textContent = 'Menu';
        focusText.className = 'focus-text is-warn';
      } else if (st.ui_state === 'freecam_off') {
        focusText.textContent = 'Cine OFF';
        focusText.className = 'focus-text is-warn';
      } else if (st.ui_state === 'freecam_on') {
        focusText.textContent = 'Cine ON';
        focusText.className = 'focus-text is-ok';
      } else {
        focusText.textContent = 'Roblox';
        focusText.className = 'focus-text is-ok';
      }
    } else if (st.roblox_running) {
      focusText.textContent = 'Siap';
      focusText.className = 'focus-text is-ready';
    } else {
      focusText.textContent = 'Buka Roblox';
      focusText.className = 'focus-text is-warn';
    }

    const serverRec = Boolean(st.recording);
    const serverBusy = Boolean(st.recording_busy);
    if (serverRec !== isRecording) {
      isRecording = serverRec;
      if (isRecording) recStartedAt = Date.now();
      playRecSound(isRecording);
    }
    if (!serverBusy && recPending) {
      recPending = false;
      if (recPendingTimer) {
        clearTimeout(recPendingTimer);
        recPendingTimer = null;
      }
    }
    btnShutter.disabled = serverBusy || recPending;
    btnShutter.classList.toggle('is-busy', serverBusy || recPending);
    renderModeUi();

    if (st.cam_rot && typeof st.cam_rot === 'object') {
      const nextYaw = Number(st.cam_rot.yaw);
      const nextPitch = Number(st.cam_rot.pitch);
      const nextRoll = Number(st.cam_rot.roll);
      const nextConf = Number(st.cam_rot.conf);
      if (Number.isFinite(nextYaw)) inGameRot.yaw = nextYaw;
      if (Number.isFinite(nextPitch)) inGameRot.pitch = nextPitch;
      if (Number.isFinite(nextRoll)) inGameRot.roll = nextRoll;
      if (Number.isFinite(nextConf)) inGameRot.conf = nextConf;
      if (activeRollKey === null && inGameRot.conf >= 0.55) {
        virtualRollDeg += 0.25 * (inGameRot.roll - virtualRollDeg);
      }
      if (rotBadge) {
        if (cineStarted) {
          rotBadge.textContent = `Y${Math.round(inGameRot.yaw)} P${Math.round(inGameRot.pitch)} R${Math.round(inGameRot.roll)}`;
          rotBadge.classList.remove('hidden');
        } else {
          rotBadge.classList.add('hidden');
        }
      }
    }

    if (st.target && typeof st.target === 'object') {
      targetState.locked = Boolean(st.target.locked);
      const tx = Number(st.target.x);
      const ty = Number(st.target.y);
      const tc = Number(st.target.conf);
      const tw = Number(st.target.w);
      const th = Number(st.target.h);
      const tvx = Number(st.target.vx);
      const tvy = Number(st.target.vy);
      if (Number.isFinite(tx)) targetState.x = tx;
      if (Number.isFinite(ty)) targetState.y = ty;
      if (Number.isFinite(tc)) targetState.conf = tc;
      if (Number.isFinite(tw)) targetState.w = tw;
      if (Number.isFinite(th)) targetState.h = th;
      if (Number.isFinite(tvx)) targetState.vx = tvx;
      if (Number.isFinite(tvy)) targetState.vy = tvy;
      if (typeof st.target.state === 'string' && st.target.state) {
        targetState.state = st.target.state;
      } else {
        targetState.state = targetState.locked ? 'locked' : 'idle';
      }
      if (targetState.state !== prevTargetMode) {
        if (targetState.state === 'searching' && prevTargetMode === 'locked') {
          showHudToast('Auto Fokus mencari ulang target', 1800);
        } else if (targetState.state === 'locked' && (prevTargetMode === 'searching' || prevTargetMode === 'coasting')) {
          showHudToast('Auto Fokus kembali mengunci target', 1600);
        }
        prevTargetMode = targetState.state;
      }
      renderTrackLockUi();
    }

    if (st.scan && typeof st.scan === 'object') {
      cdidScan.inliers = Number(st.scan.inliers) || 0;
      cdidScan.dir = typeof st.scan.dir === 'string' && st.scan.dir ? st.scan.dir : 'Diam';
      cdidScan.div = Number(st.scan.div) || 0;
      cdidScan.pts = Array.isArray(st.scan.pts) ? st.scan.pts : [];
    }

    if (st.last_media && (!latestMedia || st.last_media.id !== latestMedia.id)) {
      latestMedia = st.last_media;
      const mediaUrl = withCode(latestMedia.url);
      if (latestMedia.kind === 'photo') {
        galleryThumb.src = mediaUrl;
        galleryThumb.classList.remove('hidden');
        galleryTag.textContent = '';
      } else {
        galleryThumb.classList.add('hidden');
        galleryTag.textContent = 'VID';
      }
    }
  }

  function resetMotionState() {
    yawFilter.reset();
    pitchFilter.reset();
    accDx = 0;
    accDy = 0;
    glideX = 0;
    glideY = 0;
    shakeX = 0;
    shakeY = 0;
    shakeWalking = 0;
    shakeNoiseX = 0;
    shakeNoiseY = 0;
    oisThud = 0;
    oisThudX = 0;
    oisStride = 0;
    lastMotionTs = 0;
    neutralYawDeg = latestYawDeg;
    neutralPitchDeg = latestPitchDeg;
    neutralGravityPitchDeg = null;
    phoneEstYawDeg = 0;
    phoneEstPitchDeg = 0;
    neutralRollDeg = null;
    targetRollDeg = 0;
    virtualRollDeg = 0;
    activeRollKey = null;
    activeRollSince = 0;
    rollArmedAt = performance.now() + 650;
    lastRollReleaseByKey = { Z: 0, C: 0 };
    wasLevelSnapped = true;
  }

  function setPreviewFrame(nextImg, ownedBitmap) {
    const oldImg = previewImgBmp;
    const oldOwned = previewBitmapOwned;
    previewImgBmp = nextImg;
    previewBitmapOwned = ownedBitmap;
    if (oldOwned && oldImg && typeof oldImg.close === 'function') {
      try { oldImg.close(); } catch (_err) {}
    }
    vfFrames += 1;
    const now = performance.now();
    if (now - vfFpsTs >= 1000) {
      vfFps = Math.round((vfFrames * 1000) / (now - vfFpsTs));
      vfFrames = 0;
      vfFpsTs = now;
      if (cineStarted && vfFps > 0) {
        fpsBadge.textContent = `${vfFps} fps`;
        fpsBadge.classList.remove('hidden');
      }
    }
  }

  function disconnectStreamWs() {
    streamActive = false;
    if (streamRetryTimer) {
      clearTimeout(streamRetryTimer);
      streamRetryTimer = null;
    }
    if (streamNextTimer) {
      clearTimeout(streamNextTimer);
      streamNextTimer = null;
    }
    if (streamWs) {
      try { streamWs.close(); } catch (_e) {}
      streamWs = null;
    }
    fpsBadge.classList.add('hidden');
  }

  function requestNextStreamFrame(delayMs) {
    if (streamNextTimer) {
      clearTimeout(streamNextTimer);
      streamNextTimer = null;
    }
    if (!cineStarted || !streamWs || streamWs.readyState !== WebSocket.OPEN) return;
    const sendPull = () => {
      streamNextTimer = null;
      if (!cineStarted || !streamWs || streamWs.readyState !== WebSocket.OPEN) return;
      streamLastFrameAt = performance.now();
      streamWs.send('n');
    };
    if (delayMs > 0) {
      streamNextTimer = setTimeout(sendPull, delayMs);
    } else {
      sendPull();
    }
  }

  function connectStreamWs() {
    if (!cineStarted || authBlocked || sessionBusy || streamWs) return;
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
    const sock = new WebSocket(`${proto}//${location.host}${withCode(`/ws-stream?client_id=${encodeURIComponent(clientId)}`)}`);
    sock.binaryType = 'arraybuffer';
    streamWs = sock;

    sock.onopen = () => {
      if (streamWs !== sock) return;
      streamActive = true;
      requestNextStreamFrame(0);
    };

    sock.onmessage = (ev) => {
      if (streamWs !== sock) return;
      const buf = ev.data;
      if (!(buf instanceof ArrayBuffer) || buf.byteLength < 12) {
        requestNextStreamFrame(150);
        return;
      }
      const elapsed = performance.now() - streamLastFrameAt;
      const nextDelay = Math.max(0, 28 - elapsed);
      const blob = new Blob([buf], { type: 'image/jpeg' });
      if (typeof createImageBitmap === 'function') {
        createImageBitmap(blob)
          .then((bmp) => {
            if (streamWs !== sock) {
              bmp.close();
              return;
            }
            setPreviewFrame(bmp, true);
            requestNextStreamFrame(nextDelay);
          })
          .catch(() => {
            requestNextStreamFrame(80);
          });
      } else {
        const url = URL.createObjectURL(blob);
        const img = new Image();
        img.onload = () => {
          URL.revokeObjectURL(url);
          if (streamWs === sock) {
            setPreviewFrame(img, false);
            requestNextStreamFrame(nextDelay);
          }
        };
        img.onerror = () => {
          URL.revokeObjectURL(url);
          requestNextStreamFrame(100);
        };
        img.src = url;
      }
    };

    sock.onclose = () => {
      if (streamWs === sock) {
        streamWs = null;
        streamActive = false;
      }
      if (cineStarted && !streamRetryTimer) {
        streamRetryTimer = setTimeout(() => {
          streamRetryTimer = null;
          connectStreamWs();
        }, 1200);
      }
    };

    sock.onerror = () => {
      try { sock.close(); } catch (_e) {}
    };
  }

  function connectWs() {
    if (authBlocked || sessionBusy) return;
    if (wsReconnectTimer) {
      clearTimeout(wsReconnectTimer);
      wsReconnectTimer = null;
    }
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
    ws = new WebSocket(`${proto}//${location.host}${withCode(`/ws?client_id=${encodeURIComponent(clientId)}`)}`);
    ws.onopen = () => {
      seq = 0;
      sendJson({ v: 1, type: 'hello', client_id: clientId, auto_freecam: false, look_hold_rmb: true });
      updateStatusUi({ connected: true, roblox_focused: false, roblox_running: false });
    };
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.type === 'status') {
          if (msg.rejected) {
            handleSessionRejected(msg.rejected);
            return;
          }
          if (typeof msg.ping_ts === 'number') {
            rttMs = Math.max(0, Date.now() - msg.ping_ts);
          }
          updateStatusUi(msg);
        }
      } catch (_err) {
        // Ignore malformed frame.
      }
    };
    ws.onclose = () => {
      recPending = false;
      if (recPendingTimer) {
        clearTimeout(recPendingTimer);
        recPendingTimer = null;
      }
      btnShutter.disabled = false;
      btnShutter.classList.remove('is-busy');
      updateStatusUi({ connected: false });
      if (!authBlocked && !sessionBusy) {
        wsReconnectTimer = setTimeout(() => {
          wsReconnectTimer = null;
          connectWs();
        }, 1400);
      }
    };
    ws.onerror = () => {
      try { ws.close(); } catch (_e) {}
    };
  }

  async function checkServerInfo() {
    try {
      const res = await fetch(withCode('/api/info'), { cache: 'no-store' });
      if (!res.ok) return false;
      const info = await res.json();
      if (!window.isSecureContext && info.https_enabled) {
        const target = withCode(`https://${info.ip}:${info.https_port}/`);
        httpsJump.href = target;
        httpsNotice.classList.remove('hidden');
      }
      if (info.requires_code && !info.code_valid) {
        showCodeGate(accessCode ? 'Kode salah.' : '');
        return false;
      }
      if (accessCode) {
        sessionStorage.setItem('cdid_access_code', accessCode);
        const url = new URL(location.href);
        if (url.searchParams.get('code') !== accessCode) {
          url.searchParams.set('code', accessCode);
          history.replaceState(null, '', url.toString());
        }
      }
      if (info.session_busy && !connected) {
        showBusyGate();
        return false;
      }
      clearGateBlocks();
      return true;
    } catch (_err) {
      return false;
    }
  }

  async function tryConnectWithCode() {
    const ok = await checkServerInfo();
    if (ok) connectWs();
  }

  if (btnSubmitCode && codeInput) {
    const submitCode = () => {
      accessCode = codeInput.value.trim().toUpperCase();
      if (!accessCode) {
        showCodeGate('Masukkan kode.');
        return;
      }
      void tryConnectWithCode();
    };
    btnSubmitCode.addEventListener('click', submitCode);
    codeInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        submitCode();
      }
    });
  }

  if (btnRetrySession) {
    btnRetrySession.addEventListener('click', () => {
      void tryConnectWithCode();
    });
  }

  async function requestMotionPermission() {
    try {
      if (typeof DeviceMotionEvent !== 'undefined' && typeof DeviceMotionEvent.requestPermission === 'function') {
        const state = await DeviceMotionEvent.requestPermission();
        gyroReady = state === 'granted';
      } else {
        gyroReady = typeof DeviceMotionEvent !== 'undefined';
      }
      if (typeof DeviceOrientationEvent !== 'undefined' && typeof DeviceOrientationEvent.requestPermission === 'function') {
        await DeviceOrientationEvent.requestPermission();
      }
    } catch (_err) {
      gyroReady = false;
    }
  }

  function screenAngle() {
    if (screen.orientation && typeof screen.orientation.angle === 'number') {
      return screen.orientation.angle;
    }
    return typeof window.orientation === 'number' ? window.orientation : 0;
  }

  function applyDeadzone(val, dz) {
    const m = Math.abs(val);
    if (m <= dz) return 0;
    return val > 0 ? m - dz : -(m - dz);
  }

  function mapAxesToCanonical(v) {
    const angle = ((screenAngle() % 360) + 360) % 360;
    if (angle === 0) return [v.y, -v.x, v.z];
    if (angle === 180) return [-v.y, v.x, v.z];
    if (angle === 270) return [-v.x, -v.y, v.z];
    return [v.x, v.y, v.z];
  }

  function handleGravityMotion(gRaw, aRaw, nowMs) {
    if (!cineStarted || document.hidden) return;
    if (isClutchActive() || calStage === 1) {
      lastMotionTs = nowMs;
      return;
    }
    if (!lastMotionTs) {
      lastMotionTs = nowMs;
      return;
    }
    const dt = Math.min(0.08, Math.max(0.001, (nowMs - lastMotionTs) / 1000));
    lastMotionTs = nowMs;

    const [ax, ay, az] = mapAxesToCanonical(aRaw);
    const n = Math.hypot(ax, ay, az) || 1.0;
    const ux = ax / n;
    const uy = ay / n;
    const uz = az / n;

    // Strict 2D in-plane gravity projection: excludes Z-axis roll so rolling never pans left/right.
    const [gx, gy] = mapAxesToCanonical(gRaw);
    const rn = Math.hypot(ux, uy);
    let rawYaw = 0.0;
    let rawPitch = 0.0;
    if (rn > 0.25) {
      const ux2 = ux / rn;
      const uy2 = uy / rn;
      rawYaw = gx * ux2 + gy * uy2;
      rawPitch = gx * uy2 - gy * ux2;
    }
    if (invertY) rawPitch = -rawPitch;

    const smoothFactor = Math.max(0.35, Math.min(2.0, gyroSmooth / 0.30));
    const minCutoff = BASE_MIN_CUTOFF * smoothFactor;
    const beta = BASE_BETA * smoothFactor;

    const fYaw = yawFilter.filter(applyDeadzone(rawYaw, BASE_DZ), dt, minCutoff, beta);
    const fPitch = pitchFilter.filter(applyDeadzone(rawPitch, BASE_DZ), dt, minCutoff, beta);
    const gain = basePxPerRad * gyroSens;
    const stepDy = -fPitch * dt * gain;
    if (measurePitch) {
      measureRad += fPitch * dt;
      measureDy += stepDy;
    }
    glideX -= fYaw * dt * gain;
    glideY += stepDy;

    // Track phone yaw/pitch estimates for continuous screen-sync correction.
    if (Math.abs(rawYaw) > 0.002 || Math.abs(rawPitch) > 0.002) {
      hasGyroHardware = true;
    }
    if (camMoveEnabled) {
      camGyroYawAcc += fYaw * dt;
      camGyroPitchAcc += fPitch * dt;
    }
    phoneEstYawDeg -= fYaw * dt * (180 / Math.PI);
    while (phoneEstYawDeg > 180) phoneEstYawDeg -= 360;
    while (phoneEstYawDeg < -180) phoneEstYawDeg += 360;
    const gravPitchDeg = Math.asin(Math.max(-1, Math.min(1, uz))) * (180 / Math.PI);
    if (neutralGravityPitchDeg === null) neutralGravityPitchDeg = gravPitchDeg;
    phoneEstPitchDeg = Math.max(-85, Math.min(85, gravPitchDeg - neutralGravityPitchDeg));

    // Never run roll logic during calibration stages 2 & 3 (Â±90Â° tilts).
    if (calStage !== 0) {
      if (activeRollKey !== null) {
        lastRollReleaseByKey[activeRollKey] = nowMs;
        activeRollKey = null;
      }
      targetRollDeg = 0;
      virtualRollDeg = 0;
      neutralRollDeg = null;
      activeRollSince = 0;
      return;
    }

    // 60Hz gravity-driven roll (true dt integration, instant Z<->C, 550ms same-key guard).
    if (Math.abs(gravPitchDeg) < 70) {
      latestRollDeg = Math.atan2(-ux, uy) * (180 / Math.PI);
    }

    // Startup/post-cal grace period: anchor neutral angle cleanly from live gravity.
    if (nowMs < rollArmedAt || neutralRollDeg === null) {
      if (activeRollKey !== null) {
        lastRollReleaseByKey[activeRollKey] = nowMs;
        activeRollKey = null;
      }
      neutralRollDeg = latestRollDeg;
      targetRollDeg = 0;
      virtualRollDeg = 0;
      activeRollSince = 0;
      return;
    }

    let relRoll = latestRollDeg - neutralRollDeg;
    while (relRoll > 180) relRoll -= 360;
    while (relRoll < -180) relRoll += 360;
    // Filter sensor noise with the same time constant at different sample rates.
    const tilt = Math.max(-55, Math.min(55, relRoll));
    targetRollDeg += (1 - Math.exp(-dt / 0.032)) * (tilt - targetRollDeg);

    if (Math.abs(targetRollDeg) <= 1.5 && !wasLevelSnapped) {
      wasLevelSnapped = true;
      haptic(6);
    } else if (Math.abs(targetRollDeg) > 3.5) {
      wasLevelSnapped = false;
    }
    updateRollKeys(dt, nowMs);
  }

  function updateRollKeys(dt, nowMs) {
    // The previous key was held during the elapsed interval.
    if (activeRollKey) {
      virtualRollDeg += (activeRollKey === 'C' ? 45 : -45) * dt;
    }
    const level = Math.abs(targetRollDeg) <= 1.5;
    const error = (level ? 0 : targetRollDeg) - virtualRollDeg;
    const direction = error > 0 ? 'C' : 'Z';
    const continuing = direction === activeRollKey;
    const threshold = continuing ? 0.8 : (level ? 1.5 : 3.5);
    let next = rollEnabled && Math.abs(error) > threshold ? direction : null;

    if (continuing && nowMs - activeRollSince >= 2800) next = null;
    if (next === activeRollKey) return;
    if (activeRollKey) lastRollReleaseByKey[activeRollKey] = nowMs;

    // Match the receiver's same-key guard, including rapid direction changes.
    if (next && lastRollReleaseByKey[next] && nowMs - lastRollReleaseByKey[next] < 550) {
      next = null;
    }
    activeRollKey = next;
    activeRollSince = next ? nowMs : 0;
  }

  function onLegacyDeviceMotion(ev) {
    const r = ev.rotationRate;
    const all = ev.accelerationIncludingGravity;
    if (!r || r.alpha == null || !all || all.x == null) return;
    const now = performance.now();
    const sign = IS_APPLE ? -1 : 1;
    const d2r = Math.PI / 180;
    const nowA = { x: sign * (all.x || 0), y: sign * (all.y || 0), z: sign * (all.z || 0) };
    const own = ev.acceleration;
    if (own && own.x != null) {
      upGravity = {
        x: nowA.x - sign * (own.x || 0),
        y: nowA.y - sign * (own.y || 0),
        z: nowA.z - sign * (own.z || 0),
      };
    } else {
      upGravity = upGravity || nowA;
      upGravity.x += (nowA.x - upGravity.x) * 0.1;
      upGravity.y += (nowA.y - upGravity.y) * 0.1;
      upGravity.z += (nowA.z - upGravity.z) * 0.1;
    }
    gotGenericMotion = true;
    handleGravityMotion({ x: (r.alpha || 0) * d2r, y: (r.beta || 0) * d2r, z: (r.gamma || 0) * d2r }, upGravity, now);
  }

  function enableLegacyMotionFallback() {
    if (usingOldMotion || gotGenericMotion) return;
    usingOldMotion = true;
    try { stopGenericSensors(); } catch (_err) {}
    window.addEventListener('devicemotion', onLegacyDeviceMotion, { passive: true });
  }

  if (!IS_APPLE && typeof window.Gyroscope === 'function' && typeof window.GravitySensor === 'function') {
    try {
      const gSens = new window.Gyroscope({ frequency: 60 });
      const aSens = new window.GravitySensor({ frequency: 60 });
      stopGenericSensors = () => {
        gSens.onreading = null;
        gSens.stop();
        aSens.stop();
      };
      gSens.onreading = () => {
        if (aSens.x != null) {
          gotGenericMotion = true;
          handleGravityMotion(gSens, aSens, performance.now());
        }
      };
      gSens.onerror = enableLegacyMotionFallback;
      aSens.onerror = enableLegacyMotionFallback;
      gSens.start();
      aSens.start();
      setTimeout(enableLegacyMotionFallback, 2000);
    } catch (_err) {
      enableLegacyMotionFallback();
    }
  } else {
    enableLegacyMotionFallback();
  }

  // Gimbal-lock-free 3x3 W3C Z-X'-Y'' rotation matrix gravity vector for roll & pitch.
  window.addEventListener('deviceorientation', (ev) => {
    if (typeof ev.beta !== 'number' || typeof ev.gamma !== 'number') return;
    const d2r = Math.PI / 180;
    const a = (ev.alpha || 0) * d2r;
    const b = ev.beta * d2r;
    const g = ev.gamma * d2r;

    const cA = Math.cos(a);
    const sA = Math.sin(a);
    const cB = Math.cos(b);
    const sB = Math.sin(b);
    const cG = Math.cos(g);
    const sG = Math.sin(g);

    // Upward world-Z vector in device frame = (upX, upY, upZ).
    const upX = -cB * sG;
    const upY = sB;
    const upZ = cB * cG;

    // Unused Z yaw kept explicit for clarity of matrix reference.
    void cA;
    void sA;

    const angle = ((screenAngle() % 360) + 360) % 360;
    let sx = upX;
    let sy = upY;
    if (angle === 90) {
      sx = -upY;
      sy = upX;
    } else if (angle === 180) {
      sx = -upX;
      sy = -upY;
    } else if (angle === 270) {
      sx = upY;
      sy = -upX;
    }

    const pitchDeg = Math.asin(Math.max(-1, Math.min(1, upZ))) * (180 / Math.PI);
    latestYawDeg = ev.alpha || 0;
    latestPitchDeg = pitchDeg;
    if (!gotGenericMotion && Math.abs(pitchDeg) < 76) {
      latestRollDeg = Math.atan2(-sx, sy) * (180 / Math.PI);
    }

    if (!cineStarted || calStage === 1 || document.hidden) return;
    if (!gotGenericMotion && neutralRollDeg === null) neutralRollDeg = latestRollDeg;
    if (neutralYawDeg === null) neutralYawDeg = latestYawDeg;
    if (neutralPitchDeg === null) neutralPitchDeg = latestPitchDeg;
  }, { passive: true });

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      stopCameraMotion(true);
      resetMotionState();
      resetJoystick();
      resetAltJoystick();
      cruiseActive = false;
      cruiseJoyKeys = new Set();
      cruiseJoyMag = 0;
      cruiseAltKeys = new Set();
      cruiseAltMag = 0;
      renderDroneModeUi();
      releaseWakeLock();
    } else if (cineStarted) {
      acquireWakeLock();
    }
  });

  function setBtnTitle(btn, text) {
    if (!btn) return;
    const titleEl = btn.querySelector('.menu-btn-title');
    if (titleEl) titleEl.textContent = text;
    else btn.textContent = text;
  }

  function syncAspectToOrientation() {
    if (userPickedAspect) return;
    aspectIdx = window.innerHeight > window.innerWidth ? 1 : 0;
    setBtnTitle(btnAspect, ASPECTS[aspectIdx]);
  }
  window.addEventListener('resize', syncAspectToOrientation, { passive: true });
  window.addEventListener('orientationchange', syncAspectToOrientation, { passive: true });

  function renderZoomUi() {
    const mult = Math.min(4.0, Math.max(0.4, Math.pow(2, targetZoom / 6)));
    const label = `${mult.toFixed(1)}x`;
    zoomReadout.textContent = label;
    if (zoomMenuReadout) zoomMenuReadout.textContent = label;
    if (zoomSlider) zoomSlider.value = String(targetZoom);
    lensBtns.forEach((btn) => {
      const step = Number(btn.dataset.step);
      btn.classList.toggle('is-active', Math.abs(targetZoom - step) < 1.2);
    });
  }

  function setMenuOpen(open) {
    menuIsOpen = Boolean(open);
    menuPanel.classList.toggle('is-closed', !menuIsOpen);
    btnMenu.setAttribute('aria-expanded', menuIsOpen ? 'true' : 'false');
    btnMenu.classList.toggle('is-active', menuIsOpen);
    menuPanel.setAttribute('aria-hidden', menuIsOpen ? 'false' : 'true');
    syncUrlParams();
  }

  function renderSettingsUi() {
    renderClutchUi();
    speedSlider.value = String(joySpeed);
    speedReadout.textContent = `${joySpeed.toFixed(1)}x`;
    joySensSlider.value = String(joySens);
    joySensReadout.textContent = `${joySens}%`;
    altSpeedSlider.value = String(altSpeed);
    altSpeedReadout.textContent = `${altSpeed.toFixed(1)}x`;
    altSensSlider.value = String(altSens);
    altSensReadout.textContent = `${altSens}%`;
    gyroSensSlider.value = String(gyroSens);
    gyroSensReadout.textContent = `${gyroSens.toFixed(1)}x`;
    gyroSmoothSlider.value = String(gyroSmooth);
    gyroSmoothReadout.textContent = gyroSmooth.toFixed(2);
    btnRollToggle.classList.toggle('is-active', rollEnabled);
    setBtnTitle(btnRollToggle, rollEnabled ? 'Roll Aktif' : 'Roll Mati');
    if (btnAutoSync) {
      btnAutoSync.classList.toggle('is-active', autoSync);
      setBtnTitle(btnAutoSync, autoSync ? 'Sinkron Aktif' : 'Sinkron Mati');
    }
    if (btnHandheld) btnHandheld.classList.toggle('is-active', handheldSway);
    if (btnNoOis) btnNoOis.classList.toggle('is-active', noOis);
    if (shakePowerSlider) shakePowerSlider.value = String(shakePower);
    if (shakePowerReadout) shakePowerReadout.textContent = `${shakePower.toFixed(1)}x`;
    if (camMoveSensSlider) camMoveSensSlider.value = String(camMoveSens);
    if (camMoveSensReadout) camMoveSensReadout.textContent = `${camMoveSens.toFixed(1)}x`;
    if (camDistSlider) camDistSlider.value = String(camDistScale);
    if (camDistReadout) camDistReadout.textContent = `${camDistScale.toFixed(1)}x`;
    renderCamMoveUi();
    btnSound.classList.toggle('is-active', soundEnabled);
    setBtnTitle(btnSound, soundEnabled ? 'Efek Suara' : 'Bisu');
  }

  function renderModeUi() {
    btnModePhoto.classList.toggle('is-active', !isVideoMode);
    btnModeVideo.classList.toggle('is-active', isVideoMode);
    btnShutter.classList.toggle('is-video', isVideoMode && !isRecording);
    btnShutter.classList.toggle('is-rec', isVideoMode && isRecording);
    recTimer.classList.toggle('hidden', !isRecording);
  }

  function renderCalUi() {
    if (calStage === 1) {
      calOverlay.classList.remove('hidden');
      calTitle.textContent = 'Kalibrasi 90Â°';
      calDesc.textContent = 'Menyapu kamera...';
      btnCalNext.classList.add('hidden');
    } else if (calStage === 2) {
      calOverlay.classList.remove('hidden');
      calTitle.textContent = 'Kalibrasi 90Â° (1/2)';
      calDesc.textContent = 'Arahkan ke atas (+90Â°).';
      btnCalNext.textContent = 'Lanjut';
      btnCalNext.classList.remove('hidden');
    } else if (calStage === 3) {
      calOverlay.classList.remove('hidden');
      calTitle.textContent = 'Kalibrasi 90Â° (2/2)';
      calDesc.textContent = 'Arahkan ke bawah (-90Â°).';
      btnCalNext.textContent = 'Selesai';
      btnCalNext.classList.remove('hidden');
    } else {
      calOverlay.classList.add('hidden');
    }
  }

  function clearCalTimers() {
    calTimers.forEach((id) => clearTimeout(id));
    calTimers = [];
  }

  function startCalibration() {
    clearCalTimers();
    resetMotionState();
    measurePitch = false;
    calStage = 1;
    renderCalUi();
    calTimers.push(setTimeout(() => sendAction('calibrate_pitch'), 400));
    calTimers.push(setTimeout(() => {
      resetMotionState();
      calStage = 2;
      renderCalUi();
    }, 2100));
  }

  btnMenu.addEventListener('click', () => {
    setMenuOpen(menuPanel.classList.contains('is-closed'));
  });

  // Aim clutch: tap toggles lock, hold (>220ms) pauses gyro momentarily.
  btnClutch.addEventListener('pointerdown', (e) => {
    e.preventDefault();
    clutchDownTs = performance.now();
    clutchHeld = true;
    accDx = 0;
    accDy = 0;
    if (clutchHoldTimer) clearTimeout(clutchHoldTimer);
    clutchHoldTimer = setTimeout(() => {
      clutchHoldTimer = null;
      renderClutchUi();
    }, 220);
    haptic(12);
    renderClutchUi();
  });

  const endClutch = () => {
    if (!clutchHeld && !clutchDownTs) return;
    if (clutchHoldTimer) {
      clearTimeout(clutchHoldTimer);
      clutchHoldTimer = null;
    }
    const dur = performance.now() - clutchDownTs;
    clutchHeld = false;
    clutchDownTs = 0;
    if (dur < 220) {
      clutchLocked = !clutchLocked;
      haptic(12);
    }
    yawFilter.reset();
    pitchFilter.reset();
    renderClutchUi();
  };
  btnClutch.addEventListener('pointerup', endClutch);
  btnClutch.addEventListener('pointercancel', endClutch);
  btnClutch.addEventListener('pointerleave', () => {
    if (clutchHeld && (performance.now() - clutchDownTs) >= 220) {
      endClutch();
    }
  });

  btnCleanHud.addEventListener('click', () => setCleanHud(!cleanHud));
  cleanRestoreBtn.addEventListener('click', () => setCleanHud(false));

  const triggerLevelReset = () => {
    neutralRollDeg = null;
    targetRollDeg = 0;
    virtualRollDeg = 0;
    activeRollKey = null;
    activeRollSince = 0;
    rollArmedAt = performance.now() + 450;
    haptic(10);
    sendAction('reset_roll_r');
  };
  btnLevel.addEventListener('click', triggerLevelReset);
  if (btnLevelQuick) btnLevelQuick.addEventListener('click', triggerLevelReset);

  function renderGridUi() {
    setBtnTitle(btnGrid, GRID_LABELS[gridMode] || 'Grid');
    btnGrid.classList.toggle('is-active', gridMode !== 'off');
  }

  function renderDroneModeUi() {
    if (btnCruise) {
      btnCruise.classList.toggle('is-active', cruiseActive);
      btnCruise.setAttribute('aria-pressed', cruiseActive ? 'true' : 'false');
      setBtnTitle(btnCruise, cruiseActive ? 'Jalan Aktif' : 'Jalan Otomatis');
    }
  }

  function stopCruise() {
    if (!cruiseActive) return;
    cruiseActive = false;
    cruiseJoyKeys = new Set();
    cruiseJoyMag = 0;
    cruiseAltKeys = new Set();
    cruiseAltMag = 0;
    renderDroneModeUi();
  }

  btnRollToggle.addEventListener('click', () => {
    rollEnabled = !rollEnabled;
    localStorage.setItem('cdid_roll_on', rollEnabled ? '1' : '0');
    if (!rollEnabled) {
      if (activeRollKey) lastRollReleaseByKey[activeRollKey] = performance.now();
      activeRollKey = null;
      virtualRollDeg = 0;
      sendAction('reset_roll_r');
    }
    btnRollToggle.classList.toggle('is-active', rollEnabled);
    setBtnTitle(btnRollToggle, rollEnabled ? 'Roll Aktif' : 'Roll Mati');
    syncUrlParams();
  });

  if (btnAutoSync) {
    btnAutoSync.addEventListener('click', () => {
      autoSync = !autoSync;
      localStorage.setItem('cdid_auto_sync', autoSync ? '1' : '0');
      btnAutoSync.classList.toggle('is-active', autoSync);
      setBtnTitle(btnAutoSync, autoSync ? 'Sinkron Aktif' : 'Sinkron Mati');
      syncUrlParams();
    });
  }

  if (btnTrackLock) {
    btnTrackLock.addEventListener('click', () => {
      haptic(12);
      if (targetState.locked) {
        targetState.locked = false;
        renderTrackLockUi();
        sendAction('unlock_target');
      } else {
        targetState.locked = true;
        targetState.x = 0.5;
        targetState.y = 0.5;
        renderTrackLockUi();
        sendAction('lock_target', null, { tx: 0.5, ty: 0.5 });
        if (!camMoveEnabled && !shownTips.has('af_cam') && window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
          shownTips.add('af_cam');
          showSmartNotif(
            'Auto Fokus aktif. Nyalakan Kamera Gerak jika ingin mengitari objek sambil menggerakkan HP.',
            'Nyalakan kamera',
            () => { void startCameraMotion(); },
            9000
          );
        }
      }
    });
  }

  if (btnCruise) {
    btnCruise.addEventListener('click', () => {
      if (cruiseActive) {
        stopCruise();
        haptic(8);
        return;
      }
      if (joyKeys.size > 0 && joyMag > 0) {
        cruiseJoyKeys = new Set(joyKeys);
        cruiseJoyMag = joyMag;
      } else {
        cruiseJoyKeys = new Set();
        cruiseJoyMag = 0;
      }
      if (altKeys.size > 0 && altMag > 0) {
        cruiseAltKeys = new Set(altKeys);
        cruiseAltMag = altMag;
      } else {
        cruiseAltKeys = new Set();
        cruiseAltMag = 0;
      }
      if (cruiseJoyKeys.size === 0 && cruiseAltKeys.size === 0) {
        cruiseJoyKeys = new Set(['W']);
        cruiseJoyMag = 0.45;
      }
      cruiseActive = true;
      haptic(12);
      renderDroneModeUi();
    });
  }

  btnSound.addEventListener('click', () => {
    soundEnabled = !soundEnabled;
    localStorage.setItem('cdid_sound_on', soundEnabled ? '1' : '0');
    btnSound.classList.toggle('is-active', soundEnabled);
    setBtnTitle(btnSound, soundEnabled ? 'Efek Suara' : 'Bisu');
    if (soundEnabled) ensureAudio();
    syncUrlParams();
  });

  if (btnHandheld) {
    btnHandheld.addEventListener('click', () => {
      handheldSway = !handheldSway;
      btnHandheld.classList.toggle('is-active', handheldSway);
      haptic(8);
      syncUrlParams();
    });
  }

  if (btnNoOis) {
    btnNoOis.addEventListener('click', () => {
      noOis = !noOis;
      localStorage.setItem('cdid_no_ois', noOis ? '1' : '0');
      btnNoOis.classList.toggle('is-active', noOis);
      haptic(8);
      syncUrlParams();
    });
  }

  if (shakePowerSlider) {
    shakePowerSlider.addEventListener('input', () => {
      shakePower = Number(shakePowerSlider.value);
      localStorage.setItem('cdid_shake_power', String(shakePower));
      if (shakePowerReadout) shakePowerReadout.textContent = `${shakePower.toFixed(1)}x`;
      syncUrlParams();
    });
  }

  if (btnCamMove) {
    btnCamMove.addEventListener('click', () => {
      if (camMoveEnabled) {
        stopCameraMotion(false);
        showHudToast('Kamera Gerak dimatikan', 1600);
      } else {
        void startCameraMotion();
      }
    });
  }

  if (btnScanOverlay) {
    btnScanOverlay.classList.toggle('is-active', showScanOverlay);
    btnScanOverlay.setAttribute('aria-pressed', showScanOverlay ? 'true' : 'false');
    btnScanOverlay.addEventListener('click', () => {
      showScanOverlay = !showScanOverlay;
      localStorage.setItem('cdid_scan_overlay', showScanOverlay ? '1' : '0');
      btnScanOverlay.classList.toggle('is-active', showScanOverlay);
      btnScanOverlay.setAttribute('aria-pressed', showScanOverlay ? 'true' : 'false');
      haptic(8);
    });
  }

  if (btnCamLook) {
    btnCamLook.addEventListener('click', async () => {
      if (camLookMode && camMoveEnabled) {
        camLookMode = false;
        haptic(8);
        renderCamMoveUi();
        showHudToast('Kamera Putar dimatikan', 1600);
      } else {
        camLookMode = true;
        if (!camMoveEnabled) {
          await startCameraMotion();
        } else {
          haptic(10);
          renderCamMoveUi();
          showHudToast('Kamera Putar aktif (mode tanpa gyro)', 2000);
        }
      }
    });
  }

  if (camDistSlider) {
    camDistSlider.addEventListener('input', () => {
      camDistScale = Number(camDistSlider.value);
      localStorage.setItem('cdid_cam_dist', String(camDistScale));
      if (camDistReadout) camDistReadout.textContent = `${camDistScale.toFixed(1)}x`;
      syncUrlParams();
    });
  }

  if (btnCamPipClose) {
    btnCamPipClose.addEventListener('click', () => {
      stopCameraMotion(false);
      showHudToast('Kamera Gerak dimatikan', 1600);
    });
  }

  if (camMoveSensSlider) {
    camMoveSensSlider.addEventListener('input', () => {
      camMoveSens = Number(camMoveSensSlider.value);
      localStorage.setItem('cdid_cam_sens', String(camMoveSens));
      if (camMoveSensReadout) camMoveSensReadout.textContent = `${camMoveSens.toFixed(1)}x`;
      syncUrlParams();
    });
  }

  speedSlider.addEventListener('input', () => {
    joySpeed = Number(speedSlider.value);
    localStorage.setItem('cdid_joy_speed', String(joySpeed));
    speedReadout.textContent = `${joySpeed.toFixed(1)}x`;
    syncUrlParams();
  });

  joySensSlider.addEventListener('input', () => {
    joySens = Number(joySensSlider.value);
    localStorage.setItem('cdid_joy_sens', String(joySens));
    joySensReadout.textContent = `${joySens}%`;
    syncUrlParams();
  });

  altSpeedSlider.addEventListener('input', () => {
    altSpeed = Number(altSpeedSlider.value);
    localStorage.setItem('cdid_alt_speed', String(altSpeed));
    altSpeedReadout.textContent = `${altSpeed.toFixed(1)}x`;
    syncUrlParams();
  });

  altSensSlider.addEventListener('input', () => {
    altSens = Number(altSensSlider.value);
    localStorage.setItem('cdid_alt_sens', String(altSens));
    altSensReadout.textContent = `${altSens}%`;
    syncUrlParams();
  });

  gyroSensSlider.addEventListener('input', () => {
    gyroSens = Number(gyroSensSlider.value);
    localStorage.setItem('cdid_gyro_sens', String(gyroSens));
    gyroSensReadout.textContent = `${gyroSens.toFixed(1)}x`;
    syncUrlParams();
  });

  gyroSmoothSlider.addEventListener('input', () => {
    gyroSmooth = Number(gyroSmoothSlider.value);
    localStorage.setItem('cdid_gyro_smooth', String(gyroSmooth));
    gyroSmoothReadout.textContent = gyroSmooth.toFixed(2);
    syncUrlParams();
  });

  btnStartCine.addEventListener('click', async () => {
    ensureAudio();
    await requestMotionPermission();
    cineStarted = true;
    resetMotionState();
    gateOverlay.classList.add('is-hidden');
    targetZoom = 0;
    renderZoomUi();
    syncUrlParams();
    connectStreamWs();
    acquireWakeLock();
    sendAction('start_cine');
    startCalibration();
    scheduleCameraTip();
    if (gyroCheckTimer) clearTimeout(gyroCheckTimer);
    gyroCheckTimer = setTimeout(() => {
      gyroCheckTimer = null;
      if (!cineStarted || hasGyroHardware || camMoveEnabled) return;
      if (window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        showSmartNotif(
          'Sensor gyro tidak terdeteksi. Gunakan Kamera Putar untuk mengarahkan kamera tanpa gyro.',
          'Aktifkan kamera',
          async () => {
            camLookMode = true;
            await startCameraMotion();
          },
          10000
        );
      }
    }, 2600);
  });

  btnFlipY.classList.toggle('is-active', invertY);
  btnFlipY.addEventListener('click', () => {
    invertY = !invertY;
    localStorage.setItem('cdid_invert_y', invertY ? '1' : '0');
    btnFlipY.classList.toggle('is-active', invertY);
    syncUrlParams();
  });

  btnCal.addEventListener('click', () => {
    setMenuOpen(false);
    if (cineStarted) startCalibration();
  });

  btnCalNext.addEventListener('click', () => {
    if (calStage === 2) {
      measurePitch = true;
      measureRad = 0;
      measureDy = 0;
      calStage = 3;
      renderCalUi();
    } else if (calStage === 3) {
      measurePitch = false;
      const rad = Math.abs(measureRad);
      const dy = Math.abs(measureDy);
      if (rad >= 0.6 && dy >= 80) {
        basePxPerRad = Math.min(900, Math.max(140, dy / rad));
        localStorage.setItem('cdid_px_per_rad', String(Math.round(basePxPerRad)));
      }
      calStage = 0;
      neutralRollDeg = null;
      targetRollDeg = 0;
      virtualRollDeg = 0;
      activeRollKey = null;
      activeRollSince = 0;
      rollArmedAt = performance.now() + 450;
      renderCalUi();
    }
  });

  btnCalSkip.addEventListener('click', () => {
    clearCalTimers();
    measurePitch = false;
    calStage = 0;
    neutralRollDeg = null;
    targetRollDeg = 0;
    virtualRollDeg = 0;
    activeRollKey = null;
    activeRollSince = 0;
    rollArmedAt = performance.now() + 450;
    renderCalUi();
  });

  btnReset.addEventListener('click', () => {
    resetMotionState();
    targetZoom = 0;
    renderZoomUi();
    syncUrlParams();
    sendAction('reset_cine');
  });

  btnStop.addEventListener('click', () => {
    setMenuOpen(false);
    setCleanHud(false);
    stopCameraMotion(true);
    hideSmartNotif();
    if (cineTipTimer) {
      clearTimeout(cineTipTimer);
      cineTipTimer = null;
    }
    clearCalTimers();
    resetMotionState();
    resetJoystick();
    resetAltJoystick();
    stopCruise();
    calStage = 0;
    clutchHeld = false;
    clutchLocked = false;
    renderClutchUi();
    renderCalUi();
    cineStarted = false;
    disconnectStreamWs();
    releaseWakeLock();
    gateOverlay.classList.remove('is-hidden');
    sendAction('stop_cine');
  });

  btnAspect.addEventListener('click', () => {
    userPickedAspect = true;
    aspectIdx = (aspectIdx + 1) % ASPECTS.length;
    setBtnTitle(btnAspect, ASPECTS[aspectIdx]);
    syncUrlParams();
  });

  btnGrid.addEventListener('click', () => {
    const idx = GRID_MODES.indexOf(gridMode);
    gridMode = GRID_MODES[(idx + 1) % GRID_MODES.length];
    renderGridUi();
    syncUrlParams();
  });

  btnFull.addEventListener('click', () => {
    if (!document.fullscreenElement && document.documentElement.requestFullscreen) {
      document.documentElement.requestFullscreen().catch(() => {});
    } else if (document.fullscreenElement && document.exitFullscreen) {
      document.exitFullscreen().catch(() => {});
    }
  });

  zoomReadout.addEventListener('click', () => {
    setMenuOpen(true);
    if (zoomSlider) zoomSlider.focus();
  });

  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    if (smartNotif && !smartNotif.classList.contains('hidden')) {
      hideSmartNotif();
    } else if (!previewOverlay.classList.contains('hidden')) {
      previewVideo.pause();
      previewOverlay.classList.add('hidden');
      btnGallery.focus();
    } else if (!menuPanel.classList.contains('is-closed')) {
      setMenuOpen(false);
      btnMenu.focus();
    }
  });

  if (zoomSlider) {
    zoomSlider.addEventListener('input', () => {
      targetZoom = Math.min(14, Math.max(-8, Number(zoomSlider.value)));
      renderZoomUi();
      syncUrlParams();
    });
  }

  lensBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      targetZoom = Math.min(14, Math.max(-8, Number(btn.dataset.step)));
      haptic(8);
      renderZoomUi();
      syncUrlParams();
    });
  });

  btnModePhoto.addEventListener('click', () => {
    isVideoMode = false;
    haptic(6);
    renderModeUi();
    syncUrlParams();
  });

  btnModeVideo.addEventListener('click', () => {
    isVideoMode = true;
    haptic(6);
    renderModeUi();
    syncUrlParams();
  });

  btnShutter.addEventListener('click', () => {
    const aspect = ASPECTS[aspectIdx];
    if (!isVideoMode) {
      flashAlpha = 0.85;
      haptic(25);
      playShutterSound();
      sendAction('capture_photo', aspect);
    } else {
      if (recPending || btnShutter.disabled) return;
      recPending = true;
      btnShutter.disabled = true;
      btnShutter.classList.add('is-busy');
      haptic([18, 42, 18]);
      // Wait for server confirmation with no client-side timeout.
      sendAction('toggle_video', aspect);
    }
  });

  btnGallery.addEventListener('click', () => {
    if (!latestMedia) return;
    const mediaUrl = withCode(latestMedia.url);
    previewName.textContent = latestMedia.name;
    btnDownload.href = withCode(`${latestMedia.url}?download=1`);
    btnDownload.setAttribute('download', latestMedia.name);
    if (latestMedia.kind === 'video') {
      previewImg.classList.add('hidden');
      previewVideo.classList.remove('hidden');
      previewVideo.src = mediaUrl;
      previewVideo.play().catch(() => {});
    } else {
      previewVideo.pause();
      previewVideo.classList.add('hidden');
      previewImg.classList.remove('hidden');
      previewImg.src = mediaUrl;
    }
    previewOverlay.classList.remove('hidden');
  });

  btnClosePreview.addEventListener('click', () => {
    previewVideo.pause();
    previewOverlay.classList.add('hidden');
  });

  // Proportional virtual joystick (W/A/S/D) with analog magnitude.
  let joyPid = null;
  function updateJoystick(clientX, clientY) {
    const rect = joystick.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    const maxR = rect.width * 0.36;
    let dx = clientX - cx;
    let dy = clientY - cy;
    const dist = Math.hypot(dx, dy);
    if (dist > maxR) {
      dx = (dx / dist) * maxR;
      dy = (dy / dist) * maxR;
    }
    joyKnob.style.transform = `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px)`;
    const keys = new Set();
    const thRatio = 0.42 - ((joySens - 30) / 70) * 0.30;
    const th = maxR * thRatio;
    const clampedDist = Math.min(maxR, dist);
    joyMag = clampedDist <= th ? 0 : Math.min(1, (clampedDist - th) / Math.max(1, maxR - th));
    joystick.style.setProperty('--joy-mag', joyMag.toFixed(2));
    if (dy < -th) keys.add('W');
    if (dy > th) keys.add('S');
    if (dx < -th) keys.add('A');
    if (dx > th) keys.add('D');
    joyKeys = keys;
  }

  function resetJoystick() {
    joyPid = null;
    joyMag = 0;
    joystick.style.setProperty('--joy-mag', '0');
    joystick.classList.remove('is-dragging');
    joyKnob.style.transform = 'translate(0px, 0px)';
    joyKeys = new Set();
  }

  joystick.addEventListener('pointerdown', (e) => {
    stopCruise();
    joyPid = e.pointerId;
    joystick.classList.add('is-dragging');
    joystick.setPointerCapture(e.pointerId);
    updateJoystick(e.clientX, e.clientY);
  });
  joystick.addEventListener('pointermove', (e) => {
    if (e.pointerId === joyPid) updateJoystick(e.clientX, e.clientY);
  });
  joystick.addEventListener('pointerup', resetJoystick);
  joystick.addEventListener('pointercancel', resetJoystick);

  // Vertical-only drone altitude joystick (E up / Q down) with analog throttle speed.
  let altPid = null;
  function updateAltJoystick(clientY) {
    if (!altJoystick || !altKnob) return;
    const rect = altJoystick.getBoundingClientRect();
    const cy = rect.top + rect.height / 2;
    const maxR = rect.height * 0.36;
    const dy = Math.max(-maxR, Math.min(maxR, clientY - cy));
    altKnob.style.transform = `translate(0px, ${dy.toFixed(1)}px)`;
    const thRatio = 0.42 - ((altSens - 20) / 80) * 0.30;
    const th = maxR * thRatio;
    const absDy = Math.abs(dy);
    altMag = absDy <= th ? 0 : Math.min(1, (absDy - th) / Math.max(1, maxR - th));
    altJoystick.style.setProperty('--alt-mag', altMag.toFixed(2));
    const prevDir = altDir;
    if (dy < -th) {
      altDir = 1;
      altKeys = new Set(['E']);
    } else if (dy > th) {
      altDir = -1;
      altKeys = new Set(['Q']);
    } else {
      altDir = 0;
      altKeys = new Set();
    }
    if (altDir !== 0 && prevDir === 0) haptic(6);
  }

  function resetAltJoystick() {
    altPid = null;
    altMag = 0;
    altDir = 0;
    altKeys = new Set();
    if (altJoystick) {
      altJoystick.style.setProperty('--alt-mag', '0');
      altJoystick.classList.remove('is-dragging');
    }
    if (altKnob) {
      altKnob.style.transform = 'translate(0px, 0px)';
    }
  }

  if (altJoystick) {
    altJoystick.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      stopCruise();
      altPid = e.pointerId;
      altJoystick.classList.add('is-dragging');
      altJoystick.setPointerCapture(e.pointerId);
      updateAltJoystick(e.clientY);
    });
    altJoystick.addEventListener('pointermove', (e) => {
      if (e.pointerId === altPid) updateAltJoystick(e.clientY);
    });
    altJoystick.addEventListener('pointerup', resetAltJoystick);
    altJoystick.addEventListener('pointercancel', resetAltJoystick);
  }

  // Touch drag look fallback, pinch-to-zoom, tap-to-focus, and double-tap clean HUD.
  canvas.addEventListener('pointerdown', (e) => {
    touchPoints.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (touchPoints.size === 1) {
      dragPointerId = e.pointerId;
      dragLastX = e.clientX;
      dragLastY = e.clientY;
      tapDownTs = performance.now();
      tapStartX = e.clientX;
      tapStartY = e.clientY;
      tapMoved = false;
    } else if (touchPoints.size === 2) {
      tapMoved = true;
      const pts = Array.from(touchPoints.values());
      pinchDist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
    }
  });
  canvas.addEventListener('pointermove', (e) => {
    if (!touchPoints.has(e.pointerId)) return;
    touchPoints.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (touchPoints.size === 2 && pinchDist !== null) {
      const pts = Array.from(touchPoints.values());
      const dist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
      if (pinchDist > 10 && dist > 10) {
        const delta = (Math.log(dist / pinchDist) / Math.LN2) * 6;
        targetZoom = Math.min(14, Math.max(-8, targetZoom + delta));
        renderZoomUi();
        syncUrlParams();
      }
      pinchDist = dist;
    } else if (e.pointerId === dragPointerId && cineStarted && calStage !== 1) {
      const dx = e.clientX - dragLastX;
      const dy = e.clientY - dragLastY;
      if (Math.hypot(e.clientX - tapStartX, e.clientY - tapStartY) > 8) {
        tapMoved = true;
      }
      dragLastX = e.clientX;
      dragLastY = e.clientY;
      accDx = Math.max(-120, Math.min(120, accDx + dx * 0.9));
      accDy = Math.max(-120, Math.min(120, accDy + dy * 0.9));
    }
  });

  const endTouch = (e) => {
    touchPoints.delete(e.pointerId);
    if (e.pointerId === dragPointerId) {
      const now = performance.now();
      if (cineStarted && !tapMoved && (now - tapDownTs) < 180) {
        if (now - lastTapUpTs < 280) {
          setCleanHud(!cleanHud);
          lastTapUpTs = 0;
        } else {
          lastTapUpTs = now;
          focusReticle = { x: e.clientX, y: e.clientY, startAt: now };
          haptic(8);
          if (frameRect && targetState.locked) {
            const nx = (e.clientX - frameRect.x) / Math.max(1, frameRect.w);
            const ny = (e.clientY - frameRect.y) / Math.max(1, frameRect.h);
            if (nx >= 0.05 && nx <= 0.95 && ny >= 0.05 && ny <= 0.95) {
              targetState.locked = true;
              targetState.x = nx;
              targetState.y = ny;
              renderTrackLockUi();
              sendAction('lock_target', null, { tx: Number(nx.toFixed(3)), ty: Number(ny.toFixed(3)) });
            }
          }
        }
      }
      dragPointerId = null;
    }
    if (touchPoints.size < 2) pinchDist = null;
  };
  canvas.addEventListener('pointerup', endTouch);
  canvas.addEventListener('pointercancel', endTouch);

  // 60Hz input loop + 1Hz ping RTT
  setInterval(() => {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    const nowLoop = performance.now();
    const dt = Math.min(0.12, Math.max(0.004, (nowLoop - lastLoopTs) / 1000));
    lastLoopTs = nowLoop;

    // Critically-damped smooth spring zoom (0.35s).
    const zOff = zoomSpringPos - targetZoom;
    const w = 6 / 0.35;
    const zDecay = Math.exp(-w * dt);
    const zPush = (zoomSpringVel + w * zOff) * dt;
    zoomSpringVel = (zoomSpringVel - w * zPush) * zDecay;
    zoomSpringPos = targetZoom + (zOff + zPush) * zDecay;
    let zoomDelta = 0;
    const roundedZoom = Math.round(zoomSpringPos);
    if (roundedZoom !== sentZoom) {
      zoomDelta = Math.max(-6, Math.min(6, roundedZoom - sentZoom));
      sentZoom += zoomDelta;
    }

    // Zero-loss glide buffer playout smoothed by gyroSmooth.
    const tau = Math.max(0, (gyroSmooth - 0.10) * 0.14);
    const part = tau > 0 ? 1 - Math.exp(-dt / tau) : 1.0;
    const gmx = Math.abs(glideX) < 0.5 ? glideX : glideX * part;
    const gmy = Math.abs(glideY) < 0.5 ? glideY : glideY * part;
    glideX -= gmx;
    glideY -= gmy;

    let dx = accDx + gmx;
    let dy = accDy + gmy;
    accDx = 0;
    accDy = 0;

    let runJoyKeys = joyKeys;
    let runJoyMag = joyMag;
    let runAltKeys = altKeys;
    let runAltMag = altMag;
    if (camMoveEnabled && !isClutchActive() && runJoyKeys.size === 0 && camKeys.size > 0) {
      runJoyKeys = camKeys;
      runJoyMag = camMag;
    }
    if (cruiseActive) {
      if (runJoyKeys.size === 0 && cruiseJoyKeys.size > 0) {
        runJoyKeys = cruiseJoyKeys;
        runJoyMag = cruiseJoyMag;
      }
      if (runAltKeys.size === 0 && cruiseAltKeys.size > 0) {
        runAltKeys = cruiseAltKeys;
        runAltMag = cruiseAltMag;
      }
    }

    const effectiveJoy = runJoyKeys.size > 0 ? runJoyMag * joySpeed : 0;
    const effectiveAlt = runAltKeys.size > 0 ? runAltMag * altSpeed : 0;
    const hasJoy = runJoyKeys.size > 0 && runJoyMag > 0;
    const hasAlt = runAltKeys.size > 0 && runAltMag > 0;
    const isWalking = hasJoy || hasAlt;

    // Handheld walking shake & No-OIS raw tremor (ported from cdidphonecamera-main/gyro.py).
    if (cineStarted && !document.hidden && (handheldSway || noOis)) {
      let sx = 0;
      let sy = 0;
      if (handheldSway) {
        shakeWalking += ((isWalking ? 1.0 : 0.15) - shakeWalking) * Math.min(1.0, dt * 4);
        shakeStep += dt * 2 * Math.PI * SHAKE_STEPS;
        shakeNoiseX = 0.85 * shakeNoiseX + (Math.random() - 0.5);
        shakeNoiseY = 0.85 * shakeNoiseY + (Math.random() - 0.5);
        sx = 7 * shakeWalking * Math.sin(shakeStep / 2) + 2 * Math.sin(shakeStep * 0.31) + shakeNoiseX;
        sy = 10 * shakeWalking * Math.sin(shakeStep) + 2 * Math.sin(shakeStep * 0.23) + shakeNoiseY;
      }
      if (noOis) {
        oisClock += dt;
        if (oisClock >= oisNextJump) {
          oisNextJump = oisClock + 1 / OIS_RATE;
          const signX = oisJitterX >= 0 ? -1 : 1;
          oisJitterX = signX * (0.5 + Math.random() * 0.5) * OIS_SHAKE;
          if (Math.random() < 0.7) {
            const signY = oisJitterY >= 0 ? -1 : 1;
            oisJitterY = signY * (0.5 + Math.random() * 0.5) * OIS_SHAKE;
          }
        }
        oisThud *= Math.exp(-12 * dt);
        if (isWalking) {
          oisStride += dt * SHAKE_STEPS;
          if (oisStride >= 1) {
            oisStride -= 1;
            oisThud = 1.0;
            oisThudX = Math.random() * 4 - 2;
          }
        }
        sx += oisJitterX + oisThudX * oisThud;
        sy += oisJitterY + 4.5 * oisThud;
      }
      sx *= shakePower;
      sy *= shakePower;
      dx += sx - shakeX;
      dy += sy - shakeY;
      shakeX = sx;
      shakeY = sy;
    } else if (shakeX !== 0 || shakeY !== 0) {
      dx -= shakeX;
      dy -= shakeY;
      shakeX = 0;
      shakeY = 0;
      shakeWalking = 0;
    }

    if (
      autoSync &&
      cineStarted &&
      !handheldSway &&
      !noOis &&
      !targetState.locked &&
      !isClutchActive() &&
      activeRollKey === null &&
      Math.abs(targetRollDeg) <= 4.0 &&
      calStage === 0 &&
      !document.hidden &&
      inGameRot.conf >= 0.30
    ) {
      let yawErr = phoneEstYawDeg - inGameRot.yaw;
      while (yawErr > 180) yawErr -= 360;
      while (yawErr < -180) yawErr += 360;
      const pitchErr = phoneEstPitchDeg - inGameRot.pitch;
      if (Math.abs(yawErr) > 2.2) {
        dx += Math.max(-8, Math.min(8, yawErr * 0.40));
      }
      if (Math.abs(pitchErr) > 2.2) {
        const py = Math.max(-8, Math.min(8, -pitchErr * 0.40));
        dy += invertY ? -py : py;
      }
    }
    seq += 1;

    const useSlow = (hasJoy && effectiveJoy < 0.65) || (hasAlt && effectiveAlt < 0.65);
    const useFast = (hasJoy && effectiveJoy >= 1.25) || (hasAlt && effectiveAlt >= 1.25);
    const speedMode = useSlow ? 'slow' : (useFast ? 'fast' : 'normal');

    // Keep movement keys held continuously so Roblox Freecam's built-in damping gives smooth motion
    // instead of choppy 90ms PWM tap-release pulses.
    const activeMove = [
      ...(hasJoy ? runJoyKeys : []),
      ...(hasAlt ? runAltKeys : []),
    ];
    const keys = cineStarted && calStage !== 1 && !document.hidden
      ? Array.from(new Set(activeRollKey ? [...activeMove, activeRollKey] : activeMove))
      : [];
    sendJson({
      v: 1,
      type: 'input',
      seq,
      ts: Date.now(),
      keys,
      gyro_dx: Number(dx.toFixed(2)),
      gyro_dy: Number(dy.toFixed(2)),
      gyro_on: cineStarted && calStage !== 1 && !document.hidden,
      speed: speedMode,
      look_hold_rmb: true,
      zoom_delta: zoomDelta,
    });
  }, 16);

  // Check every 5s if the PC app detected a newer release.
  setInterval(async () => {
    try {
      const res = await fetch(withCode('/api/info'), { cache: 'no-store' });
      if (!res.ok) return;
      const info = await res.json();
      const nextVer = String(info.update_version || '').trim();
      if (nextVer && !shownTips.has(`upd_${nextVer}`)) {
        shownTips.add(`upd_${nextVer}`);
        showSmartNotif(
          `Update v${nextVer} tersedia. Buka aplikasi CDID Freecam Studio di PC untuk memasang.`,
          '',
          null,
          10000
        );
      }
    } catch (_err) {
      // Ignore transient LAN poll failures.
    }
  }, 5000);

  setInterval(() => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      sendJson({ v: 1, type: 'ping', ts: Date.now() });
    }
    if (isRecording) {
      const sec = Math.max(0, Math.floor((Date.now() - recStartedAt) / 1000));
      const mm = String(Math.floor(sec / 60)).padStart(2, '0');
      const ss = String(sec % 60).padStart(2, '0');
      recTimer.textContent = `REC ${mm}:${ss}`;
    }
  }, 1000);

  // Fallback HTTP polling only when /ws-stream is unavailable.
  function pollFrame() {
    if (cineStarted && !streamActive && !frameInFlight) {
      frameInFlight = true;
      const img = new Image();
      img.onload = () => {
        setPreviewFrame(img, false);
        frameInFlight = false;
      };
      img.onerror = () => {
        frameInFlight = false;
      };
      img.src = withCode(`/frame.jpg?t=${Date.now()}`);
    }
    setTimeout(pollFrame, 55);
  }

  function parseAspect(str) {
    const [a, b] = str.split(':').map(Number);
    return a / b;
  }

  function drawViewfinder() {
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = window.innerWidth;
    const h = window.innerHeight;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = '#0D0E10';
    ctx.fillRect(0, 0, w, h);

    const ratio = parseAspect(ASPECTS[aspectIdx]);
    let tfw = w;
    let tfh = tfw / ratio;
    if (tfh > h) {
      tfh = h;
      tfw = tfh * ratio;
    }
    const tfx = (w - tfw) / 2;
    const tfy = (h - tfh) / 2;
    if (!frameRect) {
      frameRect = { x: tfx, y: tfy, w: tfw, h: tfh };
    } else {
      const k = 0.2;
      frameRect.x += (tfx - frameRect.x) * k;
      frameRect.y += (tfy - frameRect.y) * k;
      frameRect.w += (tfw - frameRect.w) * k;
      frameRect.h += (tfh - frameRect.h) * k;
    }
    const fx = frameRect.x;
    const fy = frameRect.y;
    const fw = frameRect.w;
    const fh = frameRect.h;

    let vfCrop = { x0: 0, y0: 0, w: 1, h: 1 };
    if (previewImgBmp) {
      const iw = previewImgBmp.naturalWidth || previewImgBmp.width || 0;
      const ih = previewImgBmp.naturalHeight || previewImgBmp.height || 0;
      if (iw > 0 && ih > 0) {
        const ir = iw / ih;
        let sx = 0;
        let sy = 0;
        let sw = iw;
        let sh = ih;
        if (ir > ratio) {
          sw = ih * ratio;
          sx = (iw - sw) / 2;
        } else {
          sh = iw / ratio;
          sy = (ih - sh) / 2;
        }
        vfCrop = { x0: sx / iw, y0: sy / ih, w: sw / iw, h: sh / ih };
        ctx.drawImage(previewImgBmp, sx, sy, sw, sh, fx, fy, fw, fh);
      }
    } else {
      ctx.fillStyle = '#141619';
      ctx.fillRect(fx, fy, fw, fh);
    }

    ctx.fillStyle = 'rgba(13, 14, 16, 0.72)';
    ctx.fillRect(0, 0, w, fy);
    ctx.fillRect(0, fy + fh, w, h - (fy + fh));
    ctx.fillRect(0, fy, fx, fh);
    ctx.fillRect(fx + fw, fy, w - (fx + fw), fh);

    if (gridMode !== 'off') {
      ctx.strokeStyle = 'rgba(248, 250, 252, 0.2)';
      ctx.lineWidth = 1;
      const ratios = gridMode === 'phi' ? [0.382, 0.618] : [1 / 3, 2 / 3];
      for (const r of ratios) {
        const gx = fx + fw * r;
        const gy = fy + fh * r;
        ctx.beginPath();
        ctx.moveTo(gx, fy);
        ctx.lineTo(gx, fy + fh);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(fx, gy);
        ctx.lineTo(fx + fw, gy);
        ctx.stroke();
      }
      if (gridMode === 'cross') {
        const cx = fx + fw / 2;
        const cy = fy + fh / 2;
        ctx.strokeStyle = 'rgba(248, 250, 252, 0.52)';
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.moveTo(cx - 10, cy); ctx.lineTo(cx - 3, cy);
        ctx.moveTo(cx + 3, cy); ctx.lineTo(cx + 10, cy);
        ctx.moveTo(cx, cy - 10); ctx.lineTo(cx, cy - 3);
        ctx.moveTo(cx, cy + 3); ctx.lineTo(cx, cy + 10);
        ctx.stroke();
      } else if (gridMode === 'phi') {
        ctx.fillStyle = 'rgba(248, 250, 252, 0.55)';
        ctx.beginPath();
        ctx.arc(fx + fw / 2, fy + fh / 2, 2.2, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Tap-to-focus AF reticle
    if (focusReticle) {
      const age = performance.now() - focusReticle.startAt;
      if (age > 1080) {
        focusReticle = null;
      } else {
        const scaleT = Math.min(1, age / 180);
        const size = 68 - 22 * (1 - Math.pow(1 - scaleT, 3));
        const alpha = age > 830 ? Math.max(0, 1 - (age - 830) / 250) : 1;
        const half = size / 2;
        ctx.save();
        ctx.strokeStyle = `rgba(92, 157, 255, ${alpha.toFixed(2)})`;
        ctx.lineWidth = 1.75;
        ctx.strokeRect(focusReticle.x - half, focusReticle.y - half, size, size);
        ctx.restore();
      }
    }

    // Subtle mode indicator pills on viewfinder
    if (cineStarted) {
      // Live in-game CDID scan dots mapped 1:1 through viewfinder crop with motion trails behind each dot.
      if (showScanOverlay && cdidScan.pts.length > 0) {
        ctx.save();
        for (let i = 0; i < cdidScan.pts.length; i += 1) {
          const pt = cdidScan.pts[i];
          const uCrop = (pt[0] - vfCrop.x0) / Math.max(0.01, vfCrop.w);
          const vCrop = (pt[1] - vfCrop.y0) / Math.max(0.01, vfCrop.h);
          if (uCrop < 0 || uCrop > 1 || vCrop < 0 || vCrop > 1) continue;
          const px = fx + uCrop * fw;
          const py = fy + vCrop * fh;
          const ux = (pt[2] / (200 * Math.max(0.01, vfCrop.w))) * fw * 3.0;
          const uy = (pt[3] / (112 * Math.max(0.01, vfCrop.h))) * fh * 3.0;
          if (pt[4]) {
            if (Math.hypot(ux, uy) > 1.2) {
              const txP = Math.max(fx + 4, Math.min(fx + fw - 4, px - ux));
              const tyP = Math.max(fy + 4, Math.min(fy + fh - 4, py - uy));
              ctx.strokeStyle = 'rgba(16, 185, 129, 0.85)';
              ctx.lineWidth = 1.6;
              ctx.beginPath();
              ctx.moveTo(txP, tyP);
              ctx.lineTo(px, py);
              ctx.stroke();
            }
            ctx.fillStyle = '#10B981';
            ctx.beginPath();
            ctx.arc(px, py, 2.2, 0, Math.PI * 2);
            ctx.fill();
          } else {
            ctx.fillStyle = 'rgba(245, 158, 11, 0.65)';
            ctx.beginPath();
            ctx.arc(px, py, 1.5, 0, Math.PI * 2);
            ctx.fill();
          }
        }

        // Artificial horizon tilt bar at bottom-center of viewfinder
        const hx = fx + fw * 0.5;
        const hy = fy + fh - 26;
        const hLen = Math.min(82, fw * 0.22);
        const hRad = (-inGameRot.roll * Math.PI) / 180;
        const dxH = Math.cos(hRad) * hLen;
        const dyH = Math.sin(hRad) * hLen;
        ctx.strokeStyle = 'rgba(92, 157, 255, 0.85)';
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(hx - dxH, hy - dyH);
        ctx.lineTo(hx + dxH, hy + dyH);
        ctx.stroke();

        ctx.fillStyle = 'rgba(13, 14, 16, 0.78)';
        ctx.fillRect(hx - 110, hy + 8, 220, 15);
        ctx.font = '700 9.5px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillStyle = '#F8FAFC';
        ctx.fillText(
          `${cdidScan.dir} · Miring ${Math.round(inGameRot.roll)}° · ${cdidScan.inliers} titik`,
          hx,
          hy + 15.5
        );
        ctx.restore();
      }

      const cx = fx + fw / 2;
      let pillY = fy + 26;
      const drawPill = (text, color, border) => {
        ctx.save();
        ctx.fillStyle = 'rgba(20, 22, 25, 0.82)';
        ctx.strokeStyle = border;
        ctx.lineWidth = 1;
        const pw = Math.max(84, text.length * 7.5 + 22);
        ctx.fillRect(cx - pw / 2, pillY - 11, pw, 22);
        ctx.strokeRect(cx - pw / 2, pillY - 11, pw, 22);
        ctx.font = '700 10px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillStyle = color;
        ctx.fillText(text, cx, pillY);
        ctx.restore();
        pillY += 26;
      };
      if (isClutchActive()) drawPill('GYRO DITAHAN', '#F59E0B', 'rgba(245, 158, 11, 0.8)');
      if (camMoveEnabled) drawPill('KAMERA GERAK', '#5C9DFF', 'rgba(92, 157, 255, 0.85)');
      if (targetState.locked) {
        const afLabel = targetState.state === 'coasting'
          ? 'Auto Fokus: Prediksi'
          : (targetState.state === 'searching' ? 'Auto Fokus: Mencari' : 'Auto Fokus');
        const afColor = targetState.state === 'locked' ? '#10B981' : '#F59E0B';
        const afBorder = targetState.state === 'locked' ? 'rgba(16, 185, 129, 0.85)' : 'rgba(245, 158, 11, 0.85)';
        drawPill(afLabel, afColor, afBorder);
      }
      if (cruiseActive) drawPill('JALAN OTOMATIS', '#10B981', 'rgba(16, 185, 129, 0.8)');

      // Subtle directional chevrons when Kamera Gerak detects physical motion
      if (camMoveEnabled && camKeys.size > 0) {
        ctx.save();
        ctx.fillStyle = 'rgba(92, 157, 255, 0.85)';
        ctx.font = '700 13px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        if (camKeys.has('W')) ctx.fillText('▲', fx + fw / 2, fy + 14);
        if (camKeys.has('S')) ctx.fillText('▼', fx + fw / 2, fy + fh - 14);
        if (camKeys.has('A')) ctx.fillText('◀', fx + 14, fy + fh / 2);
        if (camKeys.has('D')) ctx.fillText('▶', fx + fw - 14, fy + fh / 2);
        ctx.restore();
      }

      // Drone ActiveTrack-style dynamic corner-bracket box around locked subject
      if (targetState.locked) {
        const tx = fx + targetState.x * fw;
        const ty = fy + targetState.y * fh;
        const pulse = targetState.state === 'searching'
          ? 1.0 + 0.08 * Math.sin(performance.now() * 0.01)
          : 1.0;
        const boxW = Math.max(44, (targetState.w || 0.14) * fw) * pulse;
        const boxH = Math.max(44, (targetState.h || 0.16) * fh) * pulse;
        const hw = boxW / 2;
        const hh = boxH / 2;
        const bk = Math.max(9, Math.min(16, Math.min(boxW, boxH) * 0.24));
        const isLocked = targetState.state === 'locked' && targetState.conf >= 0.22;
        const boxColor = isLocked ? '#10B981' : '#F59E0B';
        const lineColor = isLocked ? 'rgba(16, 185, 129, 0.35)' : 'rgba(245, 158, 11, 0.35)';
        ctx.save();
        ctx.setLineDash([4, 4]);
        ctx.strokeStyle = lineColor;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(fx + fw / 2, fy + fh / 2);
        ctx.lineTo(tx, ty);
        ctx.stroke();
        if (!isLocked) {
          ctx.setLineDash([5, 4]);
        } else {
          ctx.setLineDash([]);
        }
        ctx.strokeStyle = boxColor;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(tx - hw, ty - hh + bk); ctx.lineTo(tx - hw, ty - hh); ctx.lineTo(tx - hw + bk, ty - hh);
        ctx.moveTo(tx + hw - bk, ty - hh); ctx.lineTo(tx + hw, ty - hh); ctx.lineTo(tx + hw, ty - hh + bk);
        ctx.moveTo(tx - hw, ty + hh - bk); ctx.lineTo(tx - hw, ty + hh); ctx.lineTo(tx - hw + bk, ty + hh);
        ctx.moveTo(tx + hw - bk, ty + hh); ctx.lineTo(tx + hw, ty + hh); ctx.lineTo(tx + hw, ty + hh - bk);
        ctx.stroke();
        ctx.setLineDash([]);

        // Velocity lead dot when subject is moving
        if (isLocked && Math.hypot(targetState.vx, targetState.vy) > 0.004) {
          const lx = tx + Math.max(-36, Math.min(36, targetState.vx * fw * 4));
          const ly = ty + Math.max(-28, Math.min(28, targetState.vy * fh * 4));
          ctx.strokeStyle = 'rgba(16, 185, 129, 0.65)';
          ctx.lineWidth = 1.2;
          ctx.beginPath();
          ctx.moveTo(tx, ty);
          ctx.lineTo(lx, ly);
          ctx.stroke();
          ctx.fillStyle = '#10B981';
          ctx.beginPath();
          ctx.arc(lx, ly, 2.5, 0, Math.PI * 2);
          ctx.fill();
        }

        ctx.font = '700 9px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
        ctx.textAlign = 'center';
        ctx.fillStyle = boxColor;
        const pct = Math.round(Math.max(0, Math.min(1, targetState.conf)) * 100);
        const tagText = targetState.state === 'coasting'
          ? 'PREDIKSI'
          : (targetState.state === 'searching' ? 'MENCARI' : `AUTO FOKUS · ${pct}%`);
        ctx.fillText(tagText, tx, ty - hh - 6);
        ctx.restore();
      }

      // Live vertical altitude throttle bar on the right frame edge
      const dispAltMag = altMag > 0 ? altMag : (cruiseActive ? cruiseAltMag : 0);
      const dispAltKeys = altKeys.size > 0 ? altKeys : (cruiseActive ? cruiseAltKeys : null);
      if (dispAltMag > 0 && dispAltKeys && dispAltKeys.size > 0) {
        const up = dispAltKeys.has('E');
        const barH = Math.min(110, fh * 0.42);
        const bx = fx + fw - 14;
        const by = fy + fh / 2 - barH / 2;
        const midY = by + barH / 2;
        const fillH = (barH / 2) * dispAltMag;
        ctx.save();
        ctx.fillStyle = 'rgba(20, 22, 25, 0.72)';
        ctx.fillRect(bx, by, 4, barH);
        ctx.fillStyle = up ? '#10B981' : '#5C9DFF';
        ctx.fillRect(bx, up ? midY - fillH : midY, 4, fillH);
        ctx.fillStyle = 'rgba(248, 250, 252, 0.75)';
        ctx.fillRect(bx - 2, midY - 0.5, 8, 1);
        ctx.restore();
      }
    }

    // Subtle corner brackets
    const bl = 18;
    ctx.strokeStyle = '#5C9DFF';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(fx, fy + bl); ctx.lineTo(fx, fy); ctx.lineTo(fx + bl, fy);
    ctx.moveTo(fx + fw - bl, fy); ctx.lineTo(fx + fw, fy); ctx.lineTo(fx + fw, fy + bl);
    ctx.moveTo(fx, fy + fh - bl); ctx.lineTo(fx, fy + fh); ctx.lineTo(fx + bl, fy + fh);
    ctx.moveTo(fx + fw - bl, fy + fh); ctx.lineTo(fx + fw, fy + fh); ctx.lineTo(fx + fw, fy + fh - bl);
    ctx.stroke();

    if (flashAlpha > 0.01) {
      ctx.fillStyle = `rgba(255, 255, 255, ${flashAlpha.toFixed(2)})`;
      ctx.fillRect(0, 0, w, h);
      flashAlpha *= 0.8;
    }

    requestAnimationFrame(drawViewfinder);
  }

  setBtnTitle(btnAspect, ASPECTS[aspectIdx]);
  renderGridUi();
  renderDroneModeUi();
  if (cleanHud) setCleanHud(true);
  else if (initialMenuOpen) setMenuOpen(true);
  renderSettingsUi();
  renderZoomUi();
  renderModeUi();
  void tryConnectWithCode();
  pollFrame();
  requestAnimationFrame(drawViewfinder);
})();
