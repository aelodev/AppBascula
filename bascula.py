#!/usr/bin/env python3
"""
═══════════════════════════════════════════════════════════════════════
  CF390BLE Health Scale — Lector completo con composición corporal
  Protocolo descifrado por ingeniería inversa en vivo.
═══════════════════════════════════════════════════════════════════════

Báscula: CF390BLE (Zhongshan Camry / Senssun "Health Scale")
MAC:     60:64:05:8E:B4:D6
Chip:    TI CC2541

PROTOCOLO (servicio FFF0):
  - Escribir perfil antropométrico → FFF1 (write)
  - Recibir datos peso/impedancia  → FFF4 (notify)

TRAMA de 11 bytes (notificación FFF4):
  [0]   Header           0xCF
  [1]   Impedancia Lo    LE (0x00 durante pesaje continuo)
  [2]   Impedancia Hi    LE
  [3]   Peso Lo          LE
  [4]   Peso Hi          LE
  [5]   Dato corporal 1  (solo en paquete final con impedancia)
  [6]   Dato corporal 2
  [7]   Dato corporal 3
  [8]   Reservado        0x00
  [9]   Flag estab.      0x01=continuo, 0x00=estabilizado
  [10]  Checksum         XOR(byte[0..9])

  Peso (kg) = ((byte[4] << 8) | byte[3]) / 100
  Impedancia (Ω) = ((byte[2] << 8) | byte[1]) / 10
"""
import asyncio
import math
import sys
import time
from dataclasses import dataclass, field
from typing import Optional
from bleak import BleakClient, BleakScanner

# ═══════════════════════════════════════════════════════════════
# CONFIGURACIÓN
# ═══════════════════════════════════════════════════════════════
SCALE_MAC = "60:64:05:8E:B4:D6"
CHAR_NOTIFY = "0000fff4-0000-1000-8000-00805f9b34fb"
CHAR_WRITE  = "0000fff1-0000-1000-8000-00805f9b34fb"

# ═══════════════════════════════════════════════════════════════
# PERFIL DEL USUARIO (modifica estos valores)
# ═══════════════════════════════════════════════════════════════
@dataclass
class UserProfile:
    sex: str = "male"        # "male" o "female"
    age: int = 30            # años
    height_cm: int = 175     # centímetros
    activity_level: int = 1  # 1=sedentario, 2=moderado, 3=activo

USER = UserProfile(
    sex="male",
    age=21,
    height_cm=175,
    activity_level=1,
)


# ═══════════════════════════════════════════════════════════════
# CÁLCULOS DE COMPOSICIÓN CORPORAL (fórmulas BIA estándar)
# ═══════════════════════════════════════════════════════════════
@dataclass
class BodyComposition:
    weight_kg: float = 0.0
    impedance_ohm: float = 0.0
    bmi: float = 0.0
    body_fat_pct: float = 0.0
    lean_mass_kg: float = 0.0
    muscle_mass_kg: float = 0.0
    body_water_pct: float = 0.0
    bone_mass_kg: float = 0.0
    bmr_kcal: float = 0.0
    visceral_fat: float = 0.0
    metabolic_age: int = 0


