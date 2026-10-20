import Foundation
import CoreBluetooth

public enum ScaleConnectionState: String {
    case disconnected = "Desconectado"
    case scanning     = "Buscando báscula..."
    case connecting   = "Conectando..."
    case connected    = "Conectado — Súbete a la báscula"
    case measuring    = "Midiendo peso..."
    case stabilized   = "🔒 Peso estabilizado"
    case completed    = "✅ Medición completada"
}

public class BluetoothManager: NSObject, ObservableObject, CBCentralManagerDelegate, CBPeripheralDelegate {
    @Published public var state: ScaleConnectionState = .disconnected
    @Published public var liveWeightKg: Double = 0.0
    @Published public var isStabilized: Bool = false
    @Published public var finalMetrics: BodyMetrics? = nil
    @Published public var logs: [String] = []

    private var centralManager: CBCentralManager!
    private var scalePeripheral: CBPeripheral?
    private var notifyChar: CBCharacteristic?
    private var writeChar: CBCharacteristic?

    public var userProfile: UserProfile = UserProfile()

    // UUIDs
    public let svcUUID   = CBUUID(string: "0000FFF0-0000-1000-8000-00805F9B34FB")
    public let fff1UUID  = CBUUID(string: "0000FFF1-0000-1000-8000-00805F9B34FB")
    public let fff2UUID  = CBUUID(string: "0000FFF2-0000-1000-8000-00805F9B34FB")
    public let fff4UUID  = CBUUID(string: "0000FFF4-0000-1000-8000-00805F9B34FB")

    override public init() {
        super.init()
        centralManager = CBCentralManager(delegate: self, queue: nil)
    }

    public func log(_ msg: String) {
        DispatchQueue.main.async {
            let df = DateFormatter()
            df.dateFormat = "HH:mm:ss"
            self.logs.append("[\(df.string(from: Date()))] \(msg)")
        }
    }

    public func startScan() {
        guard centralManager.state == .poweredOn else {
            log("⚠️ Bluetooth apagado o no autorizado")
            return
        }
        state = .scanning
        isStabilized = false
        finalMetrics = nil
        liveWeightKg = 0.0
        log("🔍 Escaneando periféricos (Health Scale / FFF0)...")
        centralManager.scanForPeripherals(withServices: [svcUUID], options: [CBCentralManagerScanOptionAllowDuplicatesKey: false])
    }

    public func disconnect() {
        if let p = scalePeripheral {
            centralManager.cancelPeripheralConnection(p)
        }
        state = .disconnected
    }

    // MARK: - CBCentralManagerDelegate
    public func centralManagerDidUpdateState(_ central: CBCentralManager) {
        switch central.state {
        case .poweredOn:
            log("Bluetooth disponible")
        case .poweredOff:
            log("Bluetooth apagado")
            state = .disconnected
        case .unauthorized:
            log("Permiso de Bluetooth no concedido")
            state = .disconnected
        default:
            break
        }
    }

    public func centralManager(_ central: CBCentralManager, didDiscover peripheral: CBPeripheral, advertisementData: [String : Any], rssi RSSI: NSNumber) {
        log("✅ Encontrada: \(peripheral.name ?? "Dispositivo") (\(RSSI) dBm)")
        scalePeripheral = peripheral
        centralManager.stopScan()
        state = .connecting
        centralManager.connect(peripheral, options: nil)
    }

    public func centralManager(_ central: CBCentralManager, didConnect peripheral: CBPeripheral) {
        log("🔗 Conectado. Descubriendo servicios...")
        state = .connected
        peripheral.delegate = self
        peripheral.discoverServices([svcUUID])
    }

    public func centralManager(_ central: CBCentralManager, didDisconnectPeripheral peripheral: CBPeripheral, error: Error?) {
        log("Báscula desconectada")
        if finalMetrics == nil {
            state = .disconnected
        } else {
            state = .completed
        }
    }

    // MARK: - CBPeripheralDelegate
    public func peripheral(_ peripheral: CBPeripheral, didDiscoverServices error: Error?) {
        guard let services = peripheral.services else { return }
        for service in services where service.uuid == svcUUID {
            log("Servicio FFF0 descubierto. Buscando características...")
            peripheral.discoverCharacteristics([fff1UUID, fff2UUID, fff4UUID], for: service)
        }
    }

