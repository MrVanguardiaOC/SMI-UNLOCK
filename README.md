# 🛠️ SMI SM3267 USB Unlocker (Linux Native Tool)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.6+](https://img.shields.io/badge/python-3.6+-blue.svg)](https://www.python.org/downloads/)
[![Platform: Linux](https://img.shields.io/badge/Platform-Linux-lightgrey.svg)](https://kernel.org/)

> **Resumen Ejecutivo:** Una herramienta nativa de Linux para desbloquear pendrives USB basados en el controlador Silicon Motion **SM3267L-AE** que han quedado atascados en modo de solo lectura (*Write Protect*) a nivel de firmware.

Tradicionalmente, la única forma de recuperar estos dispositivos (como el *Dell Recovery USB* o pendrives genéricos con chip SMI) es utilizando herramientas propietarias y de dudosa procedencia para Windows, como **SMI MPTool**. 

Este proyecto documenta la **ingeniería inversa** del protocolo de comunicación y proporciona un script en Python para realizar el desbloqueo directamente desde Linux, eliminando por completo la necesidad de máquinas virtuales, instalaciones de Windows o software de terceros.

---

## 📋 Tabla de Contenidos
1. [Contexto Técnico (El Problema)](#-contexto-técnico-el-problema)
2. [Requisitos del Sistema](#-requisitos-del-sistema)
3. [Instalación y Uso](#-instalación-y-uso)
4. [Código Fuente Completo (Python)](#-código-fuente-completo-python)
5. [¿Cómo funciona? (Ingeniería Inversa)](#-cómo-funciona-ingeniería-inversa)
6. [Licencia](#-licencia)
7. [Descargo de Responsabilidad](#-descargo-de-responsabilidad)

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

Para ejecutar esta herramienta, necesitas un sistema Linux (probado en Fedora, debería funcionar en cualquier distro) y las utilidades SCSI de Linux.

*   **Fedora / RHEL:** 
    ```bash
    sudo dnf install sg3_utils python3
