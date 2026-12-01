const TAMANOS_BARCO = {
  portaaviones: 4,
  acorazado: 3,
  submarino: 3,
  destructor: 2,
};

let estadoActual = null;
let orientacion = "H";
let colaBarcosPorUbicar = [];
let ubicacionesManuales = [];
let vista3DActiva = true;
let primeraCargaLista = false;
let ultimoHashTableros = "";
let barcosEquipadosActual = {
  destructor: "clasico",
  submarino: "clasico",
  acorazado: "clasico",
  portaaviones: "clasico",
};
let efectoBombaActual = "clasica";
let disparoEnProgreso = false;

const ICONOS_BOMBA = {
  clasica: "💣",
  bomba_plasma: "⚡",
  bomba_meteorito: "☄️",
  bomba_hielo: "❄️",
  bomba_arcoiris: "🎆",
};

function notificar(msg, tipo = "info") {
  if (typeof window.mostrarToast === "function") {
    window.mostrarToast(msg, tipo);
  } else {
    alert(msg);
  }
}

function alternarOrientacion() {
  orientacion = orientacion === "H" ? "V" : "H";
  document.getElementById("orientacion-label").textContent =
    orientacion === "H" ? "Horizontal (H)" : "Vertical (V)";
  notificar(`Orientación: ${orientacion === "H" ? "Horizontal" : "Vertical"}`, "info");
}

function alternarVista3D() {
  vista3DActiva = !vista3DActiva;
  const stages = document.querySelectorAll(".board-stage");
  stages.forEach((st) => st.classList.toggle("mode-3d", vista3DActiva));
  const btn = document.getElementById("btn-toggle-3d");
  if (btn) {
    btn.textContent = vista3DActiva ? "🧊 Vista 3D: ON" : "📐 Vista Plana";
  }
  if (estadoActual) {
    ultimoHashTableros = "";
    renderizarTableros(estadoActual);
  }
}

async function copiarEnlaceInvitacion() {
  const url = `${window.location.origin}/jugar?sala=${CODIGO_SALA}`;
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(url);
    } else {
      const ta = document.createElement("textarea");
      ta.value = url;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    notificar(`Enlace copiado: ${url}`, "success");
  } catch (err) {
    prompt("Copia este enlace y compártelo con tu rival:", url);
  }
}

function inicializarColaBarcos(configBarcos) {
  if (colaBarcosPorUbicar.length > 0 || ubicacionesManuales.length > 0) return;
  configBarcos.forEach((item) => {
    for (let i = 0; i < item.cantidad; i++) {
      colaBarcosPorUbicar.push({
        tipo: item.tipo,
        tamano: TAMANOS_BARCO[item.tipo] || 2,
      });
    }
  });
  actualizarTextoDespliegue();
}

function reiniciarDespliegueManual() {
  if (!estadoActual || estadoActual.estado !== "DESPLIEGUE" || estadoActual.flota_lista) return;
  colaBarcosPorUbicar = [];
  ubicacionesManuales = [];
  inicializarColaBarcos(estadoActual.config_barcos);
  renderizarTableros(estadoActual);
  notificar("Tablero de despliegue limpiado.", "info");
}

function actualizarTextoDespliegue() {
  const lbl = document.getElementById("instruccion-despliegue");
  const btn = document.getElementById("btn-confirmar-flota");
  if (colaBarcosPorUbicar.length > 0) {
    const sig = colaBarcosPorUbicar[0];
    lbl.textContent = `Ubica tu ${sig.tipo.toUpperCase()} (${sig.tamano} casillas) en "Tu Flota 3D". Pulsa R para rotar.`;
    btn.disabled = true;
  } else {
    lbl.textContent = "¡Flota lista! Haz clic en 'Confirmar Flota' para iniciar el combate.";
    btn.disabled = false;
  }
}

function obtenerOcupadasManuales() {
  const ocupadas = new Set();
  ubicacionesManuales.forEach((u) => {
    for (let i = 0; i < u.tamano; i++) {
      const r = u.fila + (u.orientacion === "V" ? i : 0);
      const c = u.col + (u.orientacion === "H" ? i : 0);
      ocupadas.add(`${r},${c}`);
    }
  });
  return ocupadas;
}

