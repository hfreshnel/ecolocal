package fr.ecolocal.riveo.data

import fr.ecolocal.riveo.domain.ApiHealthRepository
import java.net.HttpURLConnection
import java.net.URL
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject

class HttpApiHealthRepository(private val baseUrl: String) : ApiHealthRepository {
    override suspend fun isAvailable(): Boolean = withContext(Dispatchers.IO) {
        val connection = URL("${baseUrl.trimEnd('/')}/health").openConnection() as HttpURLConnection
        try {
            connection.connectTimeout = 5_000
            connection.readTimeout = 5_000
            if (connection.responseCode != 200) return@withContext false
            val body = connection.inputStream.bufferedReader().use { it.readText() }
            val health = JSONObject(body)
            health.optString("status") == "ok" && health.optString("service") == "riveo-api"
        } finally {
            connection.disconnect()
        }
    }
}
