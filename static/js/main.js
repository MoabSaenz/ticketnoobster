/* =============================================================
   main.js — Funciones compartidas en todas las páginas
   TicketApp · Sistema de gestión de boletos

   Contiene:
   - logout()             → cierra sesión
   - showToast()          → notificaciones flotantes
   - openModal()          → abre el modal genérico
   - closeModal()         → cierra el modal
   - toggleSidebar()      → menú móvil
   - renderPaginacion()   → paginador reutilizable
   - formatDate()         → "2026-05-24" → "24 May 2026"
   - statusBadge()        → badge de estado de orden
   - debounce()           → retrasa ejecución (para búsqueda)
============================================================= */

/* ── Cerrar sesión ────────────────────────────────────────────── */
async function logout() {
  await fetch('/api/logout', { method: 'POST' });
  window.location.href = '/login';
}

/* ── Toast de notificaciones ──────────────────────────────────── */
/**
 * Muestra un mensaje flotante en la esquina inferior derecha.
 * @param {string} msg   - Texto a mostrar
 * @param {string} type  - 'ok' (verde) o 'error' (rojo)
 */
function showToast(msg, type = 'ok') {
  const toast   = document.getElementById('toast');
  const icon    = document.getElementById('toast-icon');
  const msgEl   = document.getElementById('toast-msg');

  msgEl.textContent = msg;
  toast.className   = `toast toast--${type}`;
  icon.className    = type === 'error' ? 'ti ti-x' : 'ti ti-check';

  // Mostrar con animación
  toast.classList.add('show');

  // Auto-ocultar a los 3 segundos
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => toast.classList.remove('show'), 3000);
}

/* ── Modal genérico ───────────────────────────────────────────── */
/**
 * Abre el modal central con título, cuerpo y footer personalizados.
 * @param {string} title    - Título del modal
 * @param {string} bodyHTML - HTML del cuerpo
 * @param {string} footerHTML - HTML del footer (botones)
 */
function openModal(title, bodyHTML, footerHTML = '') {
  document.getElementById('modal-title').textContent  = title;
  document.getElementById('modal-body').innerHTML     = bodyHTML;
  document.getElementById('modal-footer').innerHTML   = footerHTML;
  document.getElementById('modal-overlay').classList.add('open');
  // Enfocar primer input si existe
  setTimeout(() => {
    const firstInput = document.querySelector('.modal input, .modal select');
    if (firstInput) firstInput.focus();
  }, 50);
}

/** Cierra el modal y limpia su contenido. */
function closeModal() {
  document.getElementById('modal-overlay').classList.remove('open');
  document.getElementById('modal-body').innerHTML   = '';
  document.getElementById('modal-footer').innerHTML = '';
}

// Cerrar con Escape
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') closeModal();
});

/* ── Sidebar (menú móvil) ─────────────────────────────────────── */
function toggleSidebar() {
  document.getElementById('sidebar').classList.toggle('open');
}

/* ── Paginación reutilizable ──────────────────────────────────── */
/**
 * Dibuja los botones de página en el elemento #pagination.
 * @param {number} total      - Total de registros
 * @param {number} perPage    - Registros por página
 * @param {number} pagActual  - Página actual
 * @param {Function} loadFn   - Función a llamar al cambiar de página, recibe (pagina)
 */
function renderPaginacion(total, perPage, pagActual, loadFn) {
  const totalPags = Math.ceil(total / perPage);
  const el = document.getElementById('pagination');
  if (!el || totalPags <= 1) { if (el) el.innerHTML = ''; return; }

  let html = '';

  // Botón "anterior"
  html += `<button class="pag-btn" ${pagActual === 1 ? 'disabled' : ''}
           onclick="(${loadFn.name})(${pagActual - 1})">
             <i class="ti ti-chevron-left"></i>
           </button>`;

  // Páginas numéricas (mostramos máx. 5 alrededor de la actual)
  const start = Math.max(1, pagActual - 2);
  const end   = Math.min(totalPags, pagActual + 2);

  if (start > 1) html += `<button class="pag-btn" onclick="(${loadFn.name})(1)">1</button>`;
  if (start > 2) html += `<span class="pag-btn" style="border:none;color:var(--text3)">…</span>`;

  for (let p = start; p <= end; p++) {
    html += `<button class="pag-btn ${p === pagActual ? 'active' : ''}"
             onclick="(${loadFn.name})(${p})">${p}</button>`;
  }

  if (end < totalPags - 1) html += `<span class="pag-btn" style="border:none;color:var(--text3)">…</span>`;
  if (end < totalPags)     html += `<button class="pag-btn" onclick="(${loadFn.name})(${totalPags})">${totalPags}</button>`;

  // Botón "siguiente"
  html += `<button class="pag-btn" ${pagActual === totalPags ? 'disabled' : ''}
           onclick="(${loadFn.name})(${pagActual + 1})">
             <i class="ti ti-chevron-right"></i>
           </button>`;

  el.innerHTML = html;
}

/* ── Helpers de formato ───────────────────────────────────────── */

/**
 * Convierte "2026-05-24" → "24 May 2026"
 */
function formatDate(d) {
  if (!d) return '—';
  const [y, m, day] = d.split('-').map(Number);
  const MESES = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic'];
  return `${day} ${MESES[m - 1]} ${y}`;
}

/**
 * Devuelve un <span class="badge"> según el estado de la orden.
 */
function statusBadge(s) {
  const MAP = {
    confirmed: '<span class="badge badge--green">Confirmada</span>',
    pending:   '<span class="badge badge--yellow">Pendiente</span>',
    cancelled: '<span class="badge badge--red">Cancelada</span>',
  };
  return MAP[s] || `<span class="badge badge--gray">${s}</span>`;
}

/* ── Debounce ─────────────────────────────────────────────────── */
/**
 * Retrasa la ejecución de una función hasta que el usuario deje
 * de escribir (útil para búsquedas en tiempo real).
 *
 * Uso: oninput="debounce(cargarEventos, 400)()"
 *
 * @param {Function} fn    - Función a ejecutar
 * @param {number}   delay - Milisegundos de espera
 */
function debounce(fn, delay) {
  return function (...args) {
    clearTimeout(fn._debounceTimer);
    fn._debounceTimer = setTimeout(() => fn(...args), delay);
  };
}