function calcularPrevisualizacion(fila, col) {
  if (!estadoActual || colaBarcosPorUbicar.length === 0) return { coords: [], valido: false };
  const barco = colaBarcosPorUbicar[0];
  const n = estadoActual.tamano_tablero;
  const ocupadas = obtenerOcupadasManuales();
  const coords = [];
  let valido = true;

  for (let i = 0; i < barco.tamano; i++) {
    const r = fila + (orientacion === "V" ? i : 0);
    const c = col + (orientacion === "H" ? i : 0);
    if (r >= n || c >= n) {
      valido = false;
    } else {
      coords.push([r, c]);
      if (ocupadas.has(`${r},${c}`)) valido = false;
    }
  }
  return { coords, valido };
}

function limpiarPrevisualizacion() {
  document
    .querySelectorAll("#tablero-propio .cell-preview-ok, #tablero-propio .cell-preview-bad")
    .forEach((el) => el.classList.remove("cell-preview-ok", "cell-preview-bad"));
}

function aplicarPrevisualizacion(fila, col) {
  limpiarPrevisualizacion();
  if (!estadoActual || estadoActual.estado !== "DESPLIEGUE" || estadoActual.flota_lista) return;
  const { coords, valido } = calcularPrevisualizacion(fila, col);
  const cls = valido ? "cell-preview-ok" : "cell-preview-bad";
  coords.forEach(([r, c]) => {
    const el = document.querySelector(`#tablero-propio .cell[data-r="${r}"][data-c="${c}"]`);
    if (el) el.classList.add(cls);
  });
}

function manejarClicDespliegue(fila, col) {
  if (!estadoActual || estadoActual.estado !== "DESPLIEGUE" || estadoActual.flota_lista) return;
  if (colaBarcosPorUbicar.length === 0) return;

  const barco = colaBarcosPorUbicar[0];
  const n = estadoActual.tamano_tablero;
  const coords = [];

  for (let i = 0; i < barco.tamano; i++) {
    const r = fila + (orientacion === "V" ? i : 0);
    const c = col + (orientacion === "H" ? i : 0);
    if (r >= n || c >= n) return notificar("El barco se sale del tablero.", "warning");
    coords.push(`${r},${c}`);
  }

  const ocupadas = obtenerOcupadasManuales();
  if (coords.some((c) => ocupadas.has(c))) {
    return notificar("Esa posición se cruza con otro barco.", "warning");
  }

  ubicacionesManuales.push({
    tipo: barco.tipo,
    tamano: barco.tamano,
    fila,
    col,
    orientacion,
  });
  colaBarcosPorUbicar.shift();
  actualizarTextoDespliegue();
  renderizarTableros(estadoActual);
}

async function confirmarDespliegueManual() {
  const res = await fetch(`/api/salas/${CODIGO_SALA}/desplegar`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ jugador_id: JUGADOR_ID, ubicaciones: ubicacionesManuales }),
  });
  const data = await res.json();
  if (!res.ok) return notificar(data.error, "error");
  estadoActual = data;
  notificar("¡Flota desplegada y lista para el combate!", "success");
  renderizarTodo(data);
}

async function despliegueAleatorio() {
  const res = await fetch(`/api/salas/${CODIGO_SALA}/desplegar`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ jugador_id: JUGADOR_ID, ubicaciones: null }),
  });
  const data = await res.json();
  if (!res.ok) return notificar(data.error, "error");
  estadoActual = data;
  notificar("Flota posicionada automáticamente en 3D.", "success");
  renderizarTodo(data);
}

function lanzarAnimacionBomba(fila, col, efecto) {
  return new Promise((resolve) => {
    const cell = document.querySelector(`#tablero-rival .cell[data-r="${fila}"][data-c="${col}"]`);
    if (!cell) return resolve();

    const proj = document.createElement("div");
    proj.className = `bomb-drop bomb-${efecto}`;
    proj.textContent = ICONOS_BOMBA[efecto] || "💣";
    cell.appendChild(proj);

    setTimeout(() => {
      proj.remove();
      const ring = document.createElement("div");
      ring.className = `bomb-impact impact-${efecto}`;
      cell.appendChild(ring);
      setTimeout(() => {
        ring.remove();
        resolve();
      }, 260);
    }, 340);
  });
}

function mostrarFlotanteMonedas(cantidad) {
  const wrap = document.getElementById("sala-monedas-wrap");
  if (!wrap || !cantidad) return;
  const pop = document.createElement("span");
  pop.className = "coin-float-pop";
  pop.textContent = `+${cantidad} 🪙`;
  wrap.appendChild(pop);
  setTimeout(() => pop.remove(), 1200);
}