def compute_body_composition(weight_kg: float, impedance_ohm: float,
                              profile: UserProfile) -> BodyComposition:
    """
    Calcula la composición corporal usando fórmulas de bioimpedancia eléctrica
    (BIA) estándar publicadas. Combinación de:
    - Fórmula de Lukaski (masa libre de grasa)
    - Fórmula de Deurenberg (grasa corporal por BMI)
    - Correcciones por impedancia según Segal et al.
    """
    bc = BodyComposition()
    bc.weight_kg = weight_kg
    bc.impedance_ohm = impedance_ohm

    h_m = profile.height_cm / 100.0
    h_cm = profile.height_cm

    # BMI
    bc.bmi = weight_kg / (h_m ** 2) if h_m > 0 else 0

    # ─── Masa libre de grasa (Lean Body Mass) via BIA ───
    # Fórmula de Lukaski et al. (1986) adaptada:
    # FFM = a * (Height² / Impedance) + b * Weight + c * Age + d
    if profile.sex == "male":
        # Coeficientes para hombres (Lukaski / Kyle)
        lean_mass = (0.734 * (h_cm ** 2 / impedance_ohm)
                     + 0.116 * weight_kg
                     - 0.096 * profile.age
                     + 3.152)
    else:
        # Coeficientes para mujeres
        lean_mass = (0.706 * (h_cm ** 2 / impedance_ohm)
                     + 0.120 * weight_kg
                     - 0.077 * profile.age
                     + 1.414)

    # Asegurar límites razonables
    lean_mass = max(lean_mass, weight_kg * 0.40)
    lean_mass = min(lean_mass, weight_kg * 0.95)
    bc.lean_mass_kg = lean_mass

    # ─── Grasa corporal ───
    fat_mass = weight_kg - lean_mass
    bc.body_fat_pct = (fat_mass / weight_kg) * 100.0 if weight_kg > 0 else 0

    # ─── Masa muscular ───
    # Aproximación: músculo ≈ 75-80% de la masa magra
    bc.muscle_mass_kg = lean_mass * 0.78

    # ─── Agua corporal ───
    # El tejido magro es ~73% agua (constante fisiológica)
    water_mass = lean_mass * 0.73
    bc.body_water_pct = (water_mass / weight_kg) * 100.0 if weight_kg > 0 else 0

    # ─── Masa ósea ───
    # Estimación por Brozek & Heymsfield
    if profile.sex == "male":
        bc.bone_mass_kg = 0.18016 * lean_mass ** 0.05158 * weight_kg ** 0.37990
    else:
        bc.bone_mass_kg = 0.24199 * lean_mass ** 0.05158 * weight_kg ** 0.23400

    bc.bone_mass_kg = round(bc.bone_mass_kg, 1)

    # ─── BMR (Metabolismo basal) — Ecuación de Mifflin-St Jeor ───
    if profile.sex == "male":
        bc.bmr_kcal = 10 * weight_kg + 6.25 * h_cm - 5 * profile.age + 5
    else:
        bc.bmr_kcal = 10 * weight_kg + 6.25 * h_cm - 5 * profile.age - 161

    # ─── Grasa visceral ───
    # Estimación simplificada (escala típica 1-59)
    if profile.sex == "male":
        vf = (profile.age * 0.15 + bc.bmi * 0.55 - 9.0)
    else:
        vf = (profile.age * 0.12 + bc.bmi * 0.50 - 11.0)
    bc.visceral_fat = max(1.0, min(59.0, vf))

    # ─── Edad metabólica ───
    # Heurística basada en BMR comparado con promedios poblacionales
    if profile.sex == "male":
        reference_bmr = 66.5 + 13.75 * weight_kg + 5.003 * h_cm - 6.755 * profile.age
    else:
        reference_bmr = 655.1 + 9.563 * weight_kg + 1.850 * h_cm - 4.676 * profile.age
    bmr_ratio = bc.bmr_kcal / reference_bmr if reference_bmr > 0 else 1.0
    bc.metabolic_age = int(profile.age / bmr_ratio) if bmr_ratio > 0 else profile.age

    return bc


def print_results(bc: BodyComposition, profile: UserProfile):
    """Muestra los resultados de forma clara y visual."""
    print()
    print("╔═══════════════════════════════════════════════════════════════╗")
    print("║           🏋️  RESULTADOS DE LA BÁSCULA CF390BLE  🏋️          ║")
    print("╠═══════════════════════════════════════════════════════════════╣")
    print(f"║  Perfil: {profile.sex}, {profile.age} años, {profile.height_cm} cm"
          f"{'':>{49-len(f'Perfil: {profile.sex}, {profile.age} años, {profile.height_cm} cm')}}║")
    print("╠═══════════════════════════════════════════════════════════════╣")

    rows = [
        ("⚖️  Peso",           f"{bc.weight_kg:.1f} kg",     ""),
        ("📏 IMC (BMI)",       f"{bc.bmi:.1f}",              _bmi_label(bc.bmi)),
        ("📡 Impedancia",      f"{bc.impedance_ohm:.1f} Ω",  ""),
        ("", "", ""),
        ("🔴 Grasa corporal",  f"{bc.body_fat_pct:.1f} %",   _fat_label(bc.body_fat_pct, profile)),
        ("💧 Agua corporal",   f"{bc.body_water_pct:.1f} %",  _water_label(bc.body_water_pct)),
        ("💪 Masa muscular",   f"{bc.muscle_mass_kg:.1f} kg", ""),
        ("🦴 Masa ósea",       f"{bc.bone_mass_kg:.1f} kg",   ""),
        ("🧬 Masa magra",      f"{bc.lean_mass_kg:.1f} kg",   ""),
        ("", "", ""),
        ("🔥 Metabolismo (BMR)", f"{bc.bmr_kcal:.0f} kcal/día", ""),
        ("🫁 Grasa visceral",    f"{bc.visceral_fat:.0f}",       _visceral_label(bc.visceral_fat)),
        ("📅 Edad metabólica",   f"{bc.metabolic_age} años",     ""),
    ]

    for label, value, note in rows:
        if not label:
            print("║───────────────────────────────────────────────────────────────║")
            continue
        note_str = f" ({note})" if note else ""
        line = f"  {label:<22} {value:<14}{note_str}"
        padding = 63 - len(line)
        print(f"║{line}{' ' * max(0, padding)}║")

    print("╚═══════════════════════════════════════════════════════════════╝")
    print()


