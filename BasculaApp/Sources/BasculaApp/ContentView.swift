import SwiftUI

public struct ContentView: View {
    @StateObject private var ble = BluetoothManager()
    @StateObject private var health = HealthKitManager()

    @AppStorage("user_sex") private var sex: String = "male"
    @AppStorage("user_age") private var age: Int = 21
    @AppStorage("user_height") private var height: Double = 175.0
    @AppStorage("user_activity") private var activity: Int = 1

    @State private var showLogs: Bool = false
    @State private var autoSyncHealth: Bool = true
    @State private var alertMessage: String = ""
    @State private var showAlert: Bool = false

    public init() {}

    public var body: some View {
        ZStack {
            Color(red: 0.04, green: 0.04, blue: 0.06).ignoresSafeArea()

            ScrollView {
                VStack(spacing: 16) {
                    // Header
                    VStack(spacing: 4) {
                        Text("⚖️ CF390BLE Scale")
                            .font(.system(size: 22, weight: .bold))
                            .foregroundColor(.white)
                        Text("Báscula de Bioimpedancia + Apple Health")
                            .font(.system(size: 13))
                            .foregroundColor(.gray)
                    }
                    .padding(.top, 16)

                    // Estado
                    HStack(spacing: 8) {
                        Circle()
                            .fill(statusColor)
                            .frame(width: 8, height: 8)
                        Text(ble.state.rawValue)
                            .font(.system(size: 13, weight: .semibold))
                            .foregroundColor(statusColor)
                    }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 8)
                    .background(statusColor.opacity(0.12))
                    .cornerRadius(20)

                    // Display de peso
                    VStack(spacing: 8) {
                        HStack(alignment: .firstTextBaseline, spacing: 2) {
                            Text(ble.liveWeightKg > 0 ? String(format: "%.1f", ble.liveWeightKg) : "—")
                                .font(.system(size: 64, weight: .heavy, design: .rounded))
                                .foregroundColor(.white)
                            Text("kg")
                                .font(.system(size: 22, weight: .medium))
                                .foregroundColor(.gray)
                        }

                        if ble.isStabilized {
                            Text("🔒 Peso estabilizado")
                                .font(.system(size: 13, weight: .semibold))
                                .foregroundColor(.green)
                        } else if ble.liveWeightKg > 0 {
                            Text("📊 Midiendo...")
                                .font(.system(size: 13))
                                .foregroundColor(.orange)
                        } else {
                            Text("Pisa la báscula y conecta")
                                .font(.system(size: 13))
                                .foregroundColor(.gray)
                        }
                    }
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 28)
                    .background(Color(red: 0.08, green: 0.08, blue: 0.12))
                    .cornerRadius(18)
                    .overlay(
                        RoundedRectangle(cornerRadius: 18)
                            .stroke(Color.white.opacity(0.06), lineWidth: 1)
                    )

                    // Botón principal
                    Button(action: {
                        if ble.state == .disconnected || ble.state == .completed {
                            updateProfile()
                            ble.startScan()
                        } else {
                            ble.disconnect()
                        }
                    }) {
                        Text(buttonText)
                            .font(.system(size: 16, weight: .bold))
                            .foregroundColor(.white)
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 14)
                            .background(
                                LinearGradient(colors: [Color(red: 0.42, green: 0.36, blue: 0.91), Color(red: 0.63, green: 0.61, blue: 0.99)], startPoint: .topLeading, endPoint: .bottomTrailing)
                            )
                            .cornerRadius(14)
                            .shadow(color: Color(red: 0.42, green: 0.36, blue: 0.91).opacity(0.3), radius: 8, y: 4)
                    }

                    // Resultados de Composición Corporal
                    if let metrics = ble.finalMetrics {
                        VStack(alignment: .leading, spacing: 14) {
                            HStack {
                                Text("📊 COMPOSICIÓN CORPORAL")
                                    .font(.system(size: 12, weight: .bold))
                                    .foregroundColor(.gray)
                                Spacer()
                                Button(action: {
                                    saveToHealthKit(metrics)
                                }) {
                                    HStack(spacing: 4) {
                                        Image(systemName: "heart.fill")
                                            .foregroundColor(.red)
                                        Text("Sincronizar Salud")
                                            .font(.system(size: 12, weight: .bold))
                                            .foregroundColor(.white)
                                    }
                                    .padding(.horizontal, 10)
                                    .padding(.vertical, 6)
                                    .background(Color.red.opacity(0.2))
                                    .cornerRadius(8)
                                }
                            }

                            LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 10) {
                                metricCard(title: "Impedancia", value: String(format: "%.0f Ω", metrics.impedanceOhm), tag: nil, tagColor: .clear)
                                metricCard(title: "IMC", value: String(format: "%.1f", metrics.bmi), tag: bmiLabel(metrics.bmi), tagColor: bmiColor(metrics.bmi))
                                metricCard(title: "Grasa", value: String(format: "%.1f %%", metrics.bodyFatPct), tag: fatLabel(metrics.bodyFatPct), tagColor: fatColor(metrics.bodyFatPct))
                                metricCard(title: "Agua", value: String(format: "%.1f %%", metrics.bodyWaterPct), tag: "Normal", tagColor: .blue)
                                metricCard(title: "Músculo", value: String(format: "%.1f kg", metrics.muscleMassKg), tag: nil, tagColor: .clear)
                                metricCard(title: "Hueso", value: String(format: "%.1f kg", metrics.boneMassKg), tag: nil, tagColor: .clear)
                                metricCard(title: "BMR", value: String(format: "%.0f kcal", metrics.bmrKcal), tag: nil, tagColor: .clear)
                                metricCard(title: "Visceral", value: String(format: "%.0f", metrics.visceralFat), tag: nil, tagColor: .clear)
                            }
                        }
                        .padding(16)
                        .background(Color(red: 0.08, green: 0.08, blue: 0.12))
                        .cornerRadius(16)
                        .onAppear {
                            if autoSyncHealth {
                                saveToHealthKit(metrics)
                            }
                        }
                    }

