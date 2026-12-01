/* =========================================================
   NAVY FIGHTER - Cargador Automático de Modelos 3D (.glb)
   Compatible con modelos exportados desde Tripo3D
   ========================================================= */

import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const loader = new GLTFLoader();
const glbCache = new Map();
let manifiestoModelos = { base: {}, skins: {} };
let manifiestoCargado = false;

const TINTES_SKIN = {
  pase: { color: 0xfacc15, emissive: 0xb45309, emissiveIntensity: 0.24 },
};

async function cargarManifiesto() {
  if (manifiestoCargado) return manifiestoModelos;
  try {
    const res = await fetch("/api/modelos-3d");
    if (res.ok) {
      manifiestoModelos = await res.json();
    }
  } catch (err) {
    console.warn("No se pudo leer /api/modelos-3d:", err);
  }
  manifiestoCargado = true;
  return manifiestoModelos;
}

function resolverUrlModelo(skin, tipo) {
  const s = (skin || "clasico").toLowerCase();
  const t = (tipo || "destructor").toLowerCase();
  const skinMap = manifiestoModelos.skins?.[s];
  if (skinMap?.[t]) return { url: skinMap[t], propioDeSkin: true };
  if (skinMap?.default) return { url: skinMap.default, propioDeSkin: true };

  const clasicoMap = manifiestoModelos.skins?.clasico;
  if (clasicoMap?.[t]) return { url: clasicoMap[t], propioDeSkin: s === "clasico" };
  if (clasicoMap?.default) return { url: clasicoMap.default, propioDeSkin: s === "clasico" };

  if (manifiestoModelos.base?.[t]) return { url: manifiestoModelos.base[t], propioDeSkin: s === "clasico" };
  if (manifiestoModelos.base?.default) return { url: manifiestoModelos.base.default, propioDeSkin: s === "clasico" };

  return null;
}

function tieneModelo(skin, tipo) {
  return Boolean(resolverUrlModelo(skin, tipo));
}

function cargarGLB(url) {
  if (glbCache.has(url)) return glbCache.get(url);
  const promesa = new Promise((resolve, reject) => {
    loader.load(
      url,
      (gltf) => resolve(gltf.scene),
      undefined,
      (err) => reject(err)
    );
  });
  glbCache.set(url, promesa);
  return promesa;
}

/**
 * Normaliza cualquier .glb exportado de Tripo3D:
 * - Orienta el lado más largo a lo largo del eje X (horizontal)
 * - Centra X/Z y apoya la base del casco en Y = 0
 * - Escala exactamente para encuadrar en (tamano x 1) casillas
 */
function prepararMallaBarco(escenaOriginal, tamano, { skin, propioDeSkin, tocado, hundido }) {
  const clon = escenaOriginal.clone(true);

  // Clonar materiales para no contaminar la caché si aplicamos tintes de skin o daño
  clon.traverse((obj) => {
    if (obj.isMesh && obj.material) {
      obj.material = Array.isArray(obj.material)
        ? obj.material.map((m) => m.clone())
        : obj.material.clone();
    }
  });

  // 1. Medir bounding box original y orientar el eje más largo hacia X
  const pivoteOrientacion = new THREE.Group();
  pivoteOrientacion.add(clon);
  let box = new THREE.Box3().setFromObject(pivoteOrientacion);
  let size = box.getSize(new THREE.Vector3());

  if (size.z > size.x) {
    clon.rotation.y = Math.PI / 2;
    pivoteOrientacion.updateMatrixWorld(true);
    box = new THREE.Box3().setFromObject(pivoteOrientacion);
    size = box.getSize(new THREE.Vector3());
  }

  // 2. Centrar X/Z y asentar el fondo del casco en Y = 0
  const center = box.getCenter(new THREE.Vector3());
  clon.position.x -= center.x;
  clon.position.z -= center.z;
  clon.position.y -= box.min.y;
  pivoteOrientacion.updateMatrixWorld(true);

  // 3. Auto-escalar para encuadrar exacto en (tamano x 1) casillas
  const largoObjetivo = tamano * 0.94;
  const anchoObjetivo = 0.86;
  const altoMaximo = 0.95;

  const sx = size.x > 0.0001 ? largoObjetivo / size.x : 1;
  const sz = size.z > 0.0001 ? anchoObjetivo / size.z : 1;
  const sy = size.y > 0.0001 ? altoMaximo / size.y : 1;

  // Mantiene proporción real del modelo 3D y asegura que nunca se salga de sus casillas
  const escalaUniforme = Math.min(sx, sz, sy);
  // Si el modelo es un poco corto respecto al largo de casillas, estiramos suavemente solo en X (hasta 1.35x)
  const factorLargo = Math.min(1.35, Math.max(1.0, (largoObjetivo * 0.88) / (size.x * escalaUniforme || 1)));
  pivoteOrientacion.scale.set(escalaUniforme * factorLargo, escalaUniforme, escalaUniforme);

  // 4. Tinte opcional de skin del Pase de Batalla si se está usando un modelo base compartido
  const tinte = !propioDeSkin ? TINTES_SKIN[skin] : null;
  clon.traverse((obj) => {
    if (!obj.isMesh || !obj.material) return;
    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    mats.forEach((m) => {
      if (tinte && m.color) {
        m.color.lerp(new THREE.Color(tinte.color), 0.35);
      }
      if (tinte && m.emissive) {
        m.emissive.setHex(tinte.emissive);
        m.emissiveIntensity = tinte.emissiveIntensity;
      }
      if (hundido && m.color) {
        m.color.multiplyScalar(0.45);
        if (m.emissive) {
          m.emissive.setHex(0x991b1b);
          m.emissiveIntensity = 0.35;
        }
      } else if (tocado && m.emissive) {
        m.emissive.setHex(0xef4444);
        m.emissiveIntensity = 0.25;
      }
    });
  });

  const grupoFinal = new THREE.Group();
  grupoFinal.add(pivoteOrientacion);
  return grupoFinal;
}