async function disparar(fila, col) {
  if (!estadoActual || estadoActual.estado !== "EN_CURSO" || !estadoActual.es_mi_turno || disparoEnProgreso) return;
  disparoEnProgreso = true;

  try {
    const animPromesa = lanzarAnimacionBomba(fila, col, efectoBombaActual);
    const fetchPromesa = fetch(`/api/salas/${CODIGO_SALA}/disparar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jugador_id: JUGADOR_ID, fila, col }),
    });

    const [_, res] = await Promise.all([animPromesa, fetchPromesa]);
    const data = await res.json();
    if (!res.ok) return notificar(data.error, "error");

    if (data.disparo) {
      if (data.disparo.resultado === "HUNDIDO") {
        notificar(`💥 ¡HUNDISTE UN ${data.disparo.barco.toUpperCase()}!`, "success");
      } else if (data.disparo.resultado === "IMPACTO") {
        notificar("🔥 ¡IMPACTO DIRECTO EN BARCO ENEMIGO!", "warning");
      }
    }
    estadoActual = {
      ...data.estado_sala,
      barcos_equipados: barcosEquipadosActual,
      efecto_bomba: efectoBombaActual,
    };
    ultimoHashTableros = "";
    renderizarTodo(estadoActual);
  } finally {
    disparoEnProgreso = false;
  }
}

let salidaYaNotificada = false;

async function salirDeSala() {
  salidaYaNotificada = true;
  if (typeof window.mostrarPantallaCarga === "function") {
    window.mostrarPantallaCarga("Devolviéndose a la sala...");
  }
  try {
    await fetch(`/api/salas/${CODIGO_SALA}/salir`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jugador_id: JUGADOR_ID }),
      keepalive: true,
    });
  } catch (err) {
    console.error(err);
  }
  window.location.href = `/jugar?jugador_id=${JUGADOR_ID}`;
}

window.addEventListener("pagehide", () => {
  if (salidaYaNotificada) return;
  salidaYaNotificada = true;
  if (navigator.sendBeacon) {
    navigator.sendBeacon(`/api/salas/${CODIGO_SALA}/salir?jugador_id=${JUGADOR_ID}`);
  }
});

async function guardarPartida() {
  const res = await fetch(`/api/salas/${CODIGO_SALA}/guardar`, { method: "POST" });
  const data = await res.json();
  notificar(data.mensaje || data.error, res.ok ? "success" : "error");
}

/* ---------- Construcción de Bloques 3D con Altura Real ---------- */
function crearBloqueBarco3D({ tipo = "destructor", tocado = false, hundido = false, esPase = false }) {
  const bloque = document.createElement("div");
  bloque.className = `ship-3d ship-tipo-${tipo}`;
  if (esPase) bloque.classList.add("ship-pase-elite");
  if (tocado) bloque.classList.add("ship-tocado");
  if (hundido) bloque.classList.add("ship-hundido");

  const shadow = document.createElement("div");
  shadow.className = "ship-shadow";

  const front = document.createElement("div");
  front.className = "ship-front";

  const left = document.createElement("div");
  left.className = "ship-left";

  const right = document.createElement("div");
  right.className = "ship-right";

  const top = document.createElement("div");
  top.className = "ship-top";

  if (hundido) {
    const icon = document.createElement("span");
    icon.className = "hit-emblem";
    icon.textContent = "☠️";
    top.appendChild(icon);
  } else if (tocado) {
    const icon = document.createElement("span");
    icon.className = "hit-emblem";
    icon.textContent = "💥";
    top.appendChild(icon);
  } else {
    const bridge = document.createElement("div");
    bridge.className = "ship-bridge";
    top.appendChild(bridge);
  }

  bloque.append(shadow, front, left, right, top);
  return bloque;
}

function construirMapaBarcos(barcosLista) {
  const mapa = new Map();
  if (!Array.isArray(barcosLista)) return mapa;
  barcosLista.forEach((b) => {
    (b.coordenadas || []).forEach(([r, c]) => {
      mapa.set(`${r},${c}`, { tipo: b.tipo || "destructor", hundido: Boolean(b.hundido) });
    });
  });
  return mapa;
}

function renderizarTableros(data) {
  const n = data.tamano_tablero;
  const divPropio = document.getElementById("tablero-propio");
  const divRival = document.getElementById("tablero-rival");
  divPropio.style.gridTemplateColumns = `repeat(${n}, 1fr)`;
  divRival.style.gridTemplateColumns = `repeat(${n}, 1fr)`;

  const matrizPropio = data.tablero_propio.map((fila) => [...fila]);
  const mapaPropios = construirMapaBarcos(data.barcos_propios);
  const mapaRivalHundidos = construirMapaBarcos(data.barcos_rival_hundidos);
  let barcosPara3D = Array.isArray(data.barcos_propios) ? [...data.barcos_propios] : [];

  if (data.estado === "DESPLIEGUE" && !data.flota_lista) {
    barcosPara3D = [];
    ubicacionesManuales.forEach((u) => {
      const coords = [];
      for (let i = 0; i < u.tamano; i++) {
        const r = u.fila + (u.orientacion === "V" ? i : 0);
        const c = u.col + (u.orientacion === "H" ? i : 0);
        matrizPropio[r][c] = "BARCO";
        mapaPropios.set(`${r},${c}`, { tipo: u.tipo, hundido: false });
        coords.push([r, c]);
      }
      barcosPara3D.push({
        tipo: u.tipo,
        tamano: u.tamano,
        coordenadas: coords,
        impactos: [],
        hundido: false,
      });
    });
  }

  const engine3D = window.Navy3DEngine;
  const skinDeTipo = (tipo) => (barcosEquipadosActual && barcosEquipadosActual[tipo]) || "clasico";
  const tieneGLB = (skin, tipo) => Boolean(engine3D && engine3D.tieneModelo(skin, tipo));

  // Evitar reconstruir el DOM si nada cambió en los tableros durante el polling
  const hashActual = JSON.stringify({
    p: matrizPropio,
    r: data.tablero_rival,
    e: data.estado,
    t: data.es_mi_turno,
    f: data.flota_lista,
    bp: barcosPara3D,
    br: data.barcos_rival_hundidos,
    eq: barcosEquipadosActual,
    v3d: vista3DActiva,
    glb: barcosPara3D.map((b) => tieneGLB(skinDeTipo(b.tipo), b.tipo)),
  });
  if (hashActual === ultimoHashTableros) return;
  ultimoHashTableros = hashActual;

  // Render tablero propio
  divPropio.innerHTML = "";
  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      const val = matrizPropio[r]?.[c] || "AGUA";
      const cell = document.createElement("div");
      cell.className = `cell cell-${val}`;
      cell.dataset.r = r;
      cell.dataset.c = c;

      const infoBarco = mapaPropios.get(`${r},${c}`);
      const tipoBarco = infoBarco?.tipo || "destructor";
      const skinBarcoCelda = skinDeTipo(tipoBarco);
      const usaModeloGLB = infoBarco && tieneGLB(skinBarcoCelda, tipoBarco);

      if (val === "BARCO") {
        if (usaModeloGLB) {
          cell.classList.add("cell-glb-host");
        } else {
          cell.appendChild(
            crearBloqueBarco3D({
              tipo: tipoBarco,
              tocado: false,
              hundido: false,
              esPase: skinBarcoCelda === "pase",
            })
          );
        }
      } else if (val === "TOCADO") {
        if (usaModeloGLB) {
          cell.classList.add("cell-glb-host");
          const mark = document.createElement("span");
          mark.className = "cell-glb-hit-badge";
          mark.textContent = infoBarco?.hundido ? "☠️" : "💥";
          cell.appendChild(mark);
        } else {
          cell.appendChild(
            crearBloqueBarco3D({
              tipo: tipoBarco,
              tocado: true,
              hundido: Boolean(infoBarco?.hundido),
              esPase: skinBarcoCelda === "pase",
            })
          );
        }
      } else if (val === "FALLO") {
        const splash = document.createElement("span");
        splash.className = "splash-ring";
        splash.textContent = "•";
        cell.appendChild(splash);
      }

      if (data.estado === "DESPLIEGUE" && !data.flota_lista) {
        cell.classList.add("cell-clickable");
        cell.onclick = () => manejarClicDespliegue(r, c);
        cell.onmouseenter = () => aplicarPrevisualizacion(r, c);
        cell.onmouseleave = limpiarPrevisualizacion;
      }

      divPropio.appendChild(cell);
    }
  }

  // Renderizar barcos reales .glb (Tripo3D) sobre el tablero propio según lo equipado por barco
  if (engine3D) {
    engine3D.sincronizarFlota3D(divPropio, {
      tamano: n,
      barcos: barcosPara3D,
      barcosEquipados: barcosEquipadosActual,
      skin: "clasico",
      vista3D: vista3DActiva,
    });
  }

  // Render tablero enemigo
  divRival.innerHTML = "";
  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      const val = data.tablero_rival[r]?.[c] || "OCULTO";
      const cell = document.createElement("div");
      cell.className = `cell cell-${val}`;
      cell.dataset.r = r;
      cell.dataset.c = c;

      const infoHundido = mapaRivalHundidos.get(`${r},${c}`);
      const usaGLBRival = infoHundido && tieneGLB("clasico", infoHundido.tipo);

      if (val === "TOCADO") {
        if (usaGLBRival) {
          cell.classList.add("cell-glb-host");
          const mark = document.createElement("span");
          mark.className = "cell-glb-hit-badge";
          mark.textContent = "☠️";
          cell.appendChild(mark);
        } else {
          cell.appendChild(
            crearBloqueBarco3D({
              tipo: infoHundido?.tipo || "destructor",
              tocado: true,
              hundido: Boolean(infoHundido),
            })
          );
        }
      } else if (val === "FALLO") {
        const splash = document.createElement("span");
        splash.className = "splash-ring";
        splash.textContent = "•";
        cell.appendChild(splash);
      }

      if (data.estado === "EN_CURSO" && data.es_mi_turno && val === "OCULTO") {
        cell.classList.add("cell-clickable");
        cell.onclick = () => disparar(r, c);
      }

      divRival.appendChild(cell);
    }
  }

  // Mostrar pecios 3D hundidos en el radar enemigo si hay .glb disponibles
  if (engine3D && Array.isArray(data.barcos_rival_hundidos) && data.barcos_rival_hundidos.length > 0) {
    engine3D.sincronizarFlota3D(divRival, {
      tamano: n,
      barcos: data.barcos_rival_hundidos,
      skin: "clasico",
      vista3D: vista3DActiva,
    });
  }
}

function renderizarTodo(data) {
  const banner = document.getElementById("estado-banner");
  const panelDespliegue = document.getElementById("panel-despliegue");
  const cardRival = document.getElementById("card-rival");
  const visBadge = document.getElementById("sala-visibilidad");
  if (visBadge) {
    visBadge.textContent = data.es_privada ? "🔒 Privada" : "🌐 Pública";
    visBadge.className = data.es_privada ? "result-pill result-private" : "result-pill result-public";
  }

  // Aplicar cosméticos del Pase de Batalla (barco por barco) y actualizar monedas en tiempo real
  if (data.barcos_equipados && typeof data.barcos_equipados === "object") {
    barcosEquipadosActual = data.barcos_equipados;
  }
  if (data.efecto_bomba) {
    efectoBombaActual = data.efecto_bomba;
  }
  if (typeof data.monedas_actuales === "number") {
    const monedasEl = document.getElementById("sala-monedas");
    if (monedasEl) monedasEl.textContent = String(data.monedas_actuales);
  }
  if (data.monedas_recibidas > 0) {
    mostrarFlotanteMonedas(data.monedas_recibidas);
  }

  // Actualizar etiquetas con nombres de jugadores
  const jugadoresEntries = Object.entries(data.jugadores || {});
  const propioEntry = jugadoresEntries.find(([id]) => Number(id) === JUGADOR_ID);
  const rivalEntry = jugadoresEntries.find(([id]) => Number(id) !== JUGADOR_ID);
  const lblPropio = document.getElementById("label-jugador-propio");
  const lblRival = document.getElementById("label-jugador-rival");
  if (lblPropio && propioEntry) lblPropio.textContent = `🎖️ ${propioEntry[1]}`;
  if (lblRival) lblRival.textContent = rivalEntry ? `⚔️ ${rivalEntry[1]}` : "Esperando rival...";

  banner.className = "badge";
  if (cardRival) cardRival.classList.remove("your-turn-glow");

  if (data.estado === "ESPERANDO_RIVAL") {
    banner.classList.add("badge-waiting");
    banner.textContent = `⏳ Esperando rival... Comparte el código ${data.codigo} o el enlace de invitación`;
    panelDespliegue.style.display = "none";
  } else if (data.estado === "DESPLIEGUE") {
    banner.classList.add("badge-deploy");
    banner.textContent = data.flota_lista
      ? "✅ Flota lista. Esperando a que el rival despliegue..."
      : "🚢 Fase de despliegue: ubica tus embarcaciones 3D";
    panelDespliegue.style.display = data.flota_lista ? "none" : "block";
    inicializarColaBarcos(data.config_barcos);
  } else if (data.estado === "EN_CURSO") {
    panelDespliegue.style.display = "none";
    if (data.es_mi_turno) {
      banner.classList.add("badge-my-turn");
      banner.textContent = "🎯 ¡ES TU TURNO DE DISPARAR!";
      if (cardRival) cardRival.classList.add("your-turn-glow");
    } else {
      banner.classList.add("badge-rival-turn");
      banner.textContent = "🛡️ Turno del rival... prepárate";
    }
  } else if (data.estado === "FINALIZADO") {
    panelDespliegue.style.display = "none";
    const ganeYo = Number(data.ganador_id) === JUGADOR_ID;
    banner.classList.add(ganeYo ? "badge-victory" : "badge-defeat");
    banner.textContent = ganeYo
      ? `🏆 ¡VICTORIA NAVAL! Ganador: ${data.ganador_nombre}`
      : `💀 Partida finalizada · Ganador: ${data.ganador_nombre}`;
  }

  // Mostrar cuenta regresiva si el rival salió temporalmente (40 segundos)
  const alertaRec = document.getElementById("alerta-reconexion");
  const alertaRecTxt = document.getElementById("alerta-reconexion-texto");
  if (alertaRec && alertaRecTxt) {
    if (
      data.rival_desconectado &&
      (data.estado === "DESPLIEGUE" || data.estado === "EN_CURSO")
    ) {
      const segs = data.segundos_reconexion ?? 40;
      const nombreRival = rivalEntry ? rivalEntry[1] : "Tu rival";
      alertaRecTxt.textContent = `⚠️ ${nombreRival} salió de la partida. Si no regresa en ${segs}s ganarás automáticamente (+60 🪙).`;
      alertaRec.style.display = "flex";
    } else {
      alertaRec.style.display = "none";
    }
  }

  renderizarTableros(data);

  const lista = document.getElementById("bitacora-lista");
  lista.innerHTML = "";
  data.bitacora.slice().reverse().forEach((msg) => {
    const li = document.createElement("li");
    li.textContent = msg;
    if (msg.includes("HUNDIDO")) li.classList.add("log-sunk");
    else if (msg.includes("IMPACTO")) li.classList.add("log-hit");
    else if (msg.includes("Agua")) li.classList.add("log-miss");
    else if (msg.includes("Flota enemiga")) li.classList.add("log-alert");
    else if (msg.includes("VICTORIA") || msg.includes("monedas")) li.classList.add("log-win");
    lista.appendChild(li);
  });
}

async function sincronizarEstado() {
  const syncEl = document.getElementById("sync-indicator");
  try {
    const res = await fetch(`/api/salas/${CODIGO_SALA}/estado?jugador_id=${JUGADOR_ID}`);
    if (!res.ok) return;
    const data = await res.json();
    estadoActual = data;
    renderizarTodo(data);

    if (syncEl) {
      syncEl.className = "sync-pill sync-ok";
      syncEl.textContent = "● En línea";
    }
    if (!primeraCargaLista) {
      primeraCargaLista = true;
      if (typeof window.ocultarPantallaCarga === "function") {
        window.ocultarPantallaCarga();
      }
    }
  } catch (err) {
    console.error(err);
    if (syncEl) {
      syncEl.className = "sync-pill sync-warn";
      syncEl.textContent = "● Reconectando...";
    }
  }
}

// Atajo de teclado R para rotar barcos durante el despliegue
document.addEventListener("keydown", (e) => {
  if (
    (e.key === "r" || e.key === "R") &&
    estadoActual &&
    estadoActual.estado === "DESPLIEGUE" &&
    !estadoActual.flota_lista
  ) {
    alternarOrientacion();
  }
});

window.addEventListener("navy3d-ready", () => {
  if (estadoActual) {
    ultimoHashTableros = "";
    renderizarTableros(estadoActual);
  }
});

sincronizarEstado();
setInterval(sincronizarEstado, 1200);
