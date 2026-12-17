package fr.ecolocal.riveo.ui

import androidx.lifecycle.ViewModel
import fr.ecolocal.riveo.domain.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

/** Les écrans ne connaissent ni le stockage ni la future API. */
class RiveoViewModel(private val repository: RiveoRepository) : ViewModel() {
    val events = repository.events
    val stops = repository.stops
    val archivedEvents = repository.archivedEvents
    private val _favorites = MutableStateFlow(repository.favorites())
    val favorites = _favorites.asStateFlow()
    fun toggleFavorite(id: String) {
        repository.toggleFavorite(id)
        _favorites.value = repository.favorites()
    }
    private val _passages = MutableStateFlow(repository.passages())
    val passages = _passages.asStateFlow()
    fun begin(id: String) { repository.begin(id); refresh() }
    fun validateQr(id: String) { repository.validateQr(id); refresh() }
    fun validateNfc(id: String) { repository.validateNfc(id); refresh() }
    fun reset() { repository.reset(); _favorites.value = repository.favorites(); refresh() }
    private fun refresh() { _passages.value = repository.passages() }
}
