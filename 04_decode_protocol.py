#!/usr/bin/env python3
"""
Fase 4: Análisis e ingeniería inversa del protocolo de la báscula CF390BLE.
Analiza los paquetes capturados y descifra el peso e impedancia.
"""

# Known reference: Display showed 112.4 kg
DISPLAY_WEIGHT_KG = 112.4

# Key packets from capture (all 11-byte, header 0xCF):
# Format: cf XX XX WW WW II II II II FF CC

# The weight-stabilized packet that appears many times:
# cf 00 00 e8 2b 00 00 00 00 01 0d  (continuous, byte[9]=0x01)
# cf 00 00 e8 2b 00 00 00 00 00 0c  (stabilized, byte[9]=0x00)

# The FINAL packet with impedance data:
# cf 98 12 e8 2b 65 65 52 00 00 d4

# Let's decode
print("=" * 70)
print("🔬 ANÁLISIS DE INGENIERÍA INVERSA — Protocolo CF390BLE")
print("=" * 70)

# =====================================================
# PESO
# =====================================================
print("\n📊 ANÁLISIS DE PESO")
print("-" * 50)

# Weight bytes at positions [3] and [4]
weight_lo = 0xE8  # byte[3]
weight_hi = 0x2B  # byte[4]

# Little-endian 16-bit
raw_weight_le = (weight_hi << 8) | weight_lo  # 0x2BE8 = 11240
print(f"  Bytes de peso: [{weight_lo:#04x}, {weight_hi:#04x}]")
print(f"  Little-endian: 0x{raw_weight_le:04X} = {raw_weight_le}")
print(f"  Dividido /100: {raw_weight_le / 100:.2f} kg")
print(f"  Peso en pantalla: {DISPLAY_WEIGHT_KG} kg")
print(f"  ✅ ¡COINCIDENCIA! {raw_weight_le / 100:.1f} == {DISPLAY_WEIGHT_KG}")

# =====================================================
# FLAGS / ESTADO
# =====================================================
print("\n📊 ANÁLISIS DE FLAGS DE ESTADO")
print("-" * 50)

# Continuous weight: byte[9] = 0x01
# Stabilized weight: byte[9] = 0x00
print("  byte[9] = 0x01 → Peso en movimiento (continuo)")
print("  byte[9] = 0x00 → Peso ESTABILIZADO (final)")

# Packet 117-118: cf 00 00 e8 2b 00 00 00 00 00 0c
# byte[9] changes from 0x01 to 0x00 = weight locked
print("  → Pkts 117-118: byte[9] cambia 0x01→0x00 = peso bloqueado")

# =====================================================
# IMPEDANCIA
# =====================================================
print("\n📊 ANÁLISIS DE IMPEDANCIA (Paquete final)")
print("-" * 50)

# Final packet: cf 98 12 e8 2b 65 65 52 00 00 d4
# Bytes:         0  1  2  3  4  5  6  7  8  9 10
final = [0xCF, 0x98, 0x12, 0xE8, 0x2B, 0x65, 0x65, 0x52, 0x00, 0x00, 0xD4]
print(f"  Paquete final: {bytes(final).hex()}")
print(f"  Decimal:       {final}")

print(f"\n  byte[0] = 0xCF (cabecera)")
print(f"  byte[1] = 0x{final[1]:02X} = {final[1]} (¿flag impedancia?)")
print(f"  byte[2] = 0x{final[2]:02X} = {final[2]}")
print(f"  byte[3:5] = peso: 0x{final[4]:02X}{final[3]:02X} = {(final[4]<<8)|final[3]} → {((final[4]<<8)|final[3])/100:.1f} kg ✅")

# Impedance analysis
# byte[1]=0x98, byte[2]=0x12 → different from zero in normal packets
# Let's try different combinations for impedance
imp_b1b2_le = (final[2] << 8) | final[1]  # 0x1298 = 4760
imp_b1b2_be = (final[1] << 8) | final[2]  # 0x9812 = 38930

imp_b5b6_le = (final[6] << 8) | final[5]  # 0x6565 = 25957
imp_b5b6_be = (final[5] << 8) | final[6]  # 0x6565 = 25957

imp_b5b6b7_le = (final[7] << 16) | (final[6] << 8) | final[5]  # 0x526565

print(f"\n  Candidatos para IMPEDANCIA:")
print(f"  → byte[1:3] LE (0x{imp_b1b2_le:04X}): {imp_b1b2_le} → {imp_b1b2_le/10:.1f}Ω")
print(f"  → byte[1:3] BE (0x{imp_b1b2_be:04X}): {imp_b1b2_be} → ¿muy alto?")
print(f"  → byte[5:7] (0x{imp_b5b6_le:04X}): {imp_b5b6_le} / 10 = {imp_b5b6_le/10:.1f}Ω")
print(f"  → byte[5:7] val: {imp_b5b6_le}")
print(f"  → byte[7] = 0x{final[7]:02X} = {final[7]}")