    public func peripheral(_ peripheral: CBPeripheral, didDiscoverCharacteristicsFor service: CBService, error: Error?) {
        guard let characteristics = service.characteristics else { return }

        var foundNotify: CBCharacteristic? = nil
        var foundWrite: CBCharacteristic?  = nil

        for ch in characteristics {
            if ch.properties.contains(.notify) {
                if ch.uuid == fff4UUID {
                    foundNotify = ch // Variante A (real)
                } else if foundNotify == nil && ch.uuid == fff1UUID {
                    foundNotify = ch // Variante B (SDK)
                }
            }
            if ch.properties.contains(.write) || ch.properties.contains(.writeWithoutResponse) {
                if ch.uuid == fff1UUID && ch.uuid != foundNotify?.uuid {
                    foundWrite = ch // Variante A (real)
                } else if ch.uuid == fff2UUID {
                    foundWrite = ch // Variante B (SDK)
                }
            }
        }

        self.notifyChar = foundNotify
        self.writeChar = foundWrite

        if let nc = foundNotify {
            log("📡 Suscribiendo a notificación (\(nc.uuid.uuidString))...")
            peripheral.setNotifyValue(true, for: nc)
        }

        if let wc = foundWrite {
            sendUserProfile(wc, on: peripheral)
        }
    }

    private func sendUserProfile(_ char: CBCharacteristic, on peripheral: CBPeripheral) {
        let userByte = UInt8((userProfile.sex == "male" ? 1 : 0) | ((userProfile.activityLevel & 0x07) << 1))
        var pkt = [UInt8](repeating: 0, count: 9)
        pkt[0] = 0xA5
        pkt[1] = 0x10
        pkt[2] = userByte
        pkt[3] = UInt8(userProfile.age & 0xFF)
        pkt[4] = UInt8(Int(userProfile.heightCm) & 0xFF)
        pkt[5] = 0x00
        pkt[6] = 0x00

        var chk: UInt8 = 0
        for i in 0..<7 { chk ^= pkt[i] }
        pkt[7] = chk
        pkt[8] = 0x00

        let data = Data(pkt)
        let type: CBCharacteristicWriteType = char.properties.contains(.writeWithoutResponse) ? .withoutResponse : .withResponse
        peripheral.writeValue(data, for: char, type: type)
        log("📤 Perfil enviado: sex=\(userProfile.sex) age=\(userProfile.age) h=\(Int(userProfile.heightCm))cm")
    }

    public func peripheral(_ peripheral: CBPeripheral, didUpdateValueFor characteristic: CBCharacteristic, error: Error?) {
        guard let data = characteristic.value, data.count >= 11 else { return }
        let bytes = [UInt8](data)

        // Validar header
        guard bytes[0] == 0xCF else { return }

        // Validar Checksum (XOR 0..9)
        var xor: UInt8 = 0
        for i in 0..<10 { xor ^= bytes[i] }
        guard xor == bytes[10] else { return }

        // Peso: bytes[3] (lo), bytes[4] (hi)
        let rawWeight = UInt16(bytes[4]) << 8 | UInt16(bytes[3])
        let weightKg = Double(rawWeight) / 100.0

        // Impedancia: bytes[1] (lo), bytes[2] (hi)
        let rawImp = UInt16(bytes[2]) << 8 | UInt16(bytes[1])
        let impedanceOhm = Double(rawImp) / 10.0

        // Flag: bytes[9] (0x01 continuo, 0x00 estabilizado)
        let stable = (bytes[9] == 0x00)

        DispatchQueue.main.async {
            if weightKg > 0 {
                self.liveWeightKg = weightKg
            }
            if stable && weightKg > 0 {
                self.isStabilized = true
                self.state = .stabilized
            } else if weightKg > 0 {
                self.state = .measuring
            }

            if impedanceOhm > 0 && self.isStabilized && self.liveWeightKg > 0 {
                self.log("⚡ Impedancia capturada: \(String(format: "%.1f", impedanceOhm)) Ω")
                let metrics = BodyMetrics(weightKg: self.liveWeightKg, impedanceOhm: impedanceOhm, profile: self.userProfile)
                self.finalMetrics = metrics
                self.state = .completed
            }
        }
    }
}
