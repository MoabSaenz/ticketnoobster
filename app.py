# =============================================================
#  app.py — Servidor Flask principal
#  TicketApp · Sistema de gestión de boletos
# =============================================================
#
#  Ejecutar:
#    python app.py
#
#  El servidor arranca en: http://localhost:5000
# =============================================================

from flask import Flask, request, jsonify, session, render_template, redirect, url_for
import pymysql
import pymysql.cursors
import bcrypt
import random
import string
from datetime import datetime
from config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME, SECRET_KEY

# ── Inicialización de Flask ───────────────────────────────────
app = Flask(__name__)
app.secret_key = SECRET_KEY  # Necesaria para usar sesiones

# =============================================================
#  UTILIDADES — conexión y helpers
# =============================================================

def get_db():
    """
    Abre una conexión a MySQL y la devuelve.
    Usamos DictCursor para que cada fila sea un dict {columna: valor},
    lo que facilita convertirlos a JSON.
    """
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False   # Manejamos las transacciones manualmente
    )

def login_required(f):
    """
    Decorador que protege rutas: si no hay sesión activa,
    redirige al login (para páginas HTML) o devuelve 401 (para APIs).
    """
    from functools import wraps
    @wraps(f)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            if request.path.startswith('/api/'):
                return jsonify({"error": "No autenticado"}), 401
            return redirect(url_for('login_page'))
        return f(*args, **kwargs)
    return wrapper

def generar_folio():
    """Genera un folio único de 8 caracteres alfanuméricos en mayúsculas."""
    chars = string.ascii_uppercase + string.digits
    return ''.join(random.choices(chars, k=8))


# =============================================================
#  RUTAS DE PÁGINAS HTML (el navegador las carga directamente)
# =============================================================

@app.route('/')
def root():
    """Redirige según si hay sesión activa o no."""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login_page'))

@app.route('/login')
def login_page():
    """Muestra la página de inicio de sesión."""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('login.html')

@app.route('/dashboard')
@login_required
def dashboard():
    """Muestra el panel principal con estadísticas."""
    return render_template('dashboard.html', user=session.get('user_name'))

@app.route('/eventos')
@login_required
def eventos_page():
    """Muestra la página de gestión de eventos."""
    return render_template('eventos.html', user=session.get('user_name'))

@app.route('/usuarios')
@login_required
def usuarios_page():
    """Muestra la página de gestión de usuarios."""
    return render_template('usuarios.html', user=session.get('user_name'))

@app.route('/ordenes')
@login_required
def ordenes_page():
    """Muestra la página de órdenes y boletos."""
    return render_template('ordenes.html', user=session.get('user_name'))


# =============================================================
#  API: AUTENTICACIÓN
# =============================================================

@app.route('/api/login', methods=['POST'])
def api_login():
    """
    POST /api/login
    Body JSON: { "email": "...", "password": "..." }
    Respuesta: { "ok": true, "user": { "id", "name", "email" } }

    Verifica el email en la tabla users y compara el password
    con el hash bcrypt almacenado.
    """
    data = request.get_json()
    email    = data.get('email', '').strip().lower()
    password = data.get('password', '')

    if not email or not password:
        return jsonify({"ok": False, "error": "Email y contraseña requeridos"}), 400

    db = get_db()
    try:
        with db.cursor() as cur:
            # Buscamos el usuario por email
            cur.execute("SELECT id, name, email, password FROM users WHERE email = %s", (email,))
            user = cur.fetchone()

        if not user:
            return jsonify({"ok": False, "error": "Credenciales incorrectas"}), 401

        # bcrypt.checkpw compara el texto plano con el hash de la BD
        password_ok = bcrypt.checkpw(
            password.encode('utf-8'),
            user['password'].encode('utf-8')
        )

        if not password_ok:
            return jsonify({"ok": False, "error": "Credenciales incorrectas"}), 401

        # Guardamos datos en la sesión del servidor (cookie segura)
        session['user_id']   = user['id']
        session['user_name'] = user['name']
        session['user_email']= user['email']

        return jsonify({
            "ok": True,
            "user": {"id": user['id'], "name": user['name'], "email": user['email']}
        })
    finally:
        db.close()


