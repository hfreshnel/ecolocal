package fr.ecolocal.riveo.domain

interface ApiHealthRepository {
    suspend fun isAvailable(): Boolean
}
