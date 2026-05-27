# =============================================================
#  config.py — Configuración de conexión a MySQL
#  TicketApp · Sistema de gestión de boletos
# =============================================================
#
#  INSTRUCCIONES:
#  Edita las variables de abajo con tus credenciales de MySQL
#  antes de ejecutar la aplicación.
# =============================================================

# ── Credenciales de MySQL ─────────────────────────────────────
DB_HOST     = "localhost"   # Servidor de MySQL (normalmente localhost)
DB_PORT     = 3306          # Puerto por defecto de MySQL
DB_USER     = "root"        # Tu usuario de MySQL
DB_PASSWORD = "M@RLEn1525190823"            # Tu contraseña de MySQL  ← CAMBIA ESTO
DB_NAME     = "ticketapp"   # Nombre de la base de datos

# ── Clave secreta para sesiones Flask ─────────────────────────
# Usa una cadena aleatoria larga; en producción guárdala en variable de entorno.
SECRET_KEY  = "cambia-esta-clave-secreta-2026"