@app.route('/api/logout', methods=['POST'])
def api_logout():
    """
    POST /api/logout
    Destruye la sesión actual y redirige al login.
    """
    session.clear()
    return jsonify({"ok": True})


# =============================================================
#  API: DASHBOARD — estadísticas generales
# =============================================================

@app.route('/api/dashboard/stats')
@login_required
def api_dashboard_stats():
    """
    GET /api/dashboard/stats
    Devuelve tarjetas de resumen y datos para gráficas.

    Respuesta:
    {
      "totales": { eventos, usuarios, ordenes, ingresos },
      "eventos_proximos": [ lista ],
      "ordenes_recientes": [ lista ],
      "tickets_por_categoria": [ { cat, total } ],
      "ingresos_por_mes": [ { mes, total } ]
    }
    """
    db = get_db()
    try:
        with db.cursor() as cur:

            # ── Tarjetas de resumen ──────────────────────────
            cur.execute("SELECT COUNT(*) AS total FROM events")
            total_eventos = cur.fetchone()['total']

            cur.execute("SELECT COUNT(*) AS total FROM users")
            total_usuarios = cur.fetchone()['total']

            cur.execute("SELECT COUNT(*) AS total FROM orders WHERE status = 'confirmed'")
            total_ordenes = cur.fetchone()['total']

            cur.execute("SELECT COALESCE(SUM(total), 0) AS total FROM orders WHERE status = 'confirmed'")
            total_ingresos = float(cur.fetchone()['total'])

            # ── Próximos eventos (máx. 5) ────────────────────
            cur.execute("""
                SELECT e.id, e.title, c.name AS categoria, e.date, e.venue,
                       (SELECT SUM(tt.available) FROM ticket_types tt WHERE tt.event_id = e.id) AS disponibles
                FROM events e
                JOIN categories c ON c.id = e.category_id
                WHERE e.date >= CURDATE()
                ORDER BY e.date ASC
                LIMIT 5
            """)
            eventos_proximos = cur.fetchall()
            # Convertir fechas a string
            for ev in eventos_proximos:
                ev['date'] = str(ev['date'])

            # ── Órdenes recientes (máx. 5) ───────────────────
            cur.execute("""
                SELECT o.id, u.name AS usuario, o.total, o.status, o.created_at,
                       COUNT(oi.id) AS items
                FROM orders o
                JOIN users u ON u.id = o.user_id
                JOIN order_items oi ON oi.order_id = o.id
                GROUP BY o.id
                ORDER BY o.created_at DESC
                LIMIT 5
            """)
            ordenes_recientes = cur.fetchall()
            for ord_ in ordenes_recientes:
                ord_['created_at'] = str(ord_['created_at'])
                ord_['total'] = float(ord_['total'])

            # ── Tickets vendidos por categoría ───────────────
            cur.execute("""
                SELECT c.name AS categoria, COALESCE(SUM(oi.quantity), 0) AS total
                FROM categories c
                LEFT JOIN events e ON e.category_id = c.id
                LEFT JOIN ticket_types tt ON tt.event_id = e.id
                LEFT JOIN order_items oi ON oi.ticket_type_id = tt.id
                LEFT JOIN orders o ON o.id = oi.order_id AND o.status = 'confirmed'
                GROUP BY c.id, c.name
                ORDER BY total DESC
            """)
            tickets_por_categoria = cur.fetchall()
            for item in tickets_por_categoria:
                item['total'] = int(item['total'])

            # ── Ingresos por mes (últimos 6 meses) ───────────
            cur.execute("""
                SELECT DATE_FORMAT(created_at, '%b %Y') AS mes,
                       COALESCE(SUM(total), 0) AS total
                FROM orders
                WHERE status = 'confirmed'
                  AND created_at >= DATE_SUB(NOW(), INTERVAL 6 MONTH)
                GROUP BY DATE_FORMAT(created_at, '%Y-%m')
                ORDER BY MIN(created_at) ASC
            """)
            ingresos_por_mes = cur.fetchall()
            for item in ingresos_por_mes:
                item['total'] = float(item['total'])

        return jsonify({
            "totales": {
                "eventos":   total_eventos,
                "usuarios":  total_usuarios,
                "ordenes":   total_ordenes,
                "ingresos":  total_ingresos
            },
            "eventos_proximos":     eventos_proximos,
            "ordenes_recientes":    ordenes_recientes,
            "tickets_por_categoria": tickets_por_categoria,
            "ingresos_por_mes":     ingresos_por_mes
        })
    finally:
        db.close()


