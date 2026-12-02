/**
 * Motor de Audio Táctico y Música Dinámica - Navy Fighter 3D
 * Genera música de menú, música de combate y efectos (explosión, hundimiento, agua, sonar)
 * mediante Web Audio API, sincronizado con las opciones guardadas en localStorage.
 */
(function () {
  const STORAGE_KEY = "navy_fighter_opciones";
  const DEFAULTS = {
    sonidoActivo: true,
    volumenSfx: 80,
    musicaActiva: true,
    volumenMusica: 45,
    sonarActivo: true,
    calidad3d: "alta",
    vibracionCamara: true,
    animacionesBomba: true,
    coordenadas: true,
  };

  function obtenerConfig() {
    try {
      const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
      return { ...DEFAULTS, ...raw };
    } catch {
      return { ...DEFAULTS };
    }
  }

  function guardarConfig(parcial) {
    const actual = { ...obtenerConfig(), ...parcial };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(actual));
    window.NavyOpciones = actual;
    return actual;
  }

  class NavyAudioEngine {
    constructor() {
      this.ctx = null;
      this.noiseBuffer = null;
      this.musicTimer = null;
      this.modoMusicaActual = null; // "menu" | "combate" | null
      this.pasoMusica = 0;
      this.audioDesbloqueado = false;
      this.bitacoraVista = new Set();
      this.bitacoraInicializada = false;
      this.estadoAnterior = null;
    }

    asegurarContexto() {
      if (!this.ctx) {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return null;
        this.ctx = new AudioCtx();
        this._crearNoiseBuffer();
      }
      if (this.ctx.state === "suspended") {
        this.ctx.resume().catch(() => {});
      }
      return this.ctx;
    }

    _crearNoiseBuffer() {
      if (!this.ctx) return;
      const sampleRate = this.ctx.sampleRate;
      const length = sampleRate * 2;
      const buffer = this.ctx.createBuffer(1, length, sampleRate);
      const data = buffer.getChannelData(0);
      for (let i = 0; i < length; i++) {
        data[i] = Math.random() * 2 - 1;
      }
      this.noiseBuffer = buffer;
    }

    _volumenSfx(factor = 1) {
      const cfg = obtenerConfig();
      if (!cfg.sonidoActivo) return 0;
      return Math.max(0, Math.min(1, (Number(cfg.volumenSfx) / 100) * factor));
    }

    _volumenMusica(factor = 1) {
      const cfg = obtenerConfig();
      if (!cfg.musicaActiva) return 0;
      return Math.max(0, Math.min(1, (Number(cfg.volumenMusica) / 100) * factor));
    }

    // --- EFECTO 1: LANZAMIENTO DE CAÑÓN ---
    disparo() {
      const vol = this._volumenSfx(0.35);
      if (vol <= 0) return;
      const ctx = this.asegurarContexto();
      if (!ctx) return;

      const t = ctx.currentTime;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(210, t);
      osc.frequency.exponentialRampToValueAtTime(55, t + 0.16);

      gain.gain.setValueAtTime(vol, t);
      gain.gain.exponentialRampToValueAtTime(0.001, t + 0.18);

      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(t);
      osc.stop(t + 0.19);
    }

    // --- EFECTO 2: EXPLOSIÓN AL IMPACTAR UN BARCO ---
    explosion() {
      const vol = this._volumenSfx(0.75);
      if (vol <= 0) return;
      const ctx = this.asegurarContexto();
      if (!ctx) return;

      const t = ctx.currentTime;

      // 1. Golpe grave sub-bass
      const sub = ctx.createOscillator();
      const subGain = ctx.createGain();
      sub.type = "sine";
      sub.frequency.setValueAtTime(140, t);
      sub.frequency.exponentialRampToValueAtTime(28, t + 0.55);
      subGain.gain.setValueAtTime(vol * 0.95, t);
      subGain.gain.exponentialRampToValueAtTime(0.001, t + 0.58);
      sub.connect(subGain);
      subGain.connect(ctx.destination);
      sub.start(t);
      sub.stop(t + 0.6);

      // 2. Estallido de ruido filtrado (detonación)
      if (this.noiseBuffer) {
        const noise = ctx.createBufferSource();
        noise.buffer = this.noiseBuffer;

        const filter = ctx.createBiquadFilter();
        filter.type = "lowpass";
        filter.frequency.setValueAtTime(1900, t);
        filter.frequency.exponentialRampToValueAtTime(130, t + 0.72);

        const nGain = ctx.createGain();
        nGain.gain.setValueAtTime(vol * 0.85, t);
        nGain.gain.exponentialRampToValueAtTime(0.001, t + 0.75);

        noise.connect(filter);
        filter.connect(nGain);
        nGain.connect(ctx.destination);
        noise.start(t);
        noise.stop(t + 0.78);
      }

      // 3. Crujido metálico del casco
      const metal = ctx.createOscillator();
      const mGain = ctx.createGain();
      metal.type = "sawtooth";
      metal.frequency.setValueAtTime(98, t);
      metal.frequency.exponentialRampToValueAtTime(42, t + 0.28);
      mGain.gain.setValueAtTime(vol * 0.4, t);
      mGain.gain.exponentialRampToValueAtTime(0.001, t + 0.3);
      metal.connect(mGain);
      mGain.connect(ctx.destination);
      metal.start(t);
      metal.stop(t + 0.32);
    }

    // --- EFECTO 3: HUNDIMIENTO DE BARCO (DOBLE EXPLOSIÓN + SIRENA GRAVE) ---
    hundido() {
      this.explosion();
      const vol = this._volumenSfx(0.7);
      if (vol <= 0) return;
      const ctx = this.asegurarContexto();
      if (!ctx) return;

      setTimeout(() => this.explosion(), 210);

      const t = ctx.currentTime + 0.15;
      const horn = ctx.createOscillator();
      const hGain = ctx.createGain();
      horn.type = "sawtooth";
      horn.frequency.setValueAtTime(74, t);
      horn.frequency.linearRampToValueAtTime(52, t + 0.9);

      const lp = ctx.createBiquadFilter();
      lp.type = "lowpass";
      lp.frequency.setValueAtTime(260, t);

      hGain.gain.setValueAtTime(0.001, t);
      hGain.gain.linearRampToValueAtTime(vol * 0.42, t + 0.15);
      hGain.gain.exponentialRampToValueAtTime(0.001, t + 0.95);

      horn.connect(lp);
      lp.connect(hGain);
      hGain.connect(ctx.destination);
      horn.start(t);
      horn.stop(t + 1.0);
    }

    // --- EFECTO 4: CHAPUZÓN DE AGUA AL FALLAR ---
    agua() {
      const vol = this._volumenSfx(0.65);
      if (vol <= 0) return;
      const ctx = this.asegurarContexto();
      if (!ctx) return;

      const t = ctx.currentTime;

      // 1. Salpicadura de espuma (ruido bandpass)
      if (this.noiseBuffer) {
        const splash = ctx.createBufferSource();
        splash.buffer = this.noiseBuffer;

        const bp = ctx.createBiquadFilter();
        bp.type = "bandpass";
        bp.Q.setValueAtTime(1.4, t);
        bp.frequency.setValueAtTime(1150, t);
        bp.frequency.exponentialRampToValueAtTime(340, t + 0.46);

        const sGain = ctx.createGain();
        sGain.gain.setValueAtTime(0.01, t);
        sGain.gain.linearRampToValueAtTime(vol * 0.75, t + 0.04);
        sGain.gain.exponentialRampToValueAtTime(0.001, t + 0.48);

        splash.connect(bp);
        bp.connect(sGain);
        sGain.connect(ctx.destination);
        splash.start(t);
        splash.stop(t + 0.5);
      }

      // 2. Burbujas / gotas de agua ("bloop" ascendente)
      [0.06, 0.17].forEach((offset, idx) => {
        const drop = ctx.createOscillator();
        const dGain = ctx.createGain();
        const baseFreq = idx === 0 ? 290 : 380;
        drop.type = "sine";
        drop.frequency.setValueAtTime(baseFreq, t + offset);
        drop.frequency.exponentialRampToValueAtTime(baseFreq * 1.95, t + offset + 0.14);

        dGain.gain.setValueAtTime(vol * 0.45, t + offset);
        dGain.gain.exponentialRampToValueAtTime(0.001, t + offset + 0.16);

        drop.connect(dGain);
        dGain.connect(ctx.destination);
        drop.start(t + offset);
        drop.stop(t + offset + 0.17);
      });
    }

    // --- EFECTO 5: SONAR TÁCTICO ---
    sonar(forzar = false) {
      const cfg = obtenerConfig();
      if (!forzar && !cfg.sonarActivo) return;
      const vol = this._volumenSfx(0.32);
      if (vol <= 0) return;
      const ctx = this.asegurarContexto();
      if (!ctx) return;

      const t = ctx.currentTime;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(980, t);
      osc.frequency.exponentialRampToValueAtTime(1380, t + 0.22);

      gain.gain.setValueAtTime(vol, t);
      gain.gain.exponentialRampToValueAtTime(0.001, t + 0.35);

      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(t);
      osc.stop(t + 0.36);
    }

    // --- FANFARRIA VICTORIA / DERROTA ---
    victoria() {
      const vol = this._volumenSfx(0.45);
      if (vol <= 0) return;
      const ctx = this.asegurarContexto();
      if (!ctx) return;

      const notas = [293.66, 369.99, 440.0, 587.33]; // D4, F#4, A4, D5
      notas.forEach((freq, i) => {
        const t = ctx.currentTime + i * 0.13;
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "triangle";
        osc.frequency.setValueAtTime(freq, t);
        gain.gain.setValueAtTime(vol, t);
        gain.gain.exponentialRampToValueAtTime(0.001, t + 0.45);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(t);
        osc.stop(t + 0.48);
      });
    }

    derrota() {
      const vol = this._volumenSfx(0.42);
      if (vol <= 0) return;
      const ctx = this.asegurarContexto();
      if (!ctx) return;

      const notas = [293.66, 261.63, 220.0, 146.83];
      notas.forEach((freq, i) => {
        const t = ctx.currentTime + i * 0.18;
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(freq, t);
        gain.gain.setValueAtTime(vol * 0.7, t);
        gain.gain.exponentialRampToValueAtTime(0.001, t + 0.5);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(t);
        osc.stop(t + 0.52);
      });
    }

    // --- MÚSICA DE FONDO (MENÚ Y COMBATE) ---
    detenerMusica() {
      if (this.musicTimer) {
        clearInterval(this.musicTimer);
        this.musicTimer = null;
      }
      this.modoMusicaActual = null;
    }

    iniciarMusica(modo) {
      if (this.modoMusicaActual === modo && this.musicTimer) return;
      this.detenerMusica();
      this.modoMusicaActual = modo;
      this.pasoMusica = 0;

      if (modo === "combate") {
        // Ritmo táctico de batalla (cada 260 ms ~ 115 BPM)
        const lineaBajo = [73.42, 73.42, 87.31, 98.0, 110.0, 98.0, 87.31, 65.41]; // D2..C2
        const arpegio = [293.66, 349.23, 440.0, 523.25, 440.0, 349.23, 329.63, 261.63];

        const tickCombate = () => {
          const vol = this._volumenMusica(0.24);
          if (vol <= 0) return;
          const ctx = this.asegurarContexto();
          if (!ctx || ctx.state !== "running") return;

          const t = ctx.currentTime;
          const idx = this.pasoMusica % lineaBajo.length;

          // Bajo pulsante
          const bass = ctx.createOscillator();
          const bGain = ctx.createGain();
          const lp = ctx.createBiquadFilter();
          lp.type = "lowpass";
          lp.frequency.setValueAtTime(320, t);

          bass.type = "sawtooth";
          bass.frequency.setValueAtTime(lineaBajo[idx], t);
          bGain.gain.setValueAtTime(vol, t);
          bGain.gain.exponentialRampToValueAtTime(0.001, t + 0.23);

          bass.connect(lp);
          lp.connect(bGain);
          bGain.connect(ctx.destination);
          bass.start(t);
          bass.stop(t + 0.24);

          // Melodía táctica cada 2 pasos
          if (this.pasoMusica % 2 === 0) {
            const lead = ctx.createOscillator();
            const lGain = ctx.createGain();
            lead.type = "triangle";
            lead.frequency.setValueAtTime(arpegio[idx], t);
            lGain.gain.setValueAtTime(vol * 0.55, t);
            lGain.gain.exponentialRampToValueAtTime(0.001, t + 0.42);
            lead.connect(lGain);
            lGain.connect(ctx.destination);
            lead.start(t);
            lead.stop(t + 0.44);
          }

          this.pasoMusica++;
        };

        tickCombate();
        this.musicTimer = setInterval(tickCombate, 260);
      } else {
        // Música atmosférica naval para el menú (acordes cada 1.6s)
        const acordes = [
          [146.83, 220.0, 261.63, 329.63], // Dm9
          [116.54, 174.61, 220.0, 293.66], // BbMaj7
          [98.0, 146.83, 196.0, 261.63],   // Gm7
          [110.0, 164.81, 220.0, 277.18],  // A7
        ];

        const tickMenu = () => {
          const vol = this._volumenMusica(0.2);
          if (vol <= 0) return;
          const ctx = this.asegurarContexto();
          if (!ctx || ctx.state !== "running") return;

          const t = ctx.currentTime;
          const acorde = acordes[this.pasoMusica % acordes.length];

          acorde.forEach((freq) => {
            const pad = ctx.createOscillator();
            const pGain = ctx.createGain();
            pad.type = "sine";
            pad.frequency.setValueAtTime(freq, t);

            pGain.gain.setValueAtTime(0.001, t);
            pGain.gain.linearRampToValueAtTime(vol * 0.42, t + 0.35);
            pGain.gain.exponentialRampToValueAtTime(0.001, t + 1.55);

            pad.connect(pGain);
            pGain.connect(ctx.destination);
            pad.start(t);
            pad.stop(t + 1.58);
          });

          // Destello sutil de sonar cada 2 acordes
          if (this.pasoMusica % 2 === 1 && obtenerConfig().sonarActivo) {
            const ping = ctx.createOscillator();
            const pingGain = ctx.createGain();
            ping.type = "sine";
            ping.frequency.setValueAtTime(880, t + 0.2);
            pingGain.gain.setValueAtTime(vol * 0.22, t + 0.2);
            pingGain.gain.exponentialRampToValueAtTime(0.001, t + 0.65);
            ping.connect(pingGain);
            pingGain.connect(ctx.destination);
            ping.start(t + 0.2);
            ping.stop(t + 0.68);
          }

          this.pasoMusica++;
        };

        tickMenu();
        this.musicTimer = setInterval(tickMenu, 1600);
      }
    }

    procesarEventosBitacora(bitacora, estadoSala, ganadorId) {
      if (!Array.isArray(bitacora)) return;

      // En la primera carga de la sala solo registramos los eventos previos sin sonar
      if (!this.bitacoraInicializada) {
        bitacora.forEach((linea) => this.bitacoraVista.add(linea));
        this.bitacoraInicializada = true;
        this.estadoAnterior = estadoSala;
        return;
      }

      const nuevas = bitacora.filter((linea) => !this.bitacoraVista.has(linea));
      nuevas.forEach((linea) => {
        this.bitacoraVista.add(linea);
        const upper = linea.toUpperCase();
        if (upper.includes("HUNDIDO")) {
          this.hundido();
        } else if (upper.includes("IMPACTO")) {
          this.explosion();
        } else if (upper.includes("AGUA")) {
          this.agua();
        }
      });

      if (estadoSala === "FINALIZADO" && this.estadoAnterior !== "FINALIZADO") {
        const miId = typeof JUGADOR_ID !== "undefined" ? Number(JUGADOR_ID) : null;
        if (miId && ganadorId && Number(ganadorId) === miId) {
          setTimeout(() => this.victoria(), 450);
        } else if (miId && ganadorId) {
          setTimeout(() => this.derrota(), 450);
        }
      }
      this.estadoAnterior = estadoSala;
    }
  }

  const audio = new NavyAudioEngine();
  window.NavyAudio = audio;
  window.NavyOpciones = obtenerConfig();

  // --- INTERCEPTOR AUTOMÁTICO DE DISPAROS Y ESTADO EN SALA ---
  const fetchOriginal = window.fetch.bind(window);
  window.fetch = async function (...args) {
    const respuesta = await fetchOriginal(...args);
    try {
      const url = typeof args[0] === "string" ? args[0] : (args[0]?.url || "");

      if (url.includes("/disparar") && respuesta.ok) {
        const clon = respuesta.clone();
        const data = await clon.json();
        const res = data?.disparo?.resultado;

        // Marcar bitácora actualizada para no duplicar sonido en el siguiente polling
        if (Array.isArray(data?.estado_sala?.bitacora)) {
          data.estado_sala.bitacora.forEach((l) => audio.bitacoraVista.add(l));
          audio.bitacoraInicializada = true;
        }

        audio.disparo();
        setTimeout(() => {
          if (res === "HUNDIDO") audio.hundido();
          else if (res === "IMPACTO") audio.explosion();
          else if (res === "AGUA") audio.agua();

          if (data?.estado_sala?.estado === "FINALIZADO") {
            setTimeout(() => audio.victoria(), 500);
          }
        }, 180);
      } else if (url.includes("/estado") && respuesta.ok) {
        const clon = respuesta.clone();
        const data = await clon.json();
        audio.procesarEventosBitacora(data?.bitacora, data?.estado, data?.ganador_id);
      }
    } catch {
      // No interrumpir flujo si la respuesta no es JSON
    }
    return respuesta;
  };

  // --- INICIO AUTOMÁTICO DE MÚSICA SEGÚN PANTALLA + BOTÓN FLOTANTE ---
  function modoSegunPagina() {
    const page = document.body?.dataset?.page || "lobby";
    return page === "sala" ? "combate" : "menu";
  }

  function actualizarBotonFlotante(btn) {
    const cfg = obtenerConfig();
    const activo = cfg.musicaActiva || cfg.sonidoActivo;
    btn.textContent = activo ? "🔊 Audio: ON" : "🔇 Audio: OFF";
    btn.style.borderColor = activo ? "rgba(56,189,248,0.55)" : "rgba(248,113,113,0.55)";
  }

  document.addEventListener("DOMContentLoaded", () => {
    const modo = modoSegunPagina();

    // Botón discreto en esquina inferior izquierda para silenciar/activar rápido
    const btn = document.createElement("button");
    btn.type = "button";
    btn.setAttribute("aria-label", "Alternar música y sonido");
    btn.style.cssText = [
      "position: fixed",
      "left: 14px",
      "bottom: 14px",
      "z-index: 9990",
      "background: rgba(15, 23, 42, 0.88)",
      "color: #f8fafc",
      "border: 1px solid rgba(56, 189, 248, 0.5)",
      "border-radius: 999px",
      "padding: 0.42rem 0.85rem",
      "font-size: 0.78rem",
      "font-weight: 700",
      "cursor: pointer",
      "backdrop-filter: blur(6px)",
      "box-shadow: 0 4px 16px rgba(0,0,0,0.4)",
    ].join(";");
    actualizarBotonFlotante(btn);

    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const cfg = obtenerConfig();
      const nuevoEstado = !(cfg.musicaActiva || cfg.sonidoActivo);
      guardarConfig({ musicaActiva: nuevoEstado, sonidoActivo: nuevoEstado });
      actualizarBotonFlotante(btn);
      if (nuevoEstado) {
        audio.asegurarContexto();
        audio.iniciarMusica(modo);
      } else {
        audio.detenerMusica();
      }
    });

    document.body.appendChild(btn);

    // Desbloquear Web Audio en la primera interacción del usuario (política de navegadores)
    const desbloquear = () => {
      if (!audio.audioDesbloqueado) {
        audio.audioDesbloqueado = true;
        audio.asegurarContexto();
        if (obtenerConfig().musicaActiva) {
          audio.iniciarMusica(modo);
        }
      }
    };
    ["pointerdown", "keydown", "click"].forEach((ev) => {
      window.addEventListener(ev, desbloquear, { once: true });
    });

    // Intentar iniciar de inmediato si el navegador lo permite
    if (obtenerConfig().musicaActiva) {
      audio.iniciarMusica(modo);
    }
  });

  window.addEventListener("beforeunload", () => audio.detenerMusica());
})();