#!/usr/bin/env python3
"""
Escaneo BLE pasivo para detectar la báscula CF390BLE.
Busca dispositivos con nombre que contenga 'QN-Scale', 'Camry', 'Adoric',
'CF390', 'Senssun' o que expongan el servicio FFF0.
"""
import asyncio
from bleak import BleakScanner

TARGET_SERVICE_UUID = "0000fff0-0000-1000-8000-00805f9b34fb"
TARGET_KEYWORDS = ["qn-scale", "camry", "adoric", "cf390", "senssun",
                   "chipsea", "health", "scale", "icomon"]

async def scan():
    print("=" * 60)
    print("🔍 Escaneando dispositivos BLE durante 15 segundos...")
    print("   ¡Pisa la báscula AHORA para despertarla!")
    print("=" * 60)

    devices = await BleakScanner.discover(
        timeout=15.0,
        return_adv=True,
    )

    candidates = []
    print(f"\n📡 Encontrados {len(devices)} dispositivos BLE:\n")

    for addr, (device, adv_data) in devices.items():
        name = adv_data.local_name or device.name or "Desconocido"
        rssi = adv_data.rssi
        service_uuids = adv_data.service_uuids or []

        # Check if this could be our scale
        is_candidate = False
        reason = ""

        # Check by service UUID
        if TARGET_SERVICE_UUID in [s.lower() for s in service_uuids]:
            is_candidate = True
            reason = "Servicio FFF0 detectado"

        # Check by name
        name_lower = name.lower()
        for kw in TARGET_KEYWORDS:
            if kw in name_lower:
                is_candidate = True
                reason = f"Nombre coincide: '{kw}'"
                break

        marker = "🎯 CANDIDATO" if is_candidate else "  "
        print(f"{marker} [{rssi:>4d} dBm]  {addr}  «{name}»")
        if service_uuids:
            for uuid in service_uuids:
                print(f"            └── Servicio: {uuid}")
        if adv_data.manufacturer_data:
            for mid, mdata in adv_data.manufacturer_data.items():
                print(f"            └── Manufacturer (0x{mid:04X}): {mdata.hex()}")

        if is_candidate:
            candidates.append((addr, name, rssi, reason, service_uuids))

    print("\n" + "=" * 60)
    if candidates:
        print("✅ CANDIDATOS A BÁSCULA CF390BLE:")
        for addr, name, rssi, reason, svc in candidates:
            print(f"   → {addr}  «{name}»  RSSI={rssi} dBm  ({reason})")
    else:
        print("⚠️  No se encontró la báscula. Asegúrate de pisarla para activarla")
        print("   y ejecuta el escaneo de nuevo.")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(scan())