# =============================================================
#  API: EVENTOS — CRUD completo
# =============================================================

@app.route('/api/eventos', methods=['GET'])
@login_required
def api_eventos_lista():
    """
    GET /api/eventos?categoria=&buscar=&page=1
    Lista todos los eventos con paginación opcional.

    Parámetros query:
      - categoria (int):  filtra por category_id
      - buscar (str):     filtra por título o sede (LIKE)
      - page (int):       página actual (default 1)
      - per_page (int):   registros por página (default 20)
    """
    categoria = request.args.get('categoria', '')
    buscar    = request.args.get('buscar', '')
    page      = int(request.args.get('page', 1))
    per_page  = int(request.args.get('per_page', 20))
    offset    = (page - 1) * per_page

    # Construimos la cláusula WHERE dinámicamente
    where_parts = []
    params = []

    if categoria:
        where_parts.append("e.category_id = %s")
        params.append(int(categoria))

    if buscar:
        where_parts.append("(e.title LIKE %s OR e.venue LIKE %s)")
        params.extend([f"%{buscar}%", f"%{buscar}%"])

    where_clause = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

    db = get_db()
    try:
        with db.cursor() as cur:
            # Conteo total para la paginación
            cur.execute(f"SELECT COUNT(*) AS total FROM events e {where_clause}", params)
            total = cur.fetchone()['total']

            # Datos del evento + nombre de categoría + suma de tickets disponibles
            cur.execute(f"""
                SELECT e.id, e.title, e.description, e.category_id,
                       c.name AS categoria, e.date, e.time, e.venue,
                       e.city, e.capacity, e.grad, e.created_at,
                       COALESCE(SUM(tt.available), 0) AS disponibles,
                       COALESCE(MIN(tt.price), 0)     AS precio_min
                FROM events e
                JOIN categories c ON c.id = e.category_id
                LEFT JOIN ticket_types tt ON tt.event_id = e.id
                {where_clause}
                GROUP BY e.id
                ORDER BY e.date ASC
                LIMIT %s OFFSET %s
            """, params + [per_page, offset])

            eventos = cur.fetchall()
            for ev in eventos:
                ev['date']       = str(ev['date'])
                ev['created_at'] = str(ev['created_at'])
                ev['disponibles']= int(ev['disponibles'])
                ev['precio_min'] = float(ev['precio_min'])

        return jsonify({"ok": True, "total": total, "page": page, "eventos": eventos})
    finally:
        db.close()


@app.route('/api/eventos/<int:evento_id>', methods=['GET'])
@login_required
def api_evento_detalle(evento_id):
    """
    GET /api/eventos/{id}
    Devuelve un evento con sus tipos de boleto.
    """
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("""
                SELECT e.*, c.name AS categoria
                FROM events e
                JOIN categories c ON c.id = e.category_id
                WHERE e.id = %s
            """, (evento_id,))
            evento = cur.fetchone()

            if not evento:
                return jsonify({"ok": False, "error": "Evento no encontrado"}), 404

            evento['date']       = str(evento['date'])
            evento['created_at'] = str(evento['created_at'])

            # Tipos de boleto asociados
            cur.execute("""
                SELECT id, name, price, available
                FROM ticket_types
                WHERE event_id = %s
                ORDER BY price ASC
            """, (evento_id,))
            boletos = cur.fetchall()
            for b in boletos:
                b['price'] = float(b['price'])

            evento['ticket_types'] = boletos

        return jsonify({"ok": True, "evento": evento})
    finally:
        db.close()


