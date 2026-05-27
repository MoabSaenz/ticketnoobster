# TicketApp — Sistema de Gestión de Boletos

Panel de administración web para gestionar eventos, usuarios, órdenes y boletos. Construido con **Flask + MySQL + HTML/CSS/JS puro**.

---

## Índice

1. [Estructura del proyecto](#estructura)
2. [Requisitos](#requisitos)
3. [Instalación paso a paso](#instalación)
4. [Configuración](#configuración)
5. [Ejecutar el servidor](#ejecutar)
6. [Módulos del sistema](#módulos)
7. [API Reference](#api-reference)
8. [Arquitectura y decisiones de diseño](#arquitectura)

---

## Estructura del proyecto {#estructura}

```
ticketapp/
│
├── app.py                  # Servidor Flask + todas las APIs
├── config.py               # Credenciales de MySQL y clave secreta
├── requirements.txt        # Dependencias de Python
├── README.md               # Esta documentación
│
├── templates/              # Páginas HTML (renderizadas por Flask/Jinja2)
│   ├── base.html           # Layout base: sidebar, modal, toast
│   ├── login.html          # Página de inicio de sesión
│   ├── dashboard.html      # Panel con estadísticas y gráficas
│   ├── eventos.html        # CRUD de eventos
│   ├── usuarios.html       # CRUD de usuarios
│   └── ordenes.html        # Gestión de órdenes y boletos
│
└── static/
    ├── css/
    │   └── style.css       # Todos los estilos del panel admin
    └── js/
        └── main.js         # Funciones compartidas (modal, toast, etc.)
```

---

## Requisitos {#requisitos}

- **Python 3.9+**
- **MySQL 5.7+ o 8.0+** (con la base de datos `ticketapp` ya creada)
- **pip** (gestor de paquetes de Python)
- Conexión a internet para cargar fuentes e iconos (Google Fonts + Tabler Icons via CDN)

---

## Instalación paso a paso {#instalación}

### 1. Coloca el proyecto en tu equipo

Descomprime o clona la carpeta `ticketapp/` en cualquier directorio, por ejemplo:

```
C:\Users\TuUsuario\proyectos\ticketapp\     (Windows)
/home/tuusuario/proyectos/ticketapp/         (Linux/Mac)
```

### 2. Crea la base de datos

Abre tu cliente MySQL (MySQL Workbench, DBeaver, o terminal) y ejecuta el archivo `database.sql` que ya tienes:

```bash
mysql -u root -p < database.sql
```

O manualmente pega el contenido del archivo en tu cliente SQL.

### 3. Crea un entorno virtual (recomendado)

```bash
# Crear entorno virtual
python -m venv venv

# Activar en Windows
venv\Scripts\activate

# Activar en Mac/Linux
source venv/bin/activate
```

### 4. Instala las dependencias

```bash
pip install -r requirements.txt
```

Esto instala:
- `flask` — el servidor web
- `pymysql` — conector de Python a MySQL
- `bcrypt` — para verificar contraseñas hasheadas
- `flask-cors` — soporte de CORS por si acaso

### 5. Configura las credenciales

Abre `config.py` y edita con tus datos de MySQL:

```python
DB_HOST     = "localhost"
DB_PORT     = 3306
DB_USER     = "root"
DB_PASSWORD = "tu_contraseña_aqui"   # ← CAMBIA ESTO
DB_NAME     = "ticketapp"
SECRET_KEY  = "cambia-esta-clave-secreta-2026"
```

---

## Ejecutar el servidor {#ejecutar}

```bash
python app.py
```

Verás algo como:

```
 * Running on http://0.0.0.0:5000
 * Debug mode: on
```

Abre tu navegador en: **http://localhost:5000**

Serás redirigido automáticamente al login.

### Credenciales de prueba (usuario demo)

| Campo | Valor |
|-------|-------|
| Email | `ana@email.com` |
| Contraseña | `demo1234` |

---

## Módulos del sistema {#módulos}

### Login (`/login`)

- Autenticación real contra la tabla `users`
- Contraseñas verificadas con **bcrypt** (compatible con los hashes ya en la BD)
- Sesión guardada en cookie de servidor (Flask sessions)
- Todas las rutas están protegidas; sin sesión redirige al login

### Dashboard (`/dashboard`)

- **4 tarjetas de resumen**: total de eventos, usuarios, órdenes confirmadas e ingresos
- **Gráfica de barras**: ingresos por mes (últimos 6 meses), dibujada con SVG puro, sin librerías externas
- **Gráfica de dona**: tickets vendidos por categoría, también SVG puro
- **Tabla de próximos eventos**: ordenados por fecha ascendente
- **Tabla de órdenes recientes**: las últimas 5 órdenes confirmadas

### Eventos (`/eventos`)

- **Listar** eventos con búsqueda (título/sede) y filtro por categoría
- **Crear** un evento nuevo con sus tipos de boleto
- **Editar** cualquier campo del evento
- **Eliminar** (borra en cascada ticket_types y order_items gracias al esquema SQL)
- Paginación de 20 registros por página

### Usuarios (`/usuarios`)

- **Listar** usuarios con número de órdenes y gasto total acumulado
- **Crear** usuario nuevo (contraseña hasheada automáticamente con bcrypt)
- **Editar** nombre, email y/o contraseña
- **Eliminar** (protegido: no puedes eliminar tu propio usuario)
- Búsqueda por nombre o email

### Órdenes (`/ordenes`)

- **Listar** todas las órdenes con filtro por estado y búsqueda por usuario
- **Ver detalle**: items de la orden + folios de boletos individuales emitidos
- **Cancelar** una orden (restaura la disponibilidad de boletos automáticamente)
- **Crear** orden manualmente: selecciona usuario, evento y cantidades por tipo de boleto

---

## API Reference {#api-reference}

Todas las rutas de API requieren sesión activa (devuelven `401` si no hay sesión).

### Autenticación

| Método | Ruta | Descripción |
|--------|------|-------------|
| `POST` | `/api/login` | Inicia sesión. Body: `{ email, password }` |
| `POST` | `/api/logout` | Cierra la sesión activa |

### Dashboard

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/api/dashboard/stats` | Estadísticas generales + datos para gráficas |

### Eventos

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/api/eventos` | Lista eventos. Params: `buscar`, `categoria`, `page` |
| `GET` | `/api/eventos/{id}` | Detalle de un evento con sus ticket_types |
| `POST` | `/api/eventos` | Crea un evento nuevo |
| `PUT` | `/api/eventos/{id}` | Edita un evento existente |
| `DELETE` | `/api/eventos/{id}` | Elimina un evento |

### Categorías

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/api/categorias` | Lista todas las categorías |

### Usuarios

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/api/usuarios` | Lista usuarios. Params: `buscar`, `page` |
| `POST` | `/api/usuarios` | Crea un usuario nuevo |
| `PUT` | `/api/usuarios/{id}` | Edita un usuario |
| `DELETE` | `/api/usuarios/{id}` | Elimina un usuario |

### Órdenes

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/api/ordenes` | Lista órdenes. Params: `estado`, `buscar`, `page` |
| `GET` | `/api/ordenes/{id}` | Detalle de una orden |
| `POST` | `/api/ordenes` | Crea una orden nueva |
| `POST` | `/api/ordenes/{id}/cancelar` | Cancela una orden y restaura disponibilidad |

---

## Arquitectura y decisiones de diseño {#arquitectura}

### ¿Por qué Flask sin blueprints?

El objetivo es un proyecto sencillo y mantenible. Todo el backend está en **un solo archivo `app.py`**, con secciones bien comentadas. No hay blueprints, factories ni capas de repositorio porque para el tamaño de este proyecto sería sobre-ingeniería.

### ¿Por qué `pymysql` directo y no un ORM?

SQLAlchemy añade abstracción pero también complejidad. Con `pymysql` el SQL es explícito: puedes leerlo, depurarlo y modificarlo sin conocer ningún ORM. Cada función abre su propia conexión y la cierra en el bloque `finally`, lo que es suficiente para un entorno local con pocos usuarios concurrentes.

### ¿Por qué Jinja2 (templates del servidor) en vez de una SPA?

Simplicidad. No necesitas un servidor Node, no necesitas compilar nada, no hay separación frontend/backend que sincronizar. Flask sirve el HTML completo y el JavaScript en cada página solo maneja los datos dinámicos (fetch + DOM manipulation).

### Seguridad básica implementada

- Contraseñas con **bcrypt** (factor de costo 12)
- Sesiones del lado del servidor (la cookie solo guarda un ID cifrado)
- El decorador `@login_required` protege todas las rutas
- No se puede eliminar el usuario en sesión activa
- Transacciones MySQL con `rollback` en caso de error

### Flujo de una compra (POST /api/ordenes)

```
1. Validar que los ticket_types existen y tienen disponibilidad
2. Calcular subtotal + cargo de servicio (10%)
3. INSERT en orders
4. Por cada item: INSERT en order_items
5. Por cada boleto individual: INSERT en tickets con folio único
6. UPDATE ticket_types.available (descontar)
7. COMMIT (o ROLLBACK si algo falla)
```

---

## Solución de problemas comunes

**Error: `Can't connect to MySQL server`**
→ Verifica que MySQL esté corriendo y que las credenciales en `config.py` sean correctas.

**Error: `Access denied for user`**
→ El usuario de MySQL no tiene permisos sobre la base `ticketapp`. Ejecuta:
```sql
GRANT ALL PRIVILEGES ON ticketapp.* TO 'tuusuario'@'localhost';
FLUSH PRIVILEGES;
```

**La página carga pero dice "No autenticado"**
→ La sesión expiró. Vuelve a `http://localhost:5000/login`.

**Los estilos no cargan**
→ Asegúrate de que la carpeta `static/` está dentro de `ticketapp/` al mismo nivel que `app.py`.
