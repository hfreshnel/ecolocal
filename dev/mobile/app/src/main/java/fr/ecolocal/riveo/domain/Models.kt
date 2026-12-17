package fr.ecolocal.riveo.domain

import java.time.LocalDateTime

/** Données de démonstration ; aucun identifiant de ticket ou de carte n'est conservé. */
data class RiveoEvent(
    val id: String,
    val name: String,
    val category: String,
    val startsAt: LocalDateTime,
    val endsAt: LocalDateTime,
    val place: String,
    val zone: String,
    val latitude: Double,
    val longitude: Double,
    val description: String,
    val basePoints: Int,
    val passageCount: Int,
    val photo: EventPhoto,
    val tag: String,
    val radiusMeters: Double = 500.0,
) {
    val multiplier get() = ZoneTraffic.multiplier(passageCount)
}

enum class EventPhoto { QUAYS, MARKET, GARDEN, REUSE, BIKES }

/** Seuils inclusifs de démonstration partagés par le compteur, les cartes et le crédit. */
object ZoneTraffic {
    val thresholds = listOf(0, 250, 600, 1000)
    val maximum = thresholds.last()
    fun multiplier(count: Int): Int {
        require(count >= 0)
        return thresholds.count { count >= it }
    }
}

enum class TransportKind(val label: String) { BUS("Bus"), METRO("Métro"), BIKE("Lovélo") }

data class TransportStop(
    val id: String,
    val name: String,
    val kind: TransportKind,
    val latitude: Double,
    val longitude: Double,
    val detail: String,
    val eventIds: Set<String>,
)

data class Passage(
    val eventId: String,
    val eventName: String,
    val zone: String,
    val basePoints: Int,
    val multiplier: Int,
    val qrValidated: Boolean = false,
    val nfcValidated: Boolean = false,
    val creditedAt: String? = null,
) {
    val earnedPoints: Int get() = basePoints * multiplier
    val completed: Boolean get() = creditedAt != null
}

interface RiveoRepository {
    val events: List<RiveoEvent>
    val stops: List<TransportStop>
    val archivedEvents: List<RiveoEvent>
    fun favorites(): Set<String>
    fun toggleFavorite(eventId: String)
    fun passages(): List<Passage>
    fun begin(eventId: String): Passage
    fun validateQr(eventId: String): Passage
    fun validateNfc(eventId: String): Passage
    fun reset()
}

/** Une validation ne crédite les points qu'une fois, après les deux lectures. */
object PassageRules {
    fun validate(passage: Passage, qr: Boolean = false, nfc: Boolean = false, now: String): Passage {
        if (passage.completed) return passage
        val updated = passage.copy(
            qrValidated = passage.qrValidated || qr,
            nfcValidated = passage.nfcValidated || nfc,
        )
        return if (updated.qrValidated && updated.nfcValidated) updated.copy(creditedAt = now) else updated
    }
}
