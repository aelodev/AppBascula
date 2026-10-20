#!/usr/bin/env python3
"""
Fase 2: Conexión y volcado completo del árbol GATT de la báscula.
"""
import asyncio
from bleak import BleakClient, BleakScanner

SCALE_MAC = "60:64:05:8E:B4:D6"

async def enumerate_gatt():
    print("=" * 65)
    print(f"🔗 Conectando a Health Scale ({SCALE_MAC})...")
    print("   ¡Asegúrate de haber pisado la báscula para despertarla!")
    print("=" * 65)

    # Scan first to get the device object (needed on Linux)
    print("\n⏳ Buscando dispositivo (10s)...")
    device = await BleakScanner.find_device_by_address(SCALE_MAC, timeout=10.0)
    if not device:
        print("❌ No se encontró el dispositivo. ¿Has pisado la báscula?")
        return

    print(f"✅ Dispositivo encontrado: {device.name} ({device.address})")

    async with BleakClient(device) as client:
        print(f"✅ Conectado. MTU: {client.mtu_size}")
        print("\n" + "=" * 65)
        print("📋 VOLCADO COMPLETO DEL ÁRBOL GATT")
        print("=" * 65)

        for service in client.services:
            print(f"\n🟦 SERVICIO: {service.uuid}")
            print(f"   Handle: 0x{service.handle:04X}")
            print(f"   Descripción: {service.description}")

            for char in service.characteristics:
                props = ", ".join(char.properties)
                print(f"\n   🟩 CARACTERÍSTICA: {char.uuid}")
                print(f"      Handle: 0x{char.handle:04X}")
                print(f"      Descripción: {char.description}")
                print(f"      Propiedades: [{props}]")

                # Try to read if readable
                if "read" in char.properties:
                    try:
                        value = await client.read_gatt_char(char)
                        print(f"      Valor (hex): {value.hex()}")
                        print(f"      Valor (int): {list(value)}")
                        try:
                            print(f"      Valor (str): {value.decode('utf-8', errors='replace')}")
                        except:
                            pass
                    except Exception as e:
                        print(f"      ⚠️ Error leyendo: {e}")

                # Enumerate descriptors
                for desc in char.descriptors:
                    print(f"      🟨 DESCRIPTOR: {desc.uuid}")
                    print(f"         Handle: 0x{desc.handle:04X}")
                    print(f"         Descripción: {desc.description}")
                    try:
                        dval = await client.read_gatt_descriptor(desc)
                        print(f"         Valor (hex): {dval.hex()}")
                        print(f"         Valor (int): {list(dval)}")
                    except Exception as e:
                        print(f"         ⚠️ Error leyendo descriptor: {e}")

        print("\n" + "=" * 65)
        print("✅ Volcado GATT completo.")
        print("=" * 65)

if __name__ == "__main__":
    asyncio.run(enumerate_gatt())
