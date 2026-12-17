package fr.ecolocal.riveo.domain

import java.text.Normalizer
import java.time.LocalDateTime

private fun String.searchKey() = Normalizer.normalize(trim(), Normalizer.Form.NFD)
    .replace(Regex("\\p{M}+"), "").lowercase()

fun RiveoEvent.matchesSearch(query: String) = query.isBlank() ||
    "$name $place $zone $category $tag".searchKey().contains(query.searchKey())

fun outings(events: List<RiveoEvent>, favorites: Set<String>, passages: List<Passage>,
            past: Boolean, now: LocalDateTime): List<RiveoEvent> {
    val ids = favorites + passages.map { it.eventId }
    val matching = events.filter { it.id in ids && (it.endsAt <= now) == past }
    return if (past) matching.sortedByDescending { it.startsAt } else matching.sortedBy { it.startsAt }
}
