package fr.ecolocal.riveo.domain

import org.junit.Assert.*
import org.junit.Test

class PassageRulesTest {
    private val initial = Passage("zone-a", "Événement A", "Zone A", 100, 3)

    @Test fun `le QR seul ne debloque aucun credit`() {
        val result = PassageRules.validate(initial, qr = true, now = "t1")
        assertTrue(result.qrValidated)
        assertFalse(result.nfcValidated)
        assertFalse(result.completed)
    }

    @Test fun `le NFC seul ne debloque aucun credit`() {
        val result = PassageRules.validate(initial, nfc = true, now = "t1")
        assertTrue(result.nfcValidated)
        assertFalse(result.qrValidated)
        assertFalse(result.completed)
    }

    @Test fun `QR puis NFC declenche un credit avec le multiplicateur fixe`() {
        val qr = PassageRules.validate(initial, qr = true, now = "t1")
        val result = PassageRules.validate(qr, nfc = true, now = "t2")
        assertTrue(result.completed)
        assertEquals(300, result.earnedPoints)
        assertEquals("t2", result.creditedAt)
    }

    @Test fun `NFC puis QR donne le meme montant`() {
        val nfc = PassageRules.validate(initial, nfc = true, now = "t1")
        val result = PassageRules.validate(nfc, qr = true, now = "t2")
        assertTrue(result.completed)
        assertEquals(300, result.earnedPoints)
    }

    @Test fun `les lectures repetees conservent le credit et sa date`() {
        val credited = PassageRules.validate(initial, qr = true, nfc = true, now = "t1")
        val result = PassageRules.validate(credited, qr = true, nfc = true, now = "t2")
        assertEquals(credited, result)
        assertEquals("t1", result.creditedAt)
    }

    @Test fun `deux QR ne remplacent pas un NFC`() {
        val once = PassageRules.validate(initial, qr = true, now = "t1")
        val twice = PassageRules.validate(once, qr = true, now = "t2")
        assertFalse(twice.completed)
        assertFalse(twice.nfcValidated)
    }

    @Test fun `les lectures restent rattachees a leur passage`() {
        val other = initial.copy(eventId = "zone-b", zone = "Zone B")
        val a = PassageRules.validate(initial, qr = true, now = "t1")
        val b = PassageRules.validate(other, nfc = true, now = "t2")
        assertFalse(a.completed)
        assertFalse(b.completed)
        assertNotEquals(a.eventId, b.eventId)
    }
}
