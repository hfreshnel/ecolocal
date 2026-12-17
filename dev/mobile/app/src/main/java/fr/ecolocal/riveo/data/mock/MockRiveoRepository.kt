package fr.ecolocal.riveo.data.mock

import android.content.Context
import fr.ecolocal.riveo.domain.*
import java.time.Instant
import org.json.JSONArray
import org.json.JSONObject

/** Le solde est dérivé du journal : le crédit et l'historique ne peuvent pas diverger. */
class MockRiveoRepository(context: Context, storageName: String = "riveo_demo_v1") : RiveoRepository {
    private val preferences = context.getSharedPreferences(storageName, Context.MODE_PRIVATE)
    override val events = DemoCatalog.events
    private val state = linkedMapOf<String, Passage>()

    init {
        try {
            val items = JSONArray(preferences.getString("passages", "[]"))
            for (i in 0 until items.length()) {
                val item = items.getJSONObject(i)
                val passage = Passage(
                    eventId = item.getString("eventId"), eventName = item.getString("eventName"),
                    zone = item.getString("zone"), basePoints = item.getInt("basePoints"),
                    multiplier = item.getInt("multiplier"), qrValidated = item.getBoolean("qr"),
                    nfcValidated = item.getBoolean("nfc"),
                    creditedAt = item.optString("creditedAt").takeIf { it.isNotBlank() },
                )
                state[passage.eventId] = passage
            }
        } catch (_: org.json.JSONException) {
            // Une ancienne donnée de démo illisible ne bloque pas le démarrage.
            state.clear()
        }
    }

    override val archivedEvents = (favorites() + state.keys)
        .filterNot { id -> events.any { it.id == id } }
        .mapNotNull(DemoCatalog::archivedEvent)

    override val stops = DemoCatalog.stops.map { stop ->
        val linked = archivedEvents.filter { event ->
            stop.eventIds.any { it.drop(10) == event.id.drop(10) }
        }
        stop.copy(eventIds = stop.eventIds + linked.map { it.id })
    }

    override fun favorites() = preferences.getStringSet("favorites", emptySet()).orEmpty().toSet()

    @Synchronized override fun toggleFavorite(eventId: String) {
        val ids = favorites()
        val updated = if (eventId in ids) ids - eventId else ids + eventId
        preferences.edit().putStringSet("favorites", updated).apply()
    }

    @Synchronized override fun passages(): List<Passage> = state.values.toList()

    @Synchronized override fun begin(eventId: String): Passage {
        state[eventId]?.let { return it }
        val event = (events + archivedEvents).first { it.id == eventId }
        val passage = Passage(event.id, event.name, event.zone, event.basePoints, event.multiplier)
        state[eventId] = passage
        save()
        return passage
    }

    @Synchronized override fun validateQr(eventId: String) = validate(eventId, qr = true)
    @Synchronized override fun validateNfc(eventId: String) = validate(eventId, nfc = true)

    private fun validate(eventId: String, qr: Boolean = false, nfc: Boolean = false): Passage {
        val passage = PassageRules.validate(begin(eventId), qr, nfc, Instant.now().toString())
        state[eventId] = passage
        save()
        return passage
    }

    private fun save() {
        val array = JSONArray()
        state.values.forEach { passage ->
            array.put(JSONObject().apply {
                put("eventId", passage.eventId); put("eventName", passage.eventName)
                put("zone", passage.zone); put("basePoints", passage.basePoints)
                put("multiplier", passage.multiplier); put("qr", passage.qrValidated)
                put("nfc", passage.nfcValidated); put("creditedAt", passage.creditedAt ?: "")
            })
        }
        preferences.edit().putString("passages", array.toString()).commit()
    }

    @Synchronized override fun reset() {
        state.clear()
        preferences.edit().remove("favorites").apply()
        save()
    }
}
