import Foundation
import HealthKit

public class HealthKitManager: ObservableObject {
    public let healthStore = HKHealthStore()
    @Published public var isAuthorized: Bool = false
    @Published public var lastSyncStatus: String = "No sincronizado"

    public init() {}

    public func requestAuthorization(completion: @escaping (Bool) -> Void) {
        guard HKHealthStore.isHealthDataAvailable() else {
            DispatchQueue.main.async {
                self.lastSyncStatus = "HealthKit no disponible"
                completion(false)
            }
            return
        }

        let typesToShare: Set<HKSampleType> = [
            HKQuantityType.quantityType(forIdentifier: .bodyMass)!,
            HKQuantityType.quantityType(forIdentifier: .bodyFatPercentage)!,
            HKQuantityType.quantityType(forIdentifier: .bodyMassIndex)!,
            HKQuantityType.quantityType(forIdentifier: .leanBodyMass)!
        ]

        healthStore.requestAuthorization(toShare: typesToShare, read: []) { success, error in
            DispatchQueue.main.async {
                self.isAuthorized = success
                if success {
                    self.lastSyncStatus = "Autorizado"
                } else {
                    self.lastSyncStatus = "Permiso denegado: \(error?.localizedDescription ?? "")"
                }
                completion(success)
            }
        }
    }

    public func saveMetrics(_ metrics: BodyMetrics, completion: @escaping (Bool, String) -> Void) {
        guard HKHealthStore.isHealthDataAvailable() else {
            completion(false, "HealthKit no disponible")
            return
        }

        let now = metrics.timestamp
        var samples: [HKQuantitySample] = []

        // 1. Peso (kg)
        if let massType = HKQuantityType.quantityType(forIdentifier: .bodyMass) {
            let massQty = HKQuantity(unit: .gramUnit(with: .kilo), doubleValue: metrics.weightKg)
            samples.append(HKQuantitySample(type: massType, quantity: massQty, start: now, end: now))
        }

        // 2. Grasa Corporal (%)
        if let fatType = HKQuantityType.quantityType(forIdentifier: .bodyFatPercentage) {
            let fatQty = HKQuantity(unit: .percent(), doubleValue: metrics.bodyFatPct / 100.0)
            samples.append(HKQuantitySample(type: fatType, quantity: fatQty, start: now, end: now))
        }

        // 3. IMC (Índice de Masa Corporal)
        if let bmiType = HKQuantityType.quantityType(forIdentifier: .bodyMassIndex) {
            let bmiQty = HKQuantity(unit: .count(), doubleValue: metrics.bmi)
            samples.append(HKQuantitySample(type: bmiType, quantity: bmiQty, start: now, end: now))
        }

        // 4. Masa Magra (kg)
        if let leanType = HKQuantityType.quantityType(forIdentifier: .leanBodyMass) {
            let leanQty = HKQuantity(unit: .gramUnit(with: .kilo), doubleValue: metrics.leanMassKg)
            samples.append(HKQuantitySample(type: leanType, quantity: leanQty, start: now, end: now))
        }

        healthStore.save(samples) { success, error in
            DispatchQueue.main.async {
                if success {
                    self.lastSyncStatus = "✅ Guardado en Apple Health"
                    completion(true, "Registros guardados con éxito")
                } else {
                    let err = error?.localizedDescription ?? "Error desconocido"
                    self.lastSyncStatus = "❌ Error: \(err)"
                    completion(false, err)
                }
            }
        }
    }
}