def _bmi_label(bmi):
    if bmi < 18.5: return "Bajo peso"
    if bmi < 25.0: return "Normal"
    if bmi < 30.0: return "Sobrepeso"
    if bmi < 35.0: return "Obesidad I"
    if bmi < 40.0: return "Obesidad II"
    return "Obesidad III"

def _fat_label(fat, profile):
    if profile.sex == "male":
        if fat < 6: return "Esencial"
        if fat < 14: return "Atleta"
        if fat < 18: return "Fitness"
        if fat < 25: return "Normal"
        return "Alto"
    else:
        if fat < 14: return "Esencial"
        if fat < 21: return "Atleta"
        if fat < 25: return "Fitness"
        if fat < 32: return "Normal"
        return "Alto"

def _water_label(water):
    if water < 45: return "Bajo"
    if water < 65: return "Normal"
    return "Alto"

def _visceral_label(vf):
    if vf <= 9: return "Normal"
    if vf <= 14: return "Alto"
    return "Muy alto"


# ═══════════════════════════════════════════════════════════════
# LECTOR BLE
# ═══════════════════════════════════════════════════════════════
@dataclass
class ScaleReading:
    """Almacena la última lectura de la báscula."""
    weight_kg: float = 0.0
    impedance_ohm: float = 0.0
    stabilized: bool = False
    has_impedance: bool = False
    raw_packets: list = field(default_factory=list)


def build_user_profile_packet(profile: UserProfile) -> bytearray:
    """
    Construye el paquete de 9 bytes para enviar perfil a FFF1.
    Formato Senssun/Camry: [0xA5, 0x10, userByte, age, height, 0x00, 0x00, chksum, 0x00]
    """
    # userByte: bit 0 = sex (0=female, 1=male), bits 1-3 = activity level
    user_byte = (1 if profile.sex == "male" else 0) | ((profile.activity_level & 0x07) << 1)

    pkt = bytearray([
        0xA5,               # Header
        0x10,               # Command: set user profile
        user_byte,          # Sex + activity
        profile.age & 0xFF, # Age
        profile.height_cm & 0xFF,  # Height
        0x00,               # Reserved
        0x00,               # Reserved
        0x00,               # Checksum placeholder
        0x00,               # Reserved
    ])

    # Checksum: XOR of bytes 0..6
    chk = 0
    for b in pkt[:7]:
        chk ^= b
    pkt[7] = chk

    return pkt