@app.route('/api/eventos', methods=['POST'])
@login_required
def api_evento_crear():
    """
    POST /api/eventos
    Crea un nuevo evento y sus tipos de boleto.

    Body JSON:
    {
      "title": "...", "description": "...", "category_id": 1,
      "date": "2026-06-15", "time": "8:00 PM", "venue": "...",
      "city": "...", "capacity": 500, "grad": "linear-gradient(...)",
      "ticket_types": [
        { "name": "General", "price": 200, "available": 100 }
      ]
    }
    """
    data = request.get_json()

    # Validaciones básicas
    required = ['title', 'category_id', 'date']
    for field in required:
        if not data.get(field):
            return jsonify({"ok": False, "error": f"Campo '{field}' requerido"}), 400

    db = get_db()
    try:
        with db.cursor() as cur:
            # Insertar el evento
            cur.execute("""
                INSERT INTO events (title, description, category_id, date, time, venue, city, capacity, grad)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                data['title'],
                data.get('description', ''),
                data['category_id'],
                data['date'],
                data.get('time', ''),
                data.get('venue', ''),
                data.get('city', 'Ciudad de México'),
                data.get('capacity', 0),
                data.get('grad', 'linear-gradient(135deg,#1a1a1a,#555)')
            ))
            evento_id = cur.lastrowid  # ID del evento recién creado

            # Insertar los tipos de boleto (si los enviaron)
            ticket_types = data.get('ticket_types', [])
            for tt in ticket_types:
                if tt.get('name') and tt.get('price') is not None:
                    cur.execute("""
                        INSERT INTO ticket_types (event_id, name, price, available)
                        VALUES (%s, %s, %s, %s)
                    """, (evento_id, tt['name'], tt['price'], tt.get('available', 0)))

        db.commit()
        return jsonify({"ok": True, "id": evento_id}), 201

    except Exception as e:
        db.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500
    finally:
        db.close()


@app.route('/api/eventos/<int:evento_id>', methods=['PUT'])
@login_required
def api_evento_editar(evento_id):
    """
    PUT /api/eventos/{id}
    Edita los campos de un evento existente.
    Solo actualiza los campos que vengan en el body.
    """
    data = request.get_json()

    # Campos editables del evento
    campos = {
        'title':       data.get('title'),
        'description': data.get('description'),
        'category_id': data.get('category_id'),
        'date':        data.get('date'),
        'time':        data.get('time'),
        'venue':       data.get('venue'),
        'city':        data.get('city'),
        'capacity':    data.get('capacity'),
        'grad':        data.get('grad'),
    }
    # Solo incluimos los que no son None
    campos_validos = {k: v for k, v in campos.items() if v is not None}

    if not campos_validos:
        return jsonify({"ok": False, "error": "No hay campos para actualizar"}), 400

    set_clause = ", ".join(f"{k} = %s" for k in campos_validos.keys())
    valores = list(campos_validos.values()) + [evento_id]

    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(f"UPDATE events SET {set_clause} WHERE id = %s", valores)
            if cur.rowcount == 0:
                return jsonify({"ok": False, "error": "Evento no encontrado"}), 404
        db.commit()
        return jsonify({"ok": True})
    except Exception as e:
        db.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500
    finally:
        db.close()


@app.route('/api/eventos/<int:evento_id>', methods=['DELETE'])
@login_required
def api_evento_eliminar(evento_id):
    """
    DELETE /api/eventos/{id}
    Elimina un evento y en cascada sus ticket_types y order_items
    (gracias al ON DELETE CASCADE del esquema SQL).
    """
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("DELETE FROM events WHERE id = %s", (evento_id,))
            if cur.rowcount == 0:
                return jsonify({"ok": False, "error": "Evento no encontrado"}), 404
        db.commit()
        return jsonify({"ok": True})
    except Exception as e:
        db.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500
    finally:
        db.close()


# =============================================================
#  API: CATEGORÍAS (solo lectura; se usan en los formularios)
# =============================================================

@app.route('/api/categorias')
@login_required
def api_categorias():
    """GET /api/categorias — Lista todas las categorías."""
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("SELECT id, name FROM categories ORDER BY name")
            cats = cur.fetchall()
        return jsonify({"ok": True, "categorias": cats})
    finally:
        db.close()


# =============================================================
#  API: USUARIOS — CRUD completo
# =============================================================

@app.route('/api/usuarios', methods=['GET'])
@login_required
def api_usuarios_lista():
    """
    GET /api/usuarios?buscar=&page=1
    Lista usuarios con conteo de órdenes.
    """
    buscar   = request.args.get('buscar', '')
    page     = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    offset   = (page - 1) * per_page

    where_clause = ""
    params = []
    if buscar:
        where_clause = "WHERE u.name LIKE %s OR u.email LIKE %s"
        params = [f"%{buscar}%", f"%{buscar}%"]

    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) AS total FROM users u {where_clause}", params)
            total = cur.fetchone()['total']

            cur.execute(f"""
                SELECT u.id, u.name, u.email, u.created_at,
                       COUNT(o.id) AS total_ordenes,
                       COALESCE(SUM(o.total), 0) AS gasto_total
                FROM users u
                LEFT JOIN orders o ON o.user_id = u.id AND o.status = 'confirmed'
                {where_clause}
                GROUP BY u.id
                ORDER BY u.created_at DESC
                LIMIT %s OFFSET %s
            """, params + [per_page, offset])

            usuarios = cur.fetchall()
            for u in usuarios:
                u['created_at']   = str(u['created_at'])
                u['gasto_total']  = float(u['gasto_total'])
                u['total_ordenes']= int(u['total_ordenes'])

        return jsonify({"ok": True, "total": total, "usuarios": usuarios})
    finally:
        db.close()


@app.route('/api/usuarios', methods=['POST'])
@login_required
def api_usuario_crear():
    """
    POST /api/usuarios
    Crea un nuevo usuario. La contraseña se hashea con bcrypt.

    Body JSON: { "name": "...", "email": "...", "password": "..." }
    """
    data = request.get_json()

    name     = data.get('name', '').strip()
    email    = data.get('email', '').strip().lower()
    password = data.get('password', '')

    if not name or not email or not password:
        return jsonify({"ok": False, "error": "Nombre, email y contraseña requeridos"}), 400

    if len(password) < 6:
        return jsonify({"ok": False, "error": "La contraseña debe tener al menos 6 caracteres"}), 400

    # Hashear la contraseña antes de guardar
    hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(
                "INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
                (name, email, hashed)
            )
            user_id = cur.lastrowid
        db.commit()
        return jsonify({"ok": True, "id": user_id}), 201

    except pymysql.err.IntegrityError:
        db.rollback()
        return jsonify({"ok": False, "error": "Ya existe un usuario con ese email"}), 409
    except Exception as e:
        db.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500
    finally:
        db.close()


@app.route('/api/usuarios/<int:user_id>', methods=['PUT'])
@login_required
def api_usuario_editar(user_id):
    """
    PUT /api/usuarios/{id}
    Edita nombre y/o email. Si viene 'password', se re-hashea.
    """
    data = request.get_json()
    campos = {}

    if data.get('name'):
        campos['name'] = data['name'].strip()
    if data.get('email'):
        campos['email'] = data['email'].strip().lower()
    if data.get('password'):
        campos['password'] = bcrypt.hashpw(
            data['password'].encode('utf-8'), bcrypt.gensalt()
        ).decode('utf-8')

    if not campos:
        return jsonify({"ok": False, "error": "No hay campos para actualizar"}), 400

    set_clause = ", ".join(f"{k} = %s" for k in campos.keys())
    valores = list(campos.values()) + [user_id]

    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(f"UPDATE users SET {set_clause} WHERE id = %s", valores)
            if cur.rowcount == 0:
                return jsonify({"ok": False, "error": "Usuario no encontrado"}), 404
        db.commit()
        return jsonify({"ok": True})
    except pymysql.err.IntegrityError:
        db.rollback()
        return jsonify({"ok": False, "error": "Email ya registrado"}), 409
    except Exception as e:
        db.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500
    finally:
        db.close()


@app.route('/api/usuarios/<int:user_id>', methods=['DELETE'])
@login_required
def api_usuario_eliminar(user_id):
    """
    DELETE /api/usuarios/{id}
    Elimina un usuario. No se puede eliminar el usuario en sesión.
    """
    if user_id == session.get('user_id'):
        return jsonify({"ok": False, "error": "No puedes eliminar tu propio usuario"}), 403

    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("DELETE FROM users WHERE id = %s", (user_id,))
            if cur.rowcount == 0:
                return jsonify({"ok": False, "error": "Usuario no encontrado"}), 404
        db.commit()
        return jsonify({"ok": True})
    except Exception as e:
        db.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500
    finally:
        db.close()


# =============================================================
#  API: ÓRDENES Y BOLETOS
# =============================================================

@app.route('/api/ordenes', methods=['GET'])
@login_required
def api_ordenes_lista():
    """
    GET /api/ordenes?estado=&buscar=&page=1
    Lista todas las órdenes con sus items y datos del usuario.
    """
    estado   = request.args.get('estado', '')
    buscar   = request.args.get('buscar', '')
    page     = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    offset   = (page - 1) * per_page

    where_parts = []
    params = []

    if estado:
        where_parts.append("o.status = %s")
        params.append(estado)
    if buscar:
        where_parts.append("(u.name LIKE %s OR u.email LIKE %s)")
        params.extend([f"%{buscar}%", f"%{buscar}%"])

    where_clause = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(f"""
                SELECT COUNT(*) AS total
                FROM orders o JOIN users u ON u.id = o.user_id
                {where_clause}
            """, params)
            total = cur.fetchone()['total']

            cur.execute(f"""
                SELECT o.id, u.name AS usuario, u.email,
                       o.total, o.service_fee, o.payment_method,
                       o.status, o.created_at,
                       COUNT(oi.id) AS items,
                       SUM(oi.quantity) AS boletos
                FROM orders o
                JOIN users u ON u.id = o.user_id
                LEFT JOIN order_items oi ON oi.order_id = o.id
                {where_clause}
                GROUP BY o.id
                ORDER BY o.created_at DESC
                LIMIT %s OFFSET %s
            """, params + [per_page, offset])

            ordenes = cur.fetchall()
            for o in ordenes:
                o['created_at'] = str(o['created_at'])
                o['total']      = float(o['total'])
                o['service_fee']= float(o['service_fee'])
                o['items']      = int(o['items'] or 0)
                o['boletos']    = int(o['boletos'] or 0)

        return jsonify({"ok": True, "total": total, "ordenes": ordenes})
    finally:
        db.close()


@app.route('/api/ordenes/<int:orden_id>', methods=['GET'])
@login_required
def api_orden_detalle(orden_id):
    """
    GET /api/ordenes/{id}
    Detalle completo de una orden: cabecera + items + boletos individuales.
    """
    db = get_db()
    try:
        with db.cursor() as cur:
            # Cabecera de la orden
            cur.execute("""
                SELECT o.*, u.name AS usuario, u.email
                FROM orders o JOIN users u ON u.id = o.user_id
                WHERE o.id = %s
            """, (orden_id,))
            orden = cur.fetchone()
            if not orden:
                return jsonify({"ok": False, "error": "Orden no encontrada"}), 404
            orden['created_at'] = str(orden['created_at'])
            orden['total']      = float(orden['total'])
            orden['service_fee']= float(orden['service_fee'])

            # Items de la orden
            cur.execute("""
                SELECT oi.id, tt.name AS tipo_boleto, e.title AS evento,
                       oi.quantity, oi.unit_price
                FROM order_items oi
                JOIN ticket_types tt ON tt.id = oi.ticket_type_id
                JOIN events e ON e.id = tt.event_id
                WHERE oi.order_id = %s
            """, (orden_id,))
            items = cur.fetchall()
            for item in items:
                item['unit_price'] = float(item['unit_price'])

            orden['items'] = items

            # Boletos individuales emitidos
            cur.execute("""
                SELECT t.folio, t.seat, t.status, tt.name AS tipo
                FROM tickets t
                JOIN order_items oi ON oi.id = t.order_item_id
                JOIN ticket_types tt ON tt.id = oi.ticket_type_id
                WHERE oi.order_id = %s
            """, (orden_id,))
            orden['boletos'] = cur.fetchall()

        return jsonify({"ok": True, "orden": orden})
    finally:
        db.close()


@app.route('/api/ordenes', methods=['POST'])
@login_required
def api_orden_crear():
    """
    POST /api/ordenes
    Registra una nueva compra. Descuenta disponibilidad y genera boletos individuales.

    Body JSON:
    {
      "user_id": 1,
      "payment_method": "visa",
      "items": [
        { "ticket_type_id": 1, "quantity": 2 }
      ]
    }
    """
    data = request.get_json()
    user_id        = data.get('user_id')
    payment_method = data.get('payment_method', 'visa')
    items          = data.get('items', [])

    if not user_id or not items:
        return jsonify({"ok": False, "error": "user_id e items requeridos"}), 400

    db = get_db()
    try:
        subtotal = 0.0
        items_con_precio = []  # Guardamos los precios para calcular totales

        with db.cursor() as cur:
            # ── Validar disponibilidad y calcular subtotal ──
            for item in items:
                tt_id = item.get('ticket_type_id')
                qty   = int(item.get('quantity', 1))

                if qty <= 0:
                    return jsonify({"ok": False, "error": "Cantidad debe ser mayor a 0"}), 400

                cur.execute(
                    "SELECT id, name, price, available FROM ticket_types WHERE id = %s FOR UPDATE",
                    (tt_id,)
                )
                tt = cur.fetchone()
                if not tt:
                    return jsonify({"ok": False, "error": f"Tipo de boleto {tt_id} no existe"}), 404
                if tt['available'] < qty:
                    return jsonify({
                        "ok": False,
                        "error": f"No hay suficientes boletos de tipo '{tt['name']}' (disponibles: {tt['available']})"
                    }), 409

                subtotal += float(tt['price']) * qty
                items_con_precio.append({**item, "price": float(tt['price']), "qty": qty, "name": tt['name']})

            # ── Calcular cargo de servicio (10%) ─────────────
            service_fee = round(subtotal * 0.10, 2)
            total       = round(subtotal + service_fee, 2)

            # ── Insertar la orden ─────────────────────────────
            cur.execute("""
                INSERT INTO orders (user_id, total, service_fee, payment_method, status)
                VALUES (%s, %s, %s, %s, 'confirmed')
            """, (user_id, total, service_fee, payment_method))
            orden_id = cur.lastrowid

            # ── Insertar items y generar boletos individuales ─
            for item in items_con_precio:
                cur.execute("""
                    INSERT INTO order_items (order_id, ticket_type_id, quantity, unit_price)
                    VALUES (%s, %s, %s, %s)
                """, (orden_id, item['ticket_type_id'], item['qty'], item['price']))
                oi_id = cur.lastrowid

                # Un ticket por cada boleto comprado
                for _ in range(item['qty']):
                    folio = generar_folio()
                    cur.execute("""
                        INSERT INTO tickets (order_item_id, user_id, folio, seat)
                        VALUES (%s, %s, %s, 'General')
                    """, (oi_id, user_id, folio))

                # Descontar disponibilidad
                cur.execute("""
                    UPDATE ticket_types SET available = available - %s WHERE id = %s
                """, (item['qty'], item['ticket_type_id']))

        db.commit()
        return jsonify({"ok": True, "orden_id": orden_id, "total": total}), 201

    except Exception as e:
        db.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500
    finally:
        db.close()


@app.route('/api/ordenes/<int:orden_id>/cancelar', methods=['POST'])
@login_required
def api_orden_cancelar(orden_id):
    """
    POST /api/ordenes/{id}/cancelar
    Cancela una orden y restaura la disponibilidad de los boletos.
    """
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("SELECT status FROM orders WHERE id = %s", (orden_id,))
            orden = cur.fetchone()

            if not orden:
                return jsonify({"ok": False, "error": "Orden no encontrada"}), 404
            if orden['status'] == 'cancelled':
                return jsonify({"ok": False, "error": "La orden ya está cancelada"}), 400

            # Restaurar disponibilidad por cada item
            cur.execute("""
                SELECT ticket_type_id, quantity FROM order_items WHERE order_id = %s
            """, (orden_id,))
            items = cur.fetchall()

            for item in items:
                cur.execute("""
                    UPDATE ticket_types SET available = available + %s WHERE id = %s
                """, (item['quantity'], item['ticket_type_id']))

            # Cancelar los boletos individuales
            cur.execute("""
                UPDATE tickets t
                JOIN order_items oi ON oi.id = t.order_item_id
                SET t.status = 'cancelled'
                WHERE oi.order_id = %s
            """, (orden_id,))

            # Cancelar la orden
            cur.execute("UPDATE orders SET status = 'cancelled' WHERE id = %s", (orden_id,))

        db.commit()
        return jsonify({"ok": True})
    except Exception as e:
        db.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500
    finally:
        db.close()


# =============================================================
#  PUNTO DE ENTRADA
# =============================================================

if __name__ == '__main__':
    # debug=True recarga el servidor al guardar cambios (solo para desarrollo)
    app.run(debug=True, host='0.0.0.0', port=5000)
