package fr.ecolocal.riveo

import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import android.content.Context
import fr.ecolocal.riveo.data.mock.MockRiveoRepository
import org.junit.*
import org.junit.Assert.*
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MockPersistenceTest {
    private val context: Context = ApplicationProvider.getApplicationContext()
    private val storage = "riveo_instrumentation_only"
    private fun repository() = MockRiveoRepository(context, storage)

    @Before fun prepare() { repository().reset() }
    @After fun cleanup() { repository().reset() }

    @Test fun creditSurvivesRepositoryRecreationWithoutDuplicate() {
        val first = repository()
        val id = first.events.first().id
        first.begin(id)
        first.validateQr(id)
        val second = repository()
        assertTrue(second.passages().single().qrValidated)
        assertFalse(second.passages().single().completed)
        second.validateNfc(id)
        val third = repository()
        val credited = third.passages().single()
        assertTrue(credited.completed)
        assertEquals(300, credited.earnedPoints)
        third.validateNfc(id)
        third.validateQr(id)
        assertEquals(listOf(credited), repository().passages())
    }

    @Test fun readingsFromDifferentZonesDoNotCombine() {
        val repo = repository()
        val a = repo.events[0].id
        val b = repo.events[1].id
        repo.validateQr(a)
        repo.validateNfc(b)
        assertEquals(2, repository().passages().size)
        assertTrue(repository().passages().none { it.completed })
        repo.validateQr(b)
        assertEquals(200, repository().passages().filter { it.completed }.sumOf { it.earnedPoints })
        assertFalse(repository().passages().first { it.eventId == a }.completed)
    }

    @Test fun resetClearsPersistentLedger() {
        val repo = repository()
        val id = repo.events.first().id
        repo.validateQr(id)
        repo.validateNfc(id)
        assertTrue(repository().passages().single().completed)
        repo.reset()
        assertTrue(repository().passages().isEmpty())
    }

    @Test fun favoritesPersistWithoutStartingOrDeletingAPassage() {
        val repo = repository()
        val id = repo.events.first().id
        repo.toggleFavorite(id)
        assertEquals(setOf(id), repository().favorites())
        assertTrue(repository().passages().isEmpty())
        repo.validateQr(id)
        repo.toggleFavorite(id)
        assertTrue(repository().favorites().isEmpty())
        assertTrue(repository().passages().single().qrValidated)
        repo.toggleFavorite(id)
        repo.reset()
        assertTrue(repository().favorites().isEmpty())
    }
}
