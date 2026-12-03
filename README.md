# 🛠️ SMI SM3267 USB Unlocker (Linux Native Tool)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.6+](https://img.shields.io/badge/python-3.6+-blue.svg)](https://www.python.org/downloads/)
[![Platform: Linux](https://img.shields.io/badge/Platform-Linux-lightgrey.svg)](https://kernel.org/)

> **Resumen Ejecutivo:** Una herramienta nativa y profesional para Linux que desbloquea pendrives USB basados en el controlador Silicon Motion **SM3267L-AE** que han quedado atascados en modo de solo lectura (*Write Protect*) a nivel de firmware.

Tradicionalmente, la única forma de recuperar estos dispositivos (como el *Dell Recovery USB* o pendrives genéricos con chip SMI) es utilizando herramientas propietarias y de dudosa procedencia para Windows, como **SMI MPTool**.

Este proyecto documenta la **ingeniería inversa** del protocolo de comunicación y proporciona un script en Python para realizar el desbloqueo directamente desde Linux, eliminando por completo la necesidad de máquinas virtuales, instalaciones de Windows o software de terceros.

## ✨ Características Principales
*   **Menú Interactivo:** Detecta y muestra únicamente los dispositivos USB conectados, evitando seleccionar por error discos duros internos.
*   **Verificación de Hardware (VID/PID):** Comprueba el ID del fabricante antes de enviar comandos de bajo nivel para no dañar otros controladores.
*   **Desmontaje Automático:** Libera las particiones del sistema operativo (`umount`) antes de inyectar los comandos SCSI.
*   **Sistema de Logs:** Guarda un registro detallado en `smi_unlock.log` de todas las operaciones para facilitar la depuración.
*   **Manejo de Interrupciones:** Captura `Ctrl+C` para detener la ejecución de forma segura sin dejar el pendrive en un estado inconsistente.
*   **Salida Visual (ANSI Colors):** Interfaz de consola con colores para identificar éxitos (verde), errores (rojo) y advertencias (amarillo).

![SMI Unlock](img/t1.png)

---

## 🛑 Contexto Técnico (El Problema)

Ciertos pendrives comerciales (frecuentemente usados como medios de recuperación de Dell, HP, etc.) utilizan controladores **Silicon Motion (SMI)**. Por seguridad, protección contra escritura de fábrica o fallos de firmware, el controlador activa un bloqueo de hardware que impide cualquier escritura. El sistema operativo lo detecta como un disco de solo lectura (`RO=1`).

**Caso de estudio documentado y probado con éxito:**

| Componente | Especificación |
| :--- | :--- |
| **Dispositivo** | Dell Recovery USB (MA LABS, Inc.) |
| **VID / PID** | `1b8f:0338` |
| **Controlador** | Silicon Motion **SM3267L-AE** |
| **Memoria NAND** | Micron **29F64G08CBABA** (8 GB) |
| **Síntoma** | `Write Protect is on` / `blockdev --getro = 1` |

---

## ⚙️ Requisitos del Sistema

Para ejecutar esta herramienta necesitas un sistema Linux (probado en Fedora; debería funcionar en cualquier distribución), las utilidades SCSI de Linux (`sg3_utils`) y Python 3.

### Fedora / RHEL / openSUSE

```bash
sudo dnf install sg3_utils python3
```

### Debian / Ubuntu / Mint

```bash
sudo apt update && sudo apt install sg3-utils python3
```

### Arch Linux / Manjaro

```bash
sudo pacman -S sg3_utils python
```

---

## 📂 Estructura del Repositorio

```text
.
├── README.md        # Este archivo: documentación completa del proyecto
├── LICENSE          # Licencia MIT
├── .gitignore       # Excluye el log generado por la herramienta
└── smi_unlock.py    # La herramienta de desbloqueo
```

---

## 🚀 Instalación y Uso

### 1. Clonar o descargar el repositorio

```bash
git clone https://github.com/tu-usuario/smi-usb-unlocker.git
cd smi-usb-unlocker
```

> Sustituye `tu-usuario` por tu nombre de usuario real de GitHub.

### 2. Identificar el dispositivo bloqueado

Conecta el pendrive bloqueado a tu computadora y ejecuta:

```bash
lsblk -o NAME,RO,SIZE,MOUNTPOINTS
```

Busca tu pendrive en la lista. La columna `RO` (Read-Only) debe indicar `1`. Anota su ruta (por ejemplo: `/dev/sdc`). **Asegúrate de no equivocarte con el disco de tu sistema operativo.**

> 💡 **Consejo:** puedes saltarte este paso manual: al ejecutar `smi_unlock.py` sin argumentos, él mismo detecta los dispositivos USB/removibles conectados y te deja elegir el pendrive desde un menú (ver paso 3).

### 3. Ejecutar la herramienta de desbloqueo

El script `smi_unlock.py` ya viene incluido en el repositorio. Ejecútalo con `sudo` (los privilegios de superusuario son obligatorios para hablar con el controlador):

```bash
chmod +x smi_unlock.py
sudo python3 smi_unlock.py
```

Ejecutado **sin argumentos**, el script detecta automáticamente los dispositivos USB/removibles conectados (vía `lsblk`) y te muestra un **menú** para elegir el pendrive sobre el que actuar. También puedes indicar el dispositivo directamente:

```bash
sudo python3 smi_unlock.py /dev/sdX
```

(Reemplaza `/dev/sdX` por tu dispositivo, por ejemplo, `/dev/sdc`).

Antes de enviar nada al chip, el script aplica sus capas de seguridad:

1. **Verificación de hardware:** lee el VID/PID con `udevadm` y comprueba que el fabricante sea un Silicon Motion conocido; si no lo es, exige escribir `IGNORAR` para continuar.
2. **Confirmación explícita:** te pide escribir el **nombre del dispositivo** (por ejemplo, `sdb`) — así no hay confirmaciones accidentales.
3. **Desmontaje automático:** libera con `umount` cualquier partición montada del pendrive.
4. **Registro:** toda la operación queda guardada en `smi_unlock.log`.

Si escribes el nombre correcto, envía la secuencia exacta de comandos de reinicio y desbloqueo al controlador y verifica el resultado.

### 4. Verificar y formatear

Si el script tiene éxito, vuelve a ejecutar `lsblk` y verifica que la columna `RO` ahora sea `0`.

Para dejarlo como nuevo y borrar cualquier rastro del firmware anterior, puedes formatearlo en FAT32 (asegúrate de usar la ruta correcta):

```bash
sudo mkfs.vfat -I /dev/sdX
```

---

## 🐍 Código Fuente Completo (Python)

El código fuente está incluido en el repositorio como [`smi_unlock.py`](smi_unlock.py). Por transparencia y para que puedas auditarlo sin clonar nada, aquí está el código completo:

```python
#!/usr/bin/env python3
import subprocess
import sys
import os
import time
import json
import datetime
import signal

# ==========================================
# CONFIGURACIÓN DE COLORES PARA LA TERMINAL
# ==========================================
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

# ==========================================
# COMANDOS VENDOR-SPECIFIC (SILICON MOTION)
# ==========================================
CMD_WRITE_REG = ["f0", "04", "d8", "00", "00", "00"]
CMD_READ_REG  = ["f0", "03", "00", "00", "00", "00"]
CMD_RESET     = ["f0", "06", "00", "00", "00", "00"]
CMD_UNLOCK_1  = ["f0", "f0", "03", "ff", "fe", "6d"]
CMD_UNLOCK_2  = ["f0", "f0", "03", "ff", "fe", "76"]

LOG_FILE = "smi_unlock.log"
KNOWN_SMI_VIDS = ["1b8f", "090c", "13fe", "1e3d", "abcd"]

def log(msg, color=None, end="\n"):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean_msg = msg.replace(Colors.HEADER, '').replace(Colors.BLUE, '').replace(Colors.CYAN, '').replace(Colors.GREEN, '').replace(Colors.WARNING, '').replace(Colors.FAIL, '').replace(Colors.ENDC, '').replace(Colors.BOLD, '')
    try:
        with open(LOG_FILE, "a") as f:
            f.write(f"[{timestamp}] {clean_msg}\n")
    except OSError:
        pass  # Si no se puede escribir el log, seguimos igualmente
    if color:
        print(f"{color}{msg}{Colors.ENDC}", end=end)
    else:
        print(msg, end=end)

def signal_handler(sig, frame):
    print(f"\n\n{Colors.FAIL}🛑 ¡Interrupción detectada! Deteniendo la secuencia de forma segura...{Colors.ENDC}")
    log("El usuario interrumpió la ejecución (Ctrl+C).", color=Colors.WARNING)
    sys.exit(1)

def check_root():
    if os.geteuid() != 0:
        log("❌ Error: Este script debe ejecutarse con privilegios de superusuario.", Colors.FAIL)
        log(f"   Intenta con: sudo python3 {sys.argv[0]}")
        sys.exit(1)

def check_dependencies():
    if subprocess.run(["which", "sg_raw"], capture_output=True).returncode != 0:
        log("❌ Error: 'sg_raw' no está instalado. Ejecuta: sudo dnf install sg3_utils", color=Colors.FAIL)
        sys.exit(1)

def get_device_vid_pid(device):
    try:
        result = subprocess.run(["udevadm", "info", "--query=property", f"--name={os.path.basename(device)}"], capture_output=True, text=True, check=True)
        vid, pid = None, None
        for line in result.stdout.splitlines():
            if line.startswith("ID_VENDOR_ID="): vid = line.split("=")[1].strip().lower()
            elif line.startswith("ID_MODEL_ID="): pid = line.split("=")[1].strip().lower()
        return vid, pid
    except Exception: return None, None

def run_sg_raw(device, cdb, description):
    log(f"  -> Enviando {description} ({' '.join(cdb)})...", end=" ", color=Colors.CYAN)
    try:
        subprocess.run(["sg_raw", "-v", device] + cdb, capture_output=True, text=True, check=True)
        log("✅ OK", color=Colors.GREEN)
        return True
    except subprocess.CalledProcessError as e:
        if "Invalid command operation code" in (e.stderr or ""):
            log("❌ Error: El controlador no reconoce este comando.", color=Colors.FAIL)
        else:
            log(f"❌ Error: {(e.stderr or '').strip()}", color=Colors.FAIL)
        return False

def check_read_only(device):
    try:
        with open(f"/sys/block/{os.path.basename(device)}/ro", "r") as f: return f.read().strip() == "1"
    except FileNotFoundError: return None

def get_usb_drives():
    try:
        result = subprocess.run(["lsblk", "-J", "-d", "-o", "NAME,TRAN,RM,SIZE,MODEL"], capture_output=True, text=True, check=True)
        drives = []
        for dev in json.loads(result.stdout).get("blockdevices", []):
            if dev.get("tran") == "usb" or dev.get("rm") in [True, "1"]:
                drives.append({"name": dev['name'], "path": f"/dev/{dev['name']}", "size": dev.get("size", "N/A"), "model": (dev.get("model") or "Desconocido").strip()})
        return drives
    except Exception: return []

def desmontar_dispositivo(device):
    log(f"  -> Desmontando particiones de {device}...", color=Colors.CYAN, end=" ")
    res = subprocess.run(f"umount {device}* 2>/dev/null", shell=True)
    if res.returncode == 0:
        log("✅ OK", color=Colors.GREEN)
    else:
        log("ℹ️  (Libre)", color=Colors.BLUE)
    time.sleep(0.5)

def seleccionar_dispositivo():
    drives = get_usb_drives()
    if not drives:
        log("❌ No se encontraron dispositivos USB conectados.", color=Colors.FAIL)
        sys.exit(1)
    log("\n🔍 Dispositivos USB detectados:", color=Colors.BOLD)
    for i, drive in enumerate(drives):
        log(f"  [{i + 1}] {drive['path']}  -  {drive['size']:>7}  -  {drive['model']}")
    while True:
        try:
            opcion = input(f"\n{Colors.BOLD}👉 Selecciona el número del dispositivo (0 para cancelar): {Colors.ENDC}").strip()
            if opcion == "0":
                log("Operación cancelada.", color=Colors.WARNING)
                sys.exit(0)
            idx = int(opcion) - 1
            if 0 <= idx < len(drives): return drives[idx]
            else: log("❌ Número inválido.", color=Colors.FAIL)
        except ValueError:
            log("❌ Introduce un número válido.", color=Colors.FAIL)

def main():
    signal.signal(signal.SIGINT, signal_handler)
    check_root()
    check_dependencies()

    log(f"{Colors.HEADER}{Colors.BOLD}============================================================")
    log(" 🔧 HERRAMIENTA DE DESBLOQUEO SILICON MOTION (SMI) - LINUX")
    log(f"============================================================{Colors.ENDC}")

    if len(sys.argv) == 2:
        device = sys.argv[1]
    elif len(sys.argv) == 1:
        device = seleccionar_dispositivo()['path']
    else:
        log(f"Uso: {sys.argv[0]} [/dev/sdX]", color=Colors.WARNING)
        sys.exit(1)

    if not os.path.exists(device):
        log(f"\n❌ Error: El dispositivo {device} no existe.", color=Colors.FAIL)
        sys.exit(1)

    log(f"\n{Colors.BOLD}🔍 Verificando hardware del dispositivo {device}...{Colors.ENDC}")
    vid, pid = get_device_vid_pid(device)
    if not vid or not pid:
        log("⚠️  Advertencia: No se pudo leer el VID/PID.", color=Colors.WARNING)
        if input(f"{Colors.BOLD}¿Continuar de todos modos? (SI/no): {Colors.ENDC}").strip().upper() != "SI":
            sys.exit(0)
    else:
        log(f"   Fabricante (VID): {vid}\n   Producto   (PID): {pid}")
        if vid not in KNOWN_SMI_VIDS:
            log(f"\n🚨 PELIGRO: El VID '{vid}' no es un SMI conocido.", color=Colors.FAIL)
            if input(f"{Colors.BOLD}Escribe 'IGNORAR' para continuar bajo tu propio riesgo: {Colors.ENDC}").strip().upper() != "IGNORAR":
                sys.exit(0)
        else:
            log("✅ Fabricante reconocido como Silicon Motion.", color=Colors.GREEN)

    log(f"\n{Colors.BOLD}Dispositivo objetivo:{Colors.ENDC} {device}")
    is_ro = check_read_only(device)
    if is_ro is True:
        log("Estado actual: 🔒 BLOQUEADO (Read-Only)", color=Colors.WARNING)
    elif is_ro is False:
        log("Estado actual: 🔓 DESBLOQUEADO (Read-Write)", color=Colors.GREEN)
    else:
        log("Estado actual: ❓ Desconocido", color=Colors.WARNING)

    log("\n⚠️  ADVERTENCIA: Comandos de bajo nivel (SCSI).", color=Colors.FAIL)
    log(f"Para confirmar, escribe el nombre del dispositivo (ej. {os.path.basename(device)}):")
    if input(f"{Colors.BOLD}> {Colors.ENDC}").strip() != os.path.basename(device):
        log("❌ Confirmación incorrecta. Operación cancelada.", color=Colors.FAIL)
        sys.exit(0)

    desmontar_dispositivo(device)

    log(f"\n{Colors.BOLD}[+] Iniciando secuencia de desbloqueo...{Colors.ENDC}")
    run_sg_raw(device, CMD_READ_REG, "Leer Registro")
    time.sleep(0.1)
    run_sg_raw(device, CMD_WRITE_REG, "Escribir Registro")
    time.sleep(0.1)
    run_sg_raw(device, CMD_UNLOCK_1, "Desbloqueo 1")
    time.sleep(0.1)
    run_sg_raw(device, CMD_UNLOCK_2, "Desbloqueo 2")
    time.sleep(0.1)
    run_sg_raw(device, CMD_RESET, "Reset")
    time.sleep(1)

    log(f"\n{Colors.BOLD}[+] Verificando resultado final...{Colors.ENDC}")
    is_ro_after = True
    for i in range(5):
        time.sleep(0.5)
        is_ro_after = check_read_only(device)
        if is_ro_after is False:
            break
        log(f"    Esperando re-evaluación... ({i+1}/5)", color=Colors.BLUE)

    if is_ro_after is False:
        log("🎉 ¡ÉXITO! El dispositivo ahora es de Lectura/Escritura (RO=0).", color=Colors.GREEN + Colors.BOLD)
        log("Puedes formatearlo con GParted o mkfs.", color=Colors.GREEN)
    elif is_ro_after is True:
        log("😞 El dispositivo sigue bloqueado (RO=1).", color=Colors.FAIL)
        log("💡 Prueba a desconectar y volver a conectar el pendrive físicamente.", color=Colors.WARNING)
    else:
        log("No se pudo verificar el estado. Revisa con: lsblk -o NAME,RO", color=Colors.WARNING)

    log(f"\n💾 Todos los detalles se han guardado en: {LOG_FILE}", color=Colors.BLUE)

if __name__ == "__main__":
    main()
```

---

## 🔬 ¿Cómo funciona? (Ingeniería Inversa)

Dado que el protocolo de producción de Silicon Motion es 100% propietario y no está documentado, la herramienta se creó mediante un proceso de *reverse engineering*:

1. **Virtualización:** Se ejecutó la herramienta oficial SMI MPTool en una máquina virtual con Windows 10 (usando GNOME Boxes / QEMU-KVM) y se pasó el USB a la VM mediante *USB passthrough*.
2. **Captura:** Usando `usbmon` (el sniffer de USB del kernel de Linux) y `tcpdump` en el sistema anfitrión (Fedora), se grabó cada byte del tráfico entre MPTool y el controlador: **120.754 paquetes** en un archivo `.pcap` de más de 100 MB.
3. **Análisis:** La pista clave fue encontrar repetidamente la secuencia `55 53 42 43` (`USBC` en orden *little-endian*), la firma de cada *Command Block Wrapper* (CBW). Eso reveló que MPTool no utiliza un protocolo USB crudo, sino el estándar USB Mass Storage *Bulk-Only*, enviando bloques de comandos SCSI (CDB), los mismos que usa un disco duro normal.
4. **Extracción:** Con scripts de Python y `tshark`, se filtraron los comandos SCSI estándar (lectura/escritura) y se aislaron los *Vendor-Specific* (propietarios de Silicon Motion) hasta dar con la secuencia exacta de desbloqueo.

### Los Comandos Secretos (CDBs)

Estos son los comandos hexadecimales que el software de Windows inyecta en el chip para desactivar el bloqueo:

```text
# Comandos Vendor-Specific descubiertos para SM3267
f0 04 d8 00 00 00  -> Write Register (Configuración)
f0 03 00 00 00 00  -> Read Register
f0 06 00 00 00 00  -> Reset Controller
f0 f0 03 ff fe 6d  -> Comando de Desbloqueo 1
f0 f0 03 ff fe 76  -> Comando de Desbloqueo 2
```

(El script utiliza la herramienta `sg_raw` de la suite `sg3_utils` para inyectar estos comandos directamente al dispositivo).

---

## 📄 Licencia

Este proyecto se distribuye bajo la **MIT License**. Consulta el archivo [`LICENSE`](LICENSE) para el texto completo.

---

## ⚠️ Descargo de Responsabilidad

- Esta herramienta interactúa directamente con el firmware de tu dispositivo a nivel de hardware (SCSI). **Úsalo bajo tu propio riesgo.**
- Asegúrate de identificar correctamente el dispositivo (`/dev/sdX`): enviar comandos SCSI de bajo nivel a un disco duro principal (como el disco donde tienes instalado tu sistema operativo) podría causar **pérdida de datos irreversible**.
- La herramienta está diseñada específicamente para el controlador **SM3267**, pero la metodología (captura de tráfico + `sg_raw`) es extrapolable a otros controladores de la familia Silicon Motion.
