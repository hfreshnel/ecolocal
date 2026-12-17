package fr.ecolocal.riveo.data.mock

import fr.ecolocal.riveo.domain.*
import java.time.LocalDate

object DemoCatalog {
    private val today = LocalDate.now()
    private fun event(
        id: String, name: String, category: String, hour: Int, place: String, zone: String,
        lat: Double, lon: Double, description: String, count: Int, photo: EventPhoto, tag: String,
        tomorrow: Boolean = false,
    ) = RiveoEvent(
        id = "${today}-$id", name = name, category = category,
        startsAt = today.plusDays(if (tomorrow) 1 else 0).atTime(hour, 0),
        endsAt = today.plusDays(if (tomorrow) 1 else 0).atTime(hour + 2, 0),
        place = place, zone = zone, latitude = lat, longitude = lon,
        description = description, basePoints = 100, passageCount = count, photo = photo, tag = tag,
    )
    val events = listOf(
        event("quais", "Les quais en mouvement", "Rencontre", 18, "Quai de la Bourse", "Quais rive droite", 49.4380, 1.0917,
            "Une rencontre au bord de la Seine pour découvrir les initiatives locales et profiter des quais autrement.", 780, EventPhoto.QUAYS, "Bords de Seine"),
        event("saint-sever", "Le marché des idées locales", "Marché", 17, "Place Saint-Sever", "Saint-Sever · rive gauche", 49.4309, 1.0864,
            "Artisans, associations et projets de quartier se retrouvent autour d'une consommation plus locale.", 480, EventPhoto.MARKET, "Circuit court"),
        event("jardin", "Pause verte au jardin", "Atelier", 15, "Jardin des Plantes", "Jardin des Plantes", 49.4226, 1.0780,
            "Un moment pour échanger autour de la nature en ville et des petits gestes du quotidien.", 150, EventPhoto.GARDEN, "Nature", true),
        event("hotel", "Rouen fait sa seconde main", "Découverte", 14, "Place de l’Hôtel de Ville", "Hôtel de Ville", 49.4437, 1.0994,
            "Découvrez des initiatives de réemploi et les acteurs qui donnent une seconde vie aux objets.", 360, EventPhoto.REUSE, "Réemploi", true),
        event("prairie", "La rive gauche s’anime", "Rencontre", 16, "Prairie Saint-Sever", "Prairie Saint-Sever", 49.4329, 1.0984,
            "Une sortie sur la rive gauche, entre découvertes, échanges et mobilités du quotidien.", 920, EventPhoto.BIKES, "Mobilité douce"),
    )
    // L’identifiant historique contient la date de création du catalogue,
    // y compris pour les sorties du lendemain.
    fun archivedEvent(id: String): RiveoEvent? {
        val date = runCatching { LocalDate.parse(id.take(10)) }.getOrNull() ?: return null
        val template = events.find { it.id.drop(10) == id.drop(10) } ?: return null
        val offset = date.toEpochDay() - today.toEpochDay()
        return template.copy(id = id, startsAt = template.startsAt.plusDays(offset),
            endsAt = template.endsAt.plusDays(offset))
    }

    private fun ids(vararg indexes: Int) = indexes.map { events[it].id }.toSet()
    val stops = listOf(
        TransportStop("m1", "Théâtre des Arts", TransportKind.METRO, 49.4395, 1.0895, "Métro · prochain passage dans 3 min", ids(0)),
        TransportStop("b1", "Théâtre des Arts · TEOR", TransportKind.BUS, 49.4389, 1.0883, "T1 · T2 · T3 · prochain bus dans 4 min", ids(0)),
        TransportStop("v1", "Quai de la Bourse", TransportKind.BIKE, 49.4381, 1.0930, "8 vélos · 6 places disponibles", ids(0)),
        TransportStop("m2", "Saint-Sever", TransportKind.METRO, 49.4313, 1.0866, "Métro · prochain passage dans 5 min", ids(1, 4)),
        TransportStop("b2", "Saint-Sever · bus", TransportKind.BUS, 49.4306, 1.0879, "F1 · prochain bus dans 6 min", ids(1)),
        TransportStop("v2", "Saint-Sever", TransportKind.BIKE, 49.4303, 1.0850, "5 vélos · 11 places disponibles", ids(1)),
        TransportStop("b3", "Jardin des Plantes", TransportKind.BUS, 49.4231, 1.0806, "Bus · prochain passage dans 7 min", ids(2)),
        TransportStop("v3", "Jardin des Plantes", TransportKind.BIKE, 49.4240, 1.0788, "4 vélos · 9 places disponibles", ids(2)),
        TransportStop("b4", "Hôtel de Ville", TransportKind.BUS, 49.4444, 1.0985, "Bus · prochain passage dans 2 min", ids(3)),
        TransportStop("v4", "Hôtel de Ville", TransportKind.BIKE, 49.4440, 1.1004, "12 vélos · 3 places disponibles", ids(3)),
        TransportStop("b5", "Prairie Saint-Sever", TransportKind.BUS, 49.4322, 1.0991, "Bus · prochain passage dans 8 min", ids(4)),
        TransportStop("v5", "Prairie Saint-Sever", TransportKind.BIKE, 49.4333, 1.0962, "7 vélos · 8 places disponibles", ids(4)),
    )
}
