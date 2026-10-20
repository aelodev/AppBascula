#!/usr/bin/env python3
"""
Fase 3: Captura en vivo de notificaciones BLE de la báscula.
Se suscribe a FFF4 (notify) y Battery Level, capturando todos los paquetes.
"""
import asyncio
import time
from bleak import BleakClient, BleakScanner

SCALE_MAC = "60:64:05:8E:B4:D6"
CHAR_NOTIFY = "0000fff4-0000-1000-8000-00805f9b34fb"  # Notify (datos de peso)
CHAR_WRITE  = "0000fff1-0000-1000-8000-00805f9b34fb"  # Write (comandos)
CHAR_BATTERY = "00002a19-0000-1000-8000-00805f9b34fb"  # Battery Level

packets = []
start_time = None

def on_notify(char_handle, data: bytearray):
    global start_time
    if start_time is None:
        start_time = time.time()
    elapsed = time.time() - start_time
    hex_str = data.hex()
    int_list = list(data)
    pkt_num = len(packets) + 1

    # Highlight special bytes
    markers = []
    if len(data) > 0:
        if data[0] == 0xCF:
            markers.append("🔶 HEAD=0xCF")
        elif data[0] == 0xA5:
            markers.append("🔷 HEAD=0xA5")

    if len(data) >= 2:
        if data[1] == 0xAA:
            markers.append("⚡ FLAG=ESTABILIZADO")
        elif data[1] == 0xA0:
            markers.append("📊 FLAG=CONTINUO")

    marker_str = "  ".join(markers) if markers else ""

    print(f"[{pkt_num:>4}] t={elapsed:>7.3f}s  len={len(data):>2}  "
          f"hex: {hex_str}  dec: {int_list}  {marker_str}")
    packets.append({
        "n": pkt_num, "t": elapsed, "hex": hex_str,
        "bytes": int_list, "raw": bytes(data)
    })

def on_battery(char_handle, data: bytearray):
    print(f"  🔋 BATERÍA: {data[0]}%")

async def capture():
    print("=" * 80)
    print("📡 CAPTURA EN VIVO DE TRÁFICO BLE — Health Scale")
    print("=" * 80)
    print("\n⏳ Buscando dispositivo...")

    device = await BleakScanner.find_device_by_address(SCALE_MAC, timeout=15.0)
    if not device:
        print("❌ No se encontró. ¡Pisa la báscula!")
        return

    print(f"✅ Encontrado: {device.address}")

    disconnect_event = asyncio.Event()

    def on_disconnect(client):
        print("\n⚠️  Báscula desconectada.")
        disconnect_event.set()

    async with BleakClient(device, disconnected_callback=on_disconnect) as client:
        print(f"✅ Conectado (MTU={client.mtu_size})")

        # Subscribe to FFF4 (weight/impedance data)
        print(f"📌 Suscribiendo a FFF4 (notify)...")
        await client.start_notify(CHAR_NOTIFY, on_notify)

        # Subscribe to battery
        try:
            await client.start_notify(CHAR_BATTERY, on_battery)
            print(f"📌 Suscrito a Battery Level (notify)")
        except Exception as e:
            print(f"⚠️  No se pudo suscribir a batería: {e}")

        print("\n" + "=" * 80)
        print("🦶 ¡SÚBETE A LA BÁSCULA AHORA (DESCALZO)!")
        print("   Quédate quieto hasta que el peso se estabilice en la pantalla LED.")
        print("   Capturando paquetes en tiempo real...")
        print("=" * 80 + "\n")

        # Wait until the scale disconnects or timeout (90 seconds)
        try:
            await asyncio.wait_for(disconnect_event.wait(), timeout=90.0)
        except asyncio.TimeoutError:
            print("\n⏰ Timeout de 90 segundos alcanzado.")

    # Summary
    print("\n" + "=" * 80)
    print(f"📊 RESUMEN: {len(packets)} paquetes capturados")
    print("=" * 80)

    if packets:
        # Find unique headers
        headers = {}
        for p in packets:
            h = p["bytes"][0] if p["bytes"] else -1
            headers[h] = headers.get(h, 0) + 1
        print(f"   Cabeceras: {dict(sorted(headers.items()))}")

        # Show last 5 packets (likely stabilized)
        print("\n   Últimos 5 paquetes:")
        for p in packets[-5:]:
            print(f"   [{p['n']:>4}] hex: {p['hex']}  dec: {p['bytes']}")

        # Save to file
        with open("/home/lucenabo/Dev/AppBascula/capture_raw.txt", "w") as f:
            for p in packets:
                f.write(f"{p['n']}\t{p['t']:.3f}\t{p['hex']}\t{p['bytes']}\n")
        print(f"\n   💾 Datos guardados en capture_raw.txt")

if __name__ == "__main__":
    asyncio.run(capture())