                    // Perfil
                    VStack(alignment: .leading, spacing: 12) {
                        Text("👤 PERFIL DE USUARIO")
                            .font(.system(size: 12, weight: .bold))
                            .foregroundColor(.gray)

                        HStack {
                            Text("Sexo")
                                .foregroundColor(.white)
                            Spacer()
                            Picker("Sexo", selection: $sex) {
                                Text("Hombre").tag("male")
                                Text("Mujer").tag("female")
                            }
                            .pickerStyle(.segmented)
                            .frame(width: 160)
                        }

                        HStack {
                            Text("Edad")
                                .foregroundColor(.white)
                            Spacer()
                            Stepper("\(age) años", value: $age, in: 10...99)
                                .foregroundColor(.white)
                        }

                        HStack {
                            Text("Altura")
                                .foregroundColor(.white)
                            Spacer()
                            Stepper("\(Int(height)) cm", value: $height, in: 100...250, step: 1)
                                .foregroundColor(.white)
                        }

                        Toggle("Auto-guardar en Apple Health", isOn: $autoSyncHealth)
                            .foregroundColor(.white)
                            .tint(Color(red: 0.42, green: 0.36, blue: 0.91))
                    }
                    .padding(16)
                    .background(Color(red: 0.08, green: 0.08, blue: 0.12))
                    .cornerRadius(16)

                    // Logs
                    DisclosureGroup("🔧 Consola BLE (\(ble.logs.count))", isExpanded: $showLogs) {
                        ScrollView {
                            VStack(alignment: .leading, spacing: 4) {
                                ForEach(ble.logs, id: \.self) { line in
                                    Text(line)
                                        .font(.system(size: 11, design: .monospaced))
                                        .foregroundColor(Color.cyan)
                                        .frame(maxWidth: .infinity, alignment: .leading)
                                }
                            }
                            .padding(.top, 8)
                        }
                        .frame(maxHeight: 180)
                    }
                    .foregroundColor(.gray)
                    .padding(16)
                    .background(Color(red: 0.08, green: 0.08, blue: 0.12))
                    .cornerRadius(16)
                }
                .padding(16)
            }
        }
        .onAppear {
            health.requestAuthorization { _ in }
            updateProfile()
        }
        .alert(alertMessage, isPresented: $showAlert) {
            Button("OK", role: .cancel) {}
        }
    }

    private func updateProfile() {
        ble.userProfile = UserProfile(sex: sex, age: age, heightCm: height, activityLevel: activity)
    }

    private func saveToHealthKit(_ metrics: BodyMetrics) {
        health.saveMetrics(metrics) { success, msg in
            if success {
                alertMessage = "¡Registrado en Apple Health con éxito!"
                showAlert = true
            } else {
                alertMessage = "Error guardando en Apple Health: \(msg)"
                showAlert = true
            }
        }
    }

    private var buttonText: String {
        switch ble.state {
        case .disconnected, .completed: return "Conectar y Pesar"
        default: return "Cancelar"
        }
    }

    private var statusColor: Color {
        switch ble.state {
        case .disconnected: return .red
        case .scanning, .connecting: return .orange
        case .connected, .measuring: return Color(red: 0.42, green: 0.36, blue: 0.91)
        case .stabilized, .completed: return .green
        }
    }

    private func metricCard(title: String, value: String, tag: String?, tagColor: Color) -> some View {
        VStack(spacing: 4) {
            Text(title.uppercased())
                .font(.system(size: 10, weight: .bold))
                .foregroundColor(.gray)
            Text(value)
                .font(.system(size: 18, weight: .bold, design: .rounded))
                .foregroundColor(.white)
            if let t = tag {
                Text(t)
                    .font(.system(size: 9, weight: .bold))
                    .padding(.horizontal, 6)
                    .padding(.vertical, 2)
                    .background(tagColor.opacity(0.2))
                    .foregroundColor(tagColor)
                    .cornerRadius(4)
            }
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 10)
        .background(Color(red: 0.05, green: 0.05, blue: 0.08))
        .cornerRadius(10)
    }

    private func bmiLabel(_ bmi: Double) -> String {
        if bmi < 18.5 { return "Bajo" }
        if bmi < 25.0 { return "Normal" }
        if bmi < 30.0 { return "Sobrepeso" }
        return "Obesidad"
    }

    private func bmiColor(_ bmi: Double) -> Color {
        if bmi < 25.0 { return .green }
        if bmi < 30.0 { return .orange }
        return .red
    }

    private func fatLabel(_ fat: Double) -> String {
        if sex == "male" {
            if fat < 14 { return "Atleta" }
            if fat < 25 { return "Normal" }
            return "Alto"
        } else {
            if fat < 21 { return "Atleta" }
            if fat < 32 { return "Normal" }
            return "Alto"
        }
    }

    private func fatColor(_ fat: Double) -> Color {
        if sex == "male" {
            return fat > 25 ? .red : .green
        } else {
            return fat > 32 ? .red : .green
        }
    }
}
