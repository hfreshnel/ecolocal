package fr.ecolocal.riveo

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import fr.ecolocal.riveo.data.HttpApiHealthRepository
import fr.ecolocal.riveo.ui.RiveoViewModel
import fr.ecolocal.riveo.ui.screens.HomeScreen

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            val model: RiveoViewModel = viewModel(factory = viewModelFactory {
                initializer { RiveoViewModel(HttpApiHealthRepository(BuildConfig.API_BASE_URL)) }
            })
            val connection = model.connection.collectAsStateWithLifecycle()
            MaterialTheme {
                HomeScreen(connection.value, model::checkConnection)
            }
        }
    }
}