class Tablero3DOverlay {
  constructor(boardEl) {
    this.boardEl = boardEl;
    this.canvas = document.createElement("canvas");
    this.canvas.className = "board-webgl-overlay";
    boardEl.appendChild(this.canvas);

    this.renderer = new THREE.WebGLRenderer({
      canvas: this.canvas,
      alpha: true,
      antialias: true,
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.15;

    this.scene = new THREE.Scene();

    // Iluminación naval limpia (resalta colores y volumen de Tripo3D)
    const amb = new THREE.HemisphereLight(0xe0f2fe, 0x0c4a6e, 1.35);
    const dir = new THREE.DirectionalLight(0xffffff, 1.85);
    dir.position.set(6, 14, 8);
    const rim = new THREE.DirectionalLight(0x38bdf8, 0.75);
    rim.position.set(-8, 6, -6);
    this.scene.add(amb, dir, rim);

    this.flotaGroup = new THREE.Group();
    this.scene.add(this.flotaGroup);

    this.tamano = 8;
    this.vista3D = true;
    this.camera = new THREE.OrthographicCamera(-4, 4, 4, -4, 0.1, 100);
    this.barcosAnimados = [];
    this.ultimoHash = "";
    this.tokenRender = 0;

    this.actualizarCamara();
    this.redimensionar();

    this.resizeObs = new ResizeObserver(() => this.redimensionar());
    this.resizeObs.observe(boardEl);

    this.clock = new THREE.Clock();
    this.animar = this.animar.bind(this);
    this.animar();
  }

  actualizarCamara() {
    const n = this.tamano || 8;
    const half = n / 2;
    // Ángulo suave que deja ver la altura 3D real del modelo manteniendo alineación exacta con cada casilla
    const angulo = this.vista3D ? (22 * Math.PI) / 180 : 0.001;
    const dist = 18;
    const cosA = Math.cos(angulo);
    const sinA = Math.sin(angulo);

    this.camera.left = -half;
    this.camera.right = half;
    this.camera.top = half * cosA;
    this.camera.bottom = -half * cosA;
    this.camera.position.set(0, dist * cosA, dist * sinA);
    this.camera.lookAt(0, 0, 0);
    this.camera.updateProjectionMatrix();
  }

  redimensionar() {
    const rect = this.boardEl.getBoundingClientRect();
    if (rect.width < 10 || rect.height < 10) return;
    this.renderer.setSize(rect.width, rect.height, false);
  }

  async actualizar({ tamano, barcos, barcosEquipados, skin, vista3D }) {
    this.tamano = tamano;
    this.vista3D = vista3D;
    this.actualizarCamara();
    this.redimensionar();

    const hash = JSON.stringify({ tamano, barcos, barcosEquipados, skin });
    if (hash === this.ultimoHash) return;
    this.ultimoHash = hash;

    const miToken = ++this.tokenRender;
    const nuevosGrupos = [];
    const half = tamano / 2;

    for (let idx = 0; idx < barcos.length; idx++) {
      const b = barcos[idx];
      const skinDeEsteBarco = (barcosEquipados && barcosEquipados[b.tipo]) || skin || "clasico";
      const infoModelo = resolverUrlModelo(skinDeEsteBarco, b.tipo);
      if (!infoModelo || !Array.isArray(b.coordenadas) || b.coordenadas.length === 0) {
        continue;
      }

      try {
        const escenaGLB = await cargarGLB(infoModelo.url);
        if (miToken !== this.tokenRender) return;

        const filas = b.coordenadas.map(([r]) => r);
        const cols = b.coordenadas.map(([, c]) => c);
        const minR = Math.min(...filas);
        const maxR = Math.max(...filas);
        const minC = Math.min(...cols);
        const maxC = Math.max(...cols);
        const esVertical = maxR > minR;
        const largoCasillas = b.tamano || b.coordenadas.length;

        const malla = prepararMallaBarco(escenaGLB, largoCasillas, {
          skin: skinDeEsteBarco,
          propioDeSkin: infoModelo.propioDeSkin,
          tocado: Array.isArray(b.impactos) && b.impactos.length > 0,
          hundido: Boolean(b.hundido),
        });

        const cx = -half + (minC + maxC) / 2 + 0.5;
        const cz = -half + (minR + maxR) / 2 + 0.5;

        malla.position.set(cx, b.hundido ? -0.18 : 0.04, cz);
        if (esVertical) {
          malla.rotation.y = Math.PI / 2;
        }
        if (b.hundido) {
          malla.rotation.z = 0.24;
          malla.rotation.x = 0.14;
        }

        nuevosGrupos.push({
          mesh: malla,
          baseY: b.hundido ? -0.18 : 0.04,
          fase: idx * 1.15,
          hundido: Boolean(b.hundido),
        });
      } catch (err) {
        console.warn(`Error cargando modelo 3D ${infoModelo.url}:`, err);
      }
    }

    if (miToken !== this.tokenRender) return;

    // Limpiar barcos previos y añadir los actualizados
    while (this.flotaGroup.children.length > 0) {
      this.flotaGroup.remove(this.flotaGroup.children[0]);
    }
    this.barcosAnimados = nuevosGrupos;
    nuevosGrupos.forEach((item) => this.flotaGroup.add(item.mesh));
  }

  animar() {
    requestAnimationFrame(this.animar);
    const t = this.clock.getElapsedTime();
    for (const item of this.barcosAnimados) {
      if (!item.hundido) {
        item.mesh.position.y = item.baseY + Math.sin(t * 2.1 + item.fase) * 0.035;
      }
    }
    this.renderer.render(this.scene, this.camera);
  }
}

const overlaysPorTablero = new WeakMap();

async function sincronizarFlota3D(boardEl, opciones) {
  if (!boardEl) return;
  await cargarManifiesto();

  const barcosConModelo = (opciones.barcos || []).filter((b) => {
    const skinDeBarco =
      (opciones.barcosEquipados && opciones.barcosEquipados[b.tipo]) || opciones.skin || "clasico";
    return tieneModelo(skinDeBarco, b.tipo);
  });

  // Si todavía no hay ningún .glb cargado, no creamos contexto WebGL innecesario
  if (barcosConModelo.length === 0) {
    const existente = overlaysPorTablero.get(boardEl);
    if (existente) {
      existente.canvas.style.display = "none";
    }
    return;
  }

  let overlay = overlaysPorTablero.get(boardEl);
  if (!overlay) {
    overlay = new Tablero3DOverlay(boardEl);
    overlaysPorTablero.set(boardEl, overlay);
  }
  // Asegurar que el canvas permanezca dentro del board (por si innerHTML lo limpió)
  if (!boardEl.contains(overlay.canvas)) {
    boardEl.appendChild(overlay.canvas);
  }
  overlay.canvas.style.display = "block";
  await overlay.actualizar(opciones);
}

window.Navy3DEngine = {
  cargarManifiesto,
  resolverUrlModelo,
  tieneModelo,
  sincronizarFlota3D,
};

// Pre-cargar manifiesto al abrir la página
cargarManifiesto().then(() => {
  window.dispatchEvent(new CustomEvent("navy3d-ready"));
});
