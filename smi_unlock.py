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
