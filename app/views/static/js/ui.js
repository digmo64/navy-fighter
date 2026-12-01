/* =========================================================
   NAVY FIGHTER - Pantalla de Carga, Dev Tunnel Badge & Toasts
   ========================================================= */

(function () {
  const MENSAJES_CARGA = [
    "Calibrando sonar táctico...",
    "Sincronizando coordenadas de flota...",
    "Estableciendo enlace naval...",
    "Cargando radares 3D..."
  ];

  let progresoInterval = null;
  let progresoActual = 12;

  function actualizarProgreso(valor) {
    const bar = document.getElementById("loader-progress-bar");
    const pct = document.getElementById("loader-percent");
    progresoActual = Math.min(100, Math.max(progresoActual, valor));
    if (bar) bar.style.width = `${progresoActual}%`;
    if (pct) pct.textContent = `${Math.round(progresoActual)}%`;
  }

  window.mostrarPantallaCarga = function (mensaje = "Preparando batalla naval...") {
    const overlay = document.getElementById("loading-screen");
    if (!overlay) return;
    const txt = document.getElementById("loader-status");
    if (txt) txt.textContent = mensaje;

    progresoActual = 18;
    const bar = document.getElementById("loader-progress-bar");
    const pct = document.getElementById("loader-percent");
    if (bar) bar.style.width = "18%";
    if (pct) pct.textContent = "18%";

    overlay.classList.remove("hidden");
    overlay.setAttribute("aria-hidden", "false");

    if (progresoInterval) clearInterval(progresoInterval);
    progresoInterval = setInterval(() => {
      if (progresoActual < 92) {
        actualizarProgreso(progresoActual + Math.random() * 14 + 4);
      }
    }, 180);
  };

  window.ocultarPantallaCarga = function () {
    const overlay = document.getElementById("loading-screen");
    if (!overlay || overlay.classList.contains("hidden")) return;
    if (progresoInterval) {
      clearInterval(progresoInterval);
      progresoInterval = null;
    }
    actualizarProgreso(100);
    setTimeout(() => {
      overlay.classList.add("hidden");
      overlay.setAttribute("aria-hidden", "true");
    }, 260);
  };

  window.navegarConCarga = function (url, mensaje = "Cargando sección...") {
    window.mostrarPantallaCarga(mensaje);
    setTimeout(() => {
      window.location.href = url;
    }, 240);
  };

  window.mostrarToast = function (mensaje, tipo = "info") {
    let container = document.getElementById("toast-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "toast-container";
      document.body.appendChild(container);
    }
    const toast = document.createElement("div");
    toast.className = `toast toast-${tipo}`;
    const icono =
      tipo === "success" ? "✅" : tipo === "error" ? "🚨" : tipo === "warning" ? "⚡" : "⚓";
    toast.innerHTML = `<span class="toast-icon">${icono}</span><span>${mensaje}</span>`;
    container.appendChild(toast);

    requestAnimationFrame(() => toast.classList.add("show"));
    setTimeout(() => {
      toast.classList.remove("show");
      setTimeout(() => toast.remove(), 320);
    }, 3400);
  };

  document.addEventListener("DOMContentLoaded", () => {
    // Animar texto y barra de carga inicial
    const txt = document.getElementById("loader-status");
    let msgIdx = 0;
    const isSala = document.body.dataset.page === "sala";

    progresoInterval = setInterval(() => {
      if (progresoActual < (isSala ? 86 : 95)) {
        actualizarProgreso(progresoActual + Math.random() * 16 + 7);
      }
      if (txt && progresoActual < 90) {
        msgIdx = (msgIdx + 1) % MENSAJES_CARGA.length;
        txt.textContent = MENSAJES_CARGA[msgIdx];
      }
    }, 200);

    // En la sala la oculta game.js al recibir el primer estado (con respaldo de seguridad).
    // En el lobby se oculta tras la intro animada.
    if (!isSala) {
      setTimeout(() => window.ocultarPantallaCarga(), 700);
    } else {
      setTimeout(() => window.ocultarPantallaCarga(), 3500);
    }
  });
})();
