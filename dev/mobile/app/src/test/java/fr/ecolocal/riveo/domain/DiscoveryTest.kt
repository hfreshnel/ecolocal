package fr.ecolocal.riveo.domain

import fr.ecolocal.riveo.data.mock.DemoCatalog
import org.junit.Assert.*
import org.junit.Test

class DiscoveryTest {
    @Test fun thresholdsIncludeTheirLowerBound() {
        assertEquals(listOf(1,1,2,2,3,3,4,4),
            listOf(0,249,250,599,600,999,1000,1234).map(ZoneTraffic::multiplier))
        assertEquals(listOf(3,2,1,2,3), DemoCatalog.events.map { it.multiplier })
    }

    @Test fun favoriteAndPassageShareOneRowUntilAndAfterEnd() {
        val event = DemoCatalog.events.first()
        val ids = setOf(event.id)
        val passages = listOf(Passage(event.id, event.name, event.zone, 100, 3))
        assertEquals(listOf(event), outings(DemoCatalog.events, ids, passages, false, event.startsAt))
        assertEquals(listOf(event), outings(DemoCatalog.events, ids, passages, true, event.endsAt))
        assertTrue(outings(DemoCatalog.events, ids, passages, false, event.endsAt).isEmpty())
    }

    @Test fun oldCatalogRetainsTomorrowOffsetAndAccentsAreOptional() {
        val event = DemoCatalog.archivedEvent("2026-01-31-jardin")!!
        assertEquals("2026-02-01", event.startsAt.toLocalDate().toString())
        assertTrue(DemoCatalog.events[1].matchesSearch(" MARCHE "))
    }
}
