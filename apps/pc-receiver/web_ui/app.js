(() => {
  'use strict';

  const ASPECTS = ['16:9', '9:16', '4:3', '1:1', '21:9'];
  const clientId = 'web-' + Math.random().toString(36).slice(2, 10);

  const canvas = document.getElementById('viewfinder');
  const ctx = canvas.getContext('2d');
  const statusDot = document.getElementById('statusDot');
  const statusText = document.getElementById('statusText');
  const recTimer = document.getElementById('recTimer');
  const focusText = document.getElementById('focusText');
  const gateOverlay = document.getElementById('gateOverlay');
  const gateStatus = document.getElementById('gateStatus');
  const httpsNotice = document.getElementById('httpsNotice');
  const httpsJump = document.getElementById('httpsJump');
  const btnStartCine = document.getElementById('btnStartCine');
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
  const btnGrid = document.getElementById('btnGrid');
  const btnFlipY = document.getElementById('btnFlipY');
  const btnCal = document.getElementById('btnCal');
  const btnReset = document.getElementById('btnReset');
  const btnStop = document.getElementById('btnStop');
  const btnFull = document.getElementById('btnFull');
  const joystick = document.getElementById('joystick');
  const joyKnob = document.getElementById('joyKnob');
  const btnAltUp = document.getElementById('btnAltUp');
  const btnAltDown = document.getElementById('btnAltDown');
  const zoomReadout = document.getElementById('zoomReadout');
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

  let ws = null;
  let connected = false;
  let rttMs = -1;
  let seq = 0;
  let cineStarted = false;
  let showGrid = true;
  let aspectIdx = window.innerHeight > window.innerWidth ? 1 : 0;
  let isVideoMode = false;
  let isRecording = false;
  let recPending = false;
  let recPendingTimer = null;
  let recStartedAt = 0;
  let targetZoom = 0;
  let sentZoom = 0;
  let zoomDiv = 0;

  let gyroReady = false;
  let invertY = localStorage.getItem('cdid_invert_y') === '1';
  let joySpeed = Number(localStorage.getItem('cdid_joy_speed') || '1.0');
  if (!Number.isFinite(joySpeed) || joySpeed < 0.2 || joySpeed > 2.0) joySpeed = 1.0;
  let joySens = Number(localStorage.getItem('cdid_joy_sens') || '75');
  if (!Number.isFinite(joySens) || joySens < 30 || joySens > 100) joySens = 75;
  let altSpeed = Number(localStorage.getItem('cdid_alt_speed') || '1.0');
  if (!Number.isFinite(altSpeed) || altSpeed < 0.2 || altSpeed > 2.0) altSpeed = 1.0;
  let altSens = Number(localStorage.getItem('cdid_alt_sens') || '75');
  if (!Number.isFinite(altSens) || altSens < 20 || altSens > 100) altSens = 75;
  let gyroSens = Number(localStorage.getItem('cdid_gyro_sens') || '1.0');
  if (!Number.isFinite(gyroSens) || gyroSens < 0.4 || gyroSens > 2.5) gyroSens = 1.0;
  let gyroSmooth = Number(localStorage.getItem('cdid_gyro_smooth') || '0.30');
  if (!Number.isFinite(gyroSmooth) || gyroSmooth < 0.1 || gyroSmooth > 0.6) gyroSmooth = 0.30;
  let lastRollSwitchAt = 0;
  let lastRollReleaseAt = 0;
  let lastRollDir = null;
  let rollFlatSince = 0;
  let basePxPerRad = Number(localStorage.getItem('cdid_px_per_rad') || '360');
  if (!Number.isFinite(basePxPerRad) || basePxPerRad < 140 || basePxPerRad > 900) {
    basePxPerRad = 360;
  }
  let frameRect = null;
  let filteredYaw = 0;
  let filteredPitch = 0;
  let accDx = 0;
  let accDy = 0;
  let lastMotionTs = 0;
  let calStage = 0;
  let calTimers = [];
  let measurePitch = false;
  let measureRad = 0;
  let measureDy = 0;
  let neutralRollDeg = null;
  let latestRollDeg = 0;
  let targetRollDeg = 0;
  let virtualRollDeg = 0;
  let activeRollKey = null;
  let wasTilted = false;

  let joyKeys = new Set();
  let altKeys = new Set();
  let latestMedia = null;
  let previewImgBmp = null;
  let frameInFlight = false;
  let flashAlpha = 0;
  let dragPointerId = null;
  let dragLastX = 0;
  let dragLastY = 0;
  let pinchDist = null;
  let touchPoints = new Map();

  function sendJson(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(obj));
    }
  }

  function sendAction(action, aspect) {
    seq += 1;
    const msg = { v: 1, type: 'action', seq, ts: Date.now(), action };
    if (aspect) msg.aspect = aspect;
    sendJson(msg);
  }

  function updateStatusUi(st) {
    connected = Boolean(st.connected);
    const label = connected ? (rttMs >= 0 ? `Terhubung · ${rttMs}ms` : 'Terhubung') : 'Menghubungkan...';
    statusText.textContent = label;
    gateStatus.textContent = label;
    statusDot.className = connected ? 'dot is-ok' : 'dot is-warn';

    if (!connected) {
      focusText.textContent = '-';
      focusText.className = 'focus-text';
    } else if (st.roblox_focused) {
      focusText.textContent = 'Roblox';
      focusText.className = 'focus-text is-ok';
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

    if (st.last_media && (!latestMedia || st.last_media.id !== latestMedia.id)) {
      latestMedia = st.last_media;
      if (latestMedia.kind === 'photo') {
        galleryThumb.src = latestMedia.url;
        galleryThumb.classList.remove('hidden');
        galleryTag.textContent = '';
      } else {
        galleryThumb.classList.add('hidden');
        galleryTag.textContent = 'VID';
      }
    }
  }

  function resetMotionState() {
    filteredYaw = 0;
    filteredPitch = 0;
    accDx = 0;
    accDy = 0;
    lastMotionTs = 0;
    neutralRollDeg = latestRollDeg;
    targetRollDeg = 0;
    virtualRollDeg = 0;
    activeRollKey = null;
    lastRollDir = null;
    lastRollReleaseAt = 0;
    rollFlatSince = 0;
    wasTilted = false;
  }

  function connectWs() {
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
    ws = new WebSocket(`${proto}//${location.host}/ws`);
    ws.onopen = () => {
      seq = 0;
      sendJson({ v: 1, type: 'hello', client_id: clientId, auto_freecam: false, look_hold_rmb: true });
      updateStatusUi({ connected: true, roblox_focused: false, roblox_running: false });
    };
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.type === 'status') {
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
      updateStatusUi({ connected: false });
      setTimeout(connectWs, 1200);
    };
    ws.onerror = () => {
      try { ws.close(); } catch (_e) {}
    };
  }

  async function checkServerInfo() {
    try {
      const res = await fetch('/api/info', { cache: 'no-store' });
      if (!res.ok) return;
      const info = await res.json();
      if (!window.isSecureContext && info.https_enabled) {
        httpsJump.href = `https://${info.ip}:${info.https_port}`;
        httpsNotice.classList.remove('hidden');
      }
    } catch (_err) {
      // Ignore transient fetch failure.
    }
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

  window.addEventListener('devicemotion', (ev) => {
    if (!cineStarted || document.hidden || !ev.rotationRate) return;
    const now = performance.now();
    if (!lastMotionTs) {
      lastMotionTs = now;
      return;
    }
    const dt = Math.min(0.05, Math.max(0, (now - lastMotionTs) / 1000));
    lastMotionTs = now;

    // Browser rotationRate is deg/s; convert to rad/s and remap so phone UP -> camera UP (negative Win32 dy).
    const degToRad = Math.PI / 180;
    const rAlpha = (ev.rotationRate.alpha || 0) * degToRad;
    const rBeta = (ev.rotationRate.beta || 0) * degToRad;
    const angle = ((screenAngle() % 360) + 360) % 360;
    let yawRate = 0;
    let pitchRate = 0;
    if (angle === 0) {
      yawRate = -rBeta;
      pitchRate = -rAlpha;
    } else if (angle === 180) {
      yawRate = rBeta;
      pitchRate = rAlpha;
    } else if (angle === 270) {
      yawRate = -rAlpha;
      pitchRate = rBeta;
    } else {
      yawRate = rAlpha;
      pitchRate = -rBeta;
    }
    if (invertY) pitchRate = -pitchRate;

    if (calStage === 1) return;
    // Ultra-low deadzone so subtle micro-rotations register cleanly without jitter.
    const dz = 0.006;
    filteredYaw += gyroSmooth * (applyDeadzone(yawRate, dz) - filteredYaw);
    filteredPitch += gyroSmooth * (applyDeadzone(pitchRate, dz) - filteredPitch);
    const gain = basePxPerRad * gyroSens;
    const stepDy = filteredPitch * dt * gain;
    if (measurePitch) {
      measureRad += filteredPitch * dt;
      measureDy += stepDy;
    }
    accDx = Math.max(-120, Math.min(120, accDx + filteredYaw * dt * gain));
    accDy = Math.max(-120, Math.min(120, accDy + stepDy));
  }, { passive: true });

  // Sideways phone tilt drives cinematic roll (Z / C) with automatic level reset (R).
  window.addEventListener('deviceorientation', (ev) => {
    if (typeof ev.gamma !== 'number' || typeof ev.beta !== 'number') return;
    const angle = ((screenAngle() % 360) + 360) % 360;
    let rollDeg = 0;
    if (angle === 0) rollDeg = ev.gamma;
    else if (angle === 180) rollDeg = -ev.gamma;
    else if (angle === 90) rollDeg = ev.beta;
    else rollDeg = -ev.beta;

    latestRollDeg = rollDeg;
    if (!cineStarted || calStage === 1 || document.hidden) return;
    if (neutralRollDeg === null) neutralRollDeg = rollDeg;
    // Unrestricted roll angle, smooth steady HOLD (no pulsing), and anti-reversal hysteresis.
    let rel = rollDeg - neutralRollDeg;
    while (rel > 180) rel -= 360;
    while (rel < -180) rel += 360;
    targetRollDeg += 0.14 * (rel - targetRollDeg);

    const nowMs = performance.now();
    // Level reset only after holding phone flat (< 8 deg) for 450ms.
    if (Math.abs(targetRollDeg) < 8.0) {
      if (activeRollKey !== null) {
        activeRollKey = null;
        lastRollReleaseAt = nowMs;
      }
      if (wasTilted) {
        if (!rollFlatSince) rollFlatSince = nowMs;
        if (nowMs - rollFlatSince >= 450) {
          wasTilted = false;
          rollFlatSince = 0;
          virtualRollDeg = 0;
          lastRollDir = null;
          lastRollSwitchAt = nowMs;
          sendAction('reset_roll_r');
        }
      }
      return;
    }

    rollFlatSince = 0;
    // Wide 15 deg deadzone prevents slight hand sway from triggering Z or C.
    if (Math.abs(targetRollDeg) < 15.0) {
      if (activeRollKey !== null) {
        activeRollKey = null;
        lastRollReleaseAt = nowMs;
      }
      return;
    }

    wasTilted = true;
    const err = targetRollDeg - virtualRollDeg;
    const desiredDir = err > 10.0 ? 'C' : (err < -10.0 ? 'Z' : null);

    if (desiredDir === null) {
      if (activeRollKey !== null) {
        activeRollKey = null;
        lastRollReleaseAt = nowMs;
      }
      return;
    }

    // Prevent double-tap (which resets roll in CDID): enforce 750ms pause after any release.
    if (activeRollKey === null && lastRollReleaseAt > 0 && (nowMs - lastRollReleaseAt) < 750) {
      return;
    }

    // Never flip rapidly between Z and C (600ms cooldown prevents Z-C-Z spam).
    if (lastRollDir !== null && desiredDir !== lastRollDir && (nowMs - lastRollSwitchAt) < 600) {
      if (activeRollKey !== null) {
        activeRollKey = null;
        lastRollReleaseAt = nowMs;
      }
      return;
    }

    if (desiredDir !== lastRollDir) {
      lastRollDir = desiredDir;
      lastRollSwitchAt = nowMs;
    }
    activeRollKey = desiredDir;
    const step = desiredDir === 'C' ? 0.9 : -0.9;
    virtualRollDeg += step;
  }, { passive: true });

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      resetMotionState();
      joyKeys = new Set();
      altKeys = new Set();
      btnAltUp.classList.remove('is-active');
      btnAltDown.classList.remove('is-active');
    }
  });

  function renderZoomUi() {
    const mult = Math.min(4.0, Math.max(0.4, Math.pow(2, targetZoom / 6)));
    zoomReadout.textContent = `${mult.toFixed(1)}x`;
    if (zoomSlider) zoomSlider.value = String(targetZoom);
    lensBtns.forEach((btn) => {
      const step = Number(btn.dataset.step);
      btn.classList.toggle('is-active', Math.abs(targetZoom - step) < 1.2);
    });
  }

  function setMenuOpen(open) {
    menuPanel.classList.toggle('is-closed', !open);
    btnMenu.setAttribute('aria-expanded', open ? 'true' : 'false');
    btnMenu.classList.toggle('is-active', open);
    menuPanel.setAttribute('aria-hidden', open ? 'false' : 'true');
  }

  function renderSettingsUi() {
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
      calTitle.textContent = 'Kalibrasi 90°';
      calDesc.textContent = 'Menyapu kamera naik & turun...';
      btnCalNext.classList.add('hidden');
    } else if (calStage === 2) {
      calOverlay.classList.remove('hidden');
      calTitle.textContent = 'Kalibrasi 90° (1/2)';
      calDesc.textContent = 'Arahkan HP ke ATAS sampai mentok (+90°), lalu tekan Lanjut.';
      btnCalNext.textContent = 'Lanjut';
      btnCalNext.classList.remove('hidden');
    } else if (calStage === 3) {
      calOverlay.classList.remove('hidden');
      calTitle.textContent = 'Kalibrasi 90° (2/2)';
      calDesc.textContent = 'Arahkan HP ke BAWAH sampai mentok (-90°), lalu tekan Selesai.';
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

  speedSlider.addEventListener('input', () => {
    joySpeed = Number(speedSlider.value);
    localStorage.setItem('cdid_joy_speed', String(joySpeed));
    speedReadout.textContent = `${joySpeed.toFixed(1)}x`;
  });

  joySensSlider.addEventListener('input', () => {
    joySens = Number(joySensSlider.value);
    localStorage.setItem('cdid_joy_sens', String(joySens));
    joySensReadout.textContent = `${joySens}%`;
  });

  altSpeedSlider.addEventListener('input', () => {
    altSpeed = Number(altSpeedSlider.value);
    localStorage.setItem('cdid_alt_speed', String(altSpeed));
    altSpeedReadout.textContent = `${altSpeed.toFixed(1)}x`;
  });

  altSensSlider.addEventListener('input', () => {
    altSens = Number(altSensSlider.value);
    localStorage.setItem('cdid_alt_sens', String(altSens));
    altSensReadout.textContent = `${altSens}%`;
  });

  gyroSensSlider.addEventListener('input', () => {
    gyroSens = Number(gyroSensSlider.value);
    localStorage.setItem('cdid_gyro_sens', String(gyroSens));
    gyroSensReadout.textContent = `${gyroSens.toFixed(1)}x`;
  });

  gyroSmoothSlider.addEventListener('input', () => {
    gyroSmooth = Number(gyroSmoothSlider.value);
    localStorage.setItem('cdid_gyro_smooth', String(gyroSmooth));
    gyroSmoothReadout.textContent = gyroSmooth.toFixed(2);
  });

  // Controls
  btnStartCine.addEventListener('click', async () => {
    await requestMotionPermission();
    cineStarted = true;
    resetMotionState();
    gateOverlay.classList.add('is-hidden');
    targetZoom = 0;
    renderZoomUi();
    sendAction('start_cine');
    startCalibration();
  });

  btnFlipY.classList.toggle('is-active', invertY);
  btnFlipY.addEventListener('click', () => {
    invertY = !invertY;
    localStorage.setItem('cdid_invert_y', invertY ? '1' : '0');
    btnFlipY.classList.toggle('is-active', invertY);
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
      renderCalUi();
    }
  });

  btnCalSkip.addEventListener('click', () => {
    clearCalTimers();
    measurePitch = false;
    calStage = 0;
    renderCalUi();
  });

  btnReset.addEventListener('click', () => {
    resetMotionState();
    targetZoom = 0;
    renderZoomUi();
    sendAction('reset_cine');
  });

  btnStop.addEventListener('click', () => {
    setMenuOpen(false);
    clearCalTimers();
    resetMotionState();
    calStage = 0;
    renderCalUi();
    cineStarted = false;
    gateOverlay.classList.remove('is-hidden');
    sendAction('stop_cine');
  });

  btnAspect.addEventListener('click', () => {
    aspectIdx = (aspectIdx + 1) % ASPECTS.length;
    btnAspect.textContent = ASPECTS[aspectIdx];
  });

  btnGrid.addEventListener('click', () => {
    showGrid = !showGrid;
    btnGrid.classList.toggle('is-active', showGrid);
  });

  btnFull.addEventListener('click', () => {
    if (!document.fullscreenElement && document.documentElement.requestFullscreen) {
      document.documentElement.requestFullscreen().catch(() => {});
    } else if (document.fullscreenElement && document.exitFullscreen) {
      document.exitFullscreen().catch(() => {});
    }
  });

  if (zoomSlider) {
    zoomSlider.addEventListener('input', () => {
      targetZoom = Math.min(14, Math.max(-8, Number(zoomSlider.value)));
      renderZoomUi();
    });
  }

  lensBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      targetZoom = Math.min(14, Math.max(-8, Number(btn.dataset.step)));
      renderZoomUi();
    });
  });

  btnModePhoto.addEventListener('click', () => {
    isVideoMode = false;
    renderModeUi();
  });

  btnModeVideo.addEventListener('click', () => {
    isVideoMode = true;
    renderModeUi();
  });

  btnShutter.addEventListener('click', () => {
    const aspect = ASPECTS[aspectIdx];
    if (!isVideoMode) {
      flashAlpha = 0.85;
      sendAction('capture_photo', aspect);
    } else {
      // Wait for authoritative PC status instead of optimistically flipping recording state.
      if (recPending || btnShutter.disabled) return;
      recPending = true;
      btnShutter.disabled = true;
      btnShutter.classList.add('is-busy');
      if (recPendingTimer) clearTimeout(recPendingTimer);
      recPendingTimer = setTimeout(() => {
        recPending = false;
        btnShutter.disabled = false;
        btnShutter.classList.remove('is-busy');
      }, 4000);
      sendAction('toggle_video', aspect);
    }
  });

  btnGallery.addEventListener('click', () => {
    if (!latestMedia) return;
    previewName.textContent = latestMedia.name;
    btnDownload.href = `${latestMedia.url}?download=1`;
    btnDownload.setAttribute('download', latestMedia.name);
    if (latestMedia.kind === 'video') {
      previewImg.classList.add('hidden');
      previewVideo.classList.remove('hidden');
      previewVideo.src = latestMedia.url;
      previewVideo.play().catch(() => {});
    } else {
      previewVideo.pause();
      previewVideo.classList.add('hidden');
      previewImg.classList.remove('hidden');
      previewImg.src = latestMedia.url;
    }
    previewOverlay.classList.remove('hidden');
  });

  btnClosePreview.addEventListener('click', () => {
    previewVideo.pause();
    previewOverlay.classList.add('hidden');
  });

  // Virtual joystick (W/A/S/D)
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
    // Higher sensitivity lowers deadzone threshold so small thumb nudges respond immediately.
    const thRatio = 0.42 - ((joySens - 30) / 70) * 0.30;
    const th = maxR * thRatio;
    if (dy < -th) keys.add('W');
    if (dy > th) keys.add('S');
    if (dx < -th) keys.add('A');
    if (dx > th) keys.add('D');
    joyKeys = keys;
  }

  function resetJoystick() {
    joyPid = null;
    joystick.classList.remove('is-dragging');
    joyKnob.style.transform = 'translate(0px, 0px)';
    joyKeys = new Set();
  }

  joystick.addEventListener('pointerdown', (e) => {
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

  function bindAltButton(btn, key) {
    const down = (e) => {
      e.preventDefault();
      altKeys.add(key);
      btn.classList.add('is-active');
    };
    const up = () => {
      altKeys.delete(key);
      btn.classList.remove('is-active');
    };
    btn.addEventListener('pointerdown', down);
    btn.addEventListener('pointerup', up);
    btn.addEventListener('pointercancel', up);
    btn.addEventListener('pointerleave', up);
  }
  bindAltButton(btnAltUp, 'E');
  bindAltButton(btnAltDown, 'Q');

  // Touch drag look fallback + pinch-to-zoom on viewfinder
  canvas.addEventListener('pointerdown', (e) => {
    touchPoints.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (touchPoints.size === 1) {
      dragPointerId = e.pointerId;
      dragLastX = e.clientX;
      dragLastY = e.clientY;
    } else if (touchPoints.size === 2) {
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
      }
      pinchDist = dist;
    } else if (e.pointerId === dragPointerId && cineStarted && calStage !== 1) {
      const dx = e.clientX - dragLastX;
      const dy = e.clientY - dragLastY;
      dragLastX = e.clientX;
      dragLastY = e.clientY;
      accDx = Math.max(-120, Math.min(120, accDx + dx * 0.9));
      accDy = Math.max(-120, Math.min(120, accDy + dy * 0.9));
    }
  });
  const endTouch = (e) => {
    touchPoints.delete(e.pointerId);
    if (e.pointerId === dragPointerId) dragPointerId = null;
    if (touchPoints.size < 2) pinchDist = null;
  };
  canvas.addEventListener('pointerup', endTouch);
  canvas.addEventListener('pointercancel', endTouch);

  // 60Hz input loop + 1Hz ping RTT
  setInterval(() => {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    let zoomDelta = 0;
    zoomDiv = (zoomDiv + 1) & 1;
    if (zoomDiv === 0) {
      const t = Math.round(targetZoom);
      if (t !== sentZoom) {
        zoomDelta = t > sentZoom ? 1 : -1;
        sentZoom += zoomDelta;
      }
    }
    const dx = accDx;
    const dy = accDy;
    accDx = 0;
    accDy = 0;
    seq += 1;
    // Map continuous joystick and altitude sliders to LSHIFT slow/normal/fast + smooth duty cycles.
    const nowLoop = performance.now();
    const effectiveAlt = altSpeed * (altSens / 100);
    const hasAlt = altKeys.size > 0;
    const hasJoy = joyKeys.size > 0;
    const useSlow = (hasJoy && joySpeed < 0.7) || (hasAlt && effectiveAlt < 0.7);
    const useFast = (hasJoy && joySpeed > 1.35) || (hasAlt && effectiveAlt > 1.35);
    const speedMode = useSlow ? 'slow' : (useFast ? 'fast' : 'normal');
    const allowJoy = joySpeed >= 0.95 || ((nowLoop % 120) < Math.max(24, (joySpeed / 0.95) * 120));
    const allowAlt = effectiveAlt >= 0.95 || ((nowLoop % 120) < Math.max(18, (effectiveAlt / 0.95) * 120));
    const activeMove = [
      ...(allowJoy ? joyKeys : []),
      ...(allowAlt ? altKeys : []),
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
      // Keep RMB steadily held while cine mode is active so camera never flickers/snaps.
      gyro_on: cineStarted && calStage !== 1 && !document.hidden,
      speed: speedMode,
      look_hold_rmb: true,
      zoom_delta: zoomDelta,
    });
  }, 16);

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

  // Preview polling loop (~18 FPS)
  function pollFrame() {
    if (cineStarted && !frameInFlight) {
      frameInFlight = true;
      const img = new Image();
      img.onload = () => {
        previewImgBmp = img;
        frameInFlight = false;
      };
      img.onerror = () => {
        frameInFlight = false;
      };
      img.src = `/frame.jpg?t=${Date.now()}`;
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

    if (previewImgBmp && previewImgBmp.naturalWidth > 0) {
      const iw = previewImgBmp.naturalWidth;
      const ih = previewImgBmp.naturalHeight;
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
      ctx.drawImage(previewImgBmp, sx, sy, sw, sh, fx, fy, fw, fh);
    } else {
      ctx.fillStyle = '#141619';
      ctx.fillRect(fx, fy, fw, fh);
    }

    ctx.fillStyle = 'rgba(13, 14, 16, 0.72)';
    ctx.fillRect(0, 0, w, fy);
    ctx.fillRect(0, fy + fh, w, h - (fy + fh));
    ctx.fillRect(0, fy, fx, fh);
    ctx.fillRect(fx + fw, fy, w - (fx + fw), fh);

    if (showGrid) {
      ctx.strokeStyle = 'rgba(248, 250, 252, 0.2)';
      ctx.lineWidth = 1;
      for (let i = 1; i <= 2; i += 1) {
        const gx = fx + (fw * i) / 3;
        const gy = fy + (fh * i) / 3;
        ctx.beginPath();
        ctx.moveTo(gx, fy);
        ctx.lineTo(gx, fy + fh);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(fx, gy);
        ctx.lineTo(fx + fw, gy);
        ctx.stroke();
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

  btnAspect.textContent = ASPECTS[aspectIdx];
  renderSettingsUi();
  renderZoomUi();
  renderModeUi();
  checkServerInfo();
  connectWs();
  pollFrame();
  requestAnimationFrame(drawViewfinder);
})();