# In Senssun/Camry protocol, impedance is typically bytes[1:3] little-endian
# 0x1298 = 4760 → /10 = 476.0 Ω → reasonable for BIA!
print(f"\n  🎯 IMPEDANCIA PROBABLE: byte[1:3] LE = {imp_b1b2_le} → {imp_b1b2_le/10:.1f} Ω")
print(f"     (Rango normal BIA: 300-700 Ω para una persona)")

# byte[5] and byte[6] are both 0x65 = 101 decimal
# In Senssun protocol, these might be body fat % * 10 and similar
print(f"\n  byte[5] = 0x65 = {final[5]} → ¿grasa corporal? {final[5]/10:.1f}%")
print(f"  byte[6] = 0x65 = {final[6]} → ¿agua corporal? {final[6]/10:.1f}%")
print(f"  byte[7] = 0x52 = {final[7]} → ¿masa muscular? {final[7]/10:.1f}%")

# =====================================================
# CHECKSUM
# =====================================================
print("\n📊 ANÁLISIS DE CHECKSUM")
print("-" * 50)

# Test various checksum algorithms on a standard packet
pkt = [0xCF, 0x00, 0x00, 0xE8, 0x2B, 0x00, 0x00, 0x00, 0x00, 0x01, 0x0D]
xor_all = 0
for b in pkt[:-1]:
    xor_all ^= b
sum_mod = sum(pkt[:-1]) % 256
print(f"  Paquete:  {bytes(pkt).hex()}")
print(f"  byte[10] (checksum) = 0x{pkt[10]:02X} = {pkt[10]}")
print(f"  XOR(byte[0..9])     = 0x{xor_all:02X} = {xor_all}")
print(f"  SUM(byte[0..9])%256 = 0x{sum_mod:02X} = {sum_mod}")

# Try XOR of specific bytes
xor_1_8 = 0
for b in pkt[1:10]:
    xor_1_8 ^= b
print(f"  XOR(byte[1..9])     = 0x{xor_1_8:02X} = {xor_1_8}")

# Try: checksum = header XOR data
xor_0_9 = 0
for b in pkt[0:10]:
    xor_0_9 ^= b
print(f"  XOR(byte[0..9])     = 0x{xor_0_9:02X} = {xor_0_9}")

# Verify on zero-weight packet
pkt2 = [0xCF, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0xCE]
xor2 = 0
for b in pkt2[0:10]:
    xor2 ^= b
print(f"\n  Verificación pkt cero: {bytes(pkt2).hex()}")
print(f"  byte[10] = 0x{pkt2[10]:02X}, XOR(0..9) = 0x{xor2:02X} → {'✅' if xor2 == pkt2[10] else '❌'}")

# Another: stabilized
pkt3 = [0xCF, 0x00, 0x00, 0xE8, 0x2B, 0x00, 0x00, 0x00, 0x00, 0x00, 0x0C]
xor3 = 0
for b in pkt3[0:10]:
    xor3 ^= b
print(f"  Verificación pkt stab: {bytes(pkt3).hex()}")
print(f"  byte[10] = 0x{pkt3[10]:02X}, XOR(0..9) = 0x{xor3:02X} → {'✅' if xor3 == pkt3[10] else '❌'}")

# Final impedance packet
xor4 = 0
for b in final[0:10]:
    xor4 ^= b
print(f"  Verificación pkt imp:  {bytes(final).hex()}")
print(f"  byte[10] = 0x{final[10]:02X}, XOR(0..9) = 0x{xor4:02X} → {'✅' if xor4 == final[10] else '❌'}")

# =====================================================
# RESUMEN PROTOCOLO
# =====================================================
print("\n" + "=" * 70)
print("🏆 PROTOCOLO DESCIFRADO — CF390BLE / Health Scale")
print("=" * 70)
print("""
Trama de 11 bytes por notificación en FFF4:

  Byte  Campo            Descripción
  ----  -----            -----------
  [0]   Header           0xCF siempre
  [1]   Impedancia Lo    0x00 en peso continuo, valor en pkt final
  [2]   Impedancia Hi    0x00 en peso continuo, valor en pkt final
  [3]   Peso Lo          LSB del peso (little-endian)
  [4]   Peso Hi          MSB del peso (little-endian)
  [5]   Body Fat?        Datos corporales (solo en pkt final)
  [6]   Body Water?      Datos corporales (solo en pkt final)  
  [7]   Muscle?          Datos corporales (solo en pkt final)
  [8]   Reserved         0x00
  [9]   Estabilizado     0x01=continuo, 0x00=estabilizado
  [10]  Checksum         XOR de bytes [0..9]

  Peso (kg)    = ((byte[4] << 8) | byte[3]) / 100
  Impedancia   = ((byte[2] << 8) | byte[1]) / 10  (en Ω)
""")

print(f"  RESULTADO: Peso = {raw_weight_le/100:.1f} kg  |  Impedancia = {imp_b1b2_le/10:.1f} Ω")
