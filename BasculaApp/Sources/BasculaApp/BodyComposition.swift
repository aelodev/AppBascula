import Foundation

public struct UserProfile: Codable {
    public var sex: String       // "male" o "female"
    public var age: Int          // años
    public var heightCm: Double  // centímetros
    public var activityLevel: Int // 1=sedentario, 2=moderado, 3=activo

    public init(sex: String = "male", age: Int = 21, heightCm: Double = 175.0, activityLevel: Int = 1) {
        self.sex = sex
        self.age = age
        self.heightCm = heightCm
        self.activityLevel = activityLevel
    }
}

public struct BodyMetrics {
    public let weightKg: Double
    public let impedanceOhm: Double
    public let bmi: Double
    public let bodyFatPct: Double
    public let bodyWaterPct: Double
    public let muscleMassKg: Double
    public let boneMassKg: Double
    public let leanMassKg: Double
    public let bmrKcal: Double
    public let visceralFat: Double
    public let timestamp: Date

    public init(weightKg: Double, impedanceOhm: Double, profile: UserProfile) {
        self.weightKg = weightKg
        self.impedanceOhm = impedanceOhm
        self.timestamp = Date()

        let hM = profile.heightCm / 100.0
        let hCm = profile.heightCm
        let isMale = profile.sex == "male"

        // IMC
        self.bmi = hM > 0 ? (weightKg / (hM * hM)) : 0

        // Masa Libre de Grasa (FFM) - Lukaski et al. & Kyle et al.
        var ffm: Double
        if isMale {
            ffm = 0.734 * ((hCm * hCm) / impedanceOhm) + 0.116 * weightKg - 0.096 * Double(profile.age) + 3.152
        } else {
            ffm = 0.706 * ((hCm * hCm) / impedanceOhm) + 0.120 * weightKg - 0.077 * Double(profile.age) + 1.414
        }
        // Clamp a rango razonable
        ffm = max(ffm, weightKg * 0.40)
        ffm = min(ffm, weightKg * 0.95)
        self.leanMassKg = ffm

        // Grasa Corporal
        let fatKg = max(0, weightKg - ffm)
        self.bodyFatPct = weightKg > 0 ? (fatKg / weightKg) * 100.0 : 0

        // Agua Corporal Total (~73% de la masa magra)
        self.bodyWaterPct = weightKg > 0 ? (ffm * 0.73 / weightKg) * 100.0 : 0

        // Masa Muscular (~78% de masa magra)
        self.muscleMassKg = ffm * 0.78

        // Masa Ósea (Brozek & Heymsfield)
        if isMale {
            self.boneMassKg = 0.18016 * pow(ffm, 0.05158) * pow(weightKg, 0.37990)
        } else {
            self.boneMassKg = 0.24199 * pow(ffm, 0.05158) * pow(weightKg, 0.23400)
        }

        // BMR (Mifflin-St Jeor)
        if isMale {
            self.bmrKcal = 10.0 * weightKg + 6.25 * hCm - 5.0 * Double(profile.age) + 5.0
        } else {
            self.bmrKcal = 10.0 * weightKg + 6.25 * hCm - 5.0 * Double(profile.age) - 161.0
        }

        // Grasa Visceral
        let vf = isMale ? (Double(profile.age) * 0.15 + (weightKg / (hM * hM)) * 0.55 - 9.0)
                        : (Double(profile.age) * 0.12 + (weightKg / (hM * hM)) * 0.50 - 11.0)
        self.visceralFat = max(1.0, min(59.0, vf))
    }
}
