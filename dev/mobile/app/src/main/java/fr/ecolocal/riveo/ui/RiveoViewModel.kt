package fr.ecolocal.riveo.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import fr.ecolocal.riveo.domain.ApiHealthRepository
import java.io.IOException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import org.json.JSONException

enum class ConnectionState { IDLE, CHECKING, CONNECTED, UNAVAILABLE }

class RiveoViewModel(private val repository: ApiHealthRepository) : ViewModel() {
    private val _connection = MutableStateFlow(ConnectionState.IDLE)
    val connection = _connection.asStateFlow()

    fun checkConnection() {
        if (_connection.value == ConnectionState.CHECKING) return
        _connection.value = ConnectionState.CHECKING
        viewModelScope.launch {
            _connection.value = try {
                if (repository.isAvailable()) ConnectionState.CONNECTED else ConnectionState.UNAVAILABLE
            } catch (_: IOException) {
                ConnectionState.UNAVAILABLE
            } catch (_: JSONException) {
                ConnectionState.UNAVAILABLE
            }
        }
    }
}