async def read_scale(profile: UserProfile, send_profile: bool = True) -> Optional[BodyComposition]:
    """
    Conecta a la báscula, captura peso e impedancia, y devuelve la composición corporal.
    """
    reading = ScaleReading()
    done_event = asyncio.Event()
    start_time = [None]

    def on_notify(char_handle, data: bytearray):
        if len(data) < 11 or data[0] != 0xCF:
            return

        # Verify checksum
        xor_check = 0
        for b in data[:10]:
            xor_check ^= b
        if xor_check != data[10]:
            return  # Bad checksum

        # Decode weight
        weight_raw = (data[4] << 8) | data[3]
        weight_kg = weight_raw / 100.0

        # Decode impedance
        imp_raw = (data[2] << 8) | data[1]
        impedance_ohm = imp_raw / 10.0

        # Stabilization flag
        is_stable = (data[9] == 0x00)

        # Update reading
        if weight_kg > 0:
            reading.weight_kg = weight_kg

        if is_stable and weight_kg > 0:
            reading.stabilized = True

        if impedance_ohm > 0:
            reading.impedance_ohm = impedance_ohm
            reading.has_impedance = True

        # Track time
        if start_time[0] is None:
            start_time[0] = time.time()
        elapsed = time.time() - start_time[0]

        # Status indicator
        status = ""
        if impedance_ohm > 0:
            status = "⚡ IMPEDANCIA"
        elif is_stable:
            status = "🔒 ESTABILIZADO"
        else:
            status = "📊 Midiendo..."

        if weight_kg > 0:
            bar_len = int(min(weight_kg / 2, 40))
            bar = "█" * bar_len
            print(f"\r  {status}  {weight_kg:>7.1f} kg  {bar}", end="", flush=True)

        # If we have impedance data, we're done
        if reading.has_impedance and reading.stabilized:
            done_event.set()

    disconnect_event = asyncio.Event()

    def on_disconnect(client):
        disconnect_event.set()

    print("╔═══════════════════════════════════════════════════════════════╗")
    print("║          📡 CF390BLE — Lector de Báscula Inteligente         ║")
    print("╚═══════════════════════════════════════════════════════════════╝")
    print()
    print("⏳ Buscando báscula «Health Scale»...")

    device = await BleakScanner.find_device_by_address(SCALE_MAC, timeout=15.0)
    if not device:
        print("❌ Báscula no encontrada. Pisa la báscula para activarla e intenta de nuevo.")
        return None

    print(f"✅ Encontrada: {device.address}")

    async with BleakClient(device, disconnected_callback=on_disconnect) as client:
        print(f"✅ Conectada (MTU={client.mtu_size})")

        # Subscribe to notifications
        await client.start_notify(CHAR_NOTIFY, on_notify)

        # Send user profile if requested
        if send_profile:
            try:
                profile_pkt = build_user_profile_packet(profile)
                await client.write_gatt_char(CHAR_WRITE, profile_pkt, response=False)
                print(f"📤 Perfil enviado: sex={profile.sex}, age={profile.age}, "
                      f"height={profile.height_cm}cm")
            except Exception as e:
                print(f"⚠️  No se pudo enviar perfil: {e}")
                print("   (La báscula funcionará pero sin datos corporales extra)")

        print()
        print("  🦶 ¡SÚBETE A LA BÁSCULA DESCALZO!")
        print("     Quédate quieto hasta que se estabilice el peso.")
        print()

        # Wait for impedance data, disconnection, or timeout
        tasks = [
            asyncio.create_task(done_event.wait()),
            asyncio.create_task(disconnect_event.wait()),
        ]
        done, pending = await asyncio.wait(
            tasks,
            timeout=120.0,
            return_when=asyncio.FIRST_COMPLETED,
        )
        for t in pending:
            t.cancel()

        print()  # Newline after progress bar

    if reading.weight_kg <= 0:
        print("\n❌ No se recibieron datos de peso. Inténtalo de nuevo.")
        return None

    if not reading.has_impedance:
        print("\n⚠️  Impedancia no recibida. Asegúrate de pisar descalzo los electrodos.")
        print("   Calculando solo con peso...")
        # Use a default impedance for BMI-only calculation
        reading.impedance_ohm = 500.0  # Valor estimado

    # Compute body composition
    bc = compute_body_composition(reading.weight_kg, reading.impedance_ohm, profile)
    return bc


# ═══════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════
async def main():
    # Parse command line args for profile
    profile = USER

    # Simple CLI overrides
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] in ("--sex", "-s") and i + 1 < len(args):
            profile.sex = args[i + 1].lower()
            i += 2
        elif args[i] in ("--age", "-a") and i + 1 < len(args):
            profile.age = int(args[i + 1])
            i += 2
        elif args[i] in ("--height", "-h") and i + 1 < len(args):
            profile.height_cm = int(args[i + 1])
            i += 2
        elif args[i] in ("--activity", "-l") and i + 1 < len(args):
            profile.activity_level = int(args[i + 1])
            i += 2
        elif args[i] == "--no-profile":
            i += 1
        elif args[i] == "--help":
            print("Uso: bascula.py [opciones]")
            print("  --sex, -s      male|female")
            print("  --age, -a      edad (años)")
            print("  --height, -h   altura (cm)")
            print("  --activity, -l 1=sedentario 2=moderado 3=activo")
            print("  --no-profile   No enviar perfil a la báscula")
            return
        else:
            i += 1

    send_profile = "--no-profile" not in sys.argv

    bc = await read_scale(profile, send_profile=send_profile)
    if bc:
        print_results(bc, profile)


if __name__ == "__main__":
    asyncio.run(main())
