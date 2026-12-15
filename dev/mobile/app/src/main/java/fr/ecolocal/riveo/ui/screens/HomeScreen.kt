package fr.ecolocal.riveo.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import fr.ecolocal.riveo.ui.ConnectionState

@Composable
fun HomeScreen(connection: ConnectionState, onCheckConnection: () -> Unit) {
    Surface(modifier = Modifier.fillMaxSize()) {
        Column(
            modifier = Modifier.padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(20.dp),
        ) {
            Text("Riveo", style = MaterialTheme.typography.displayMedium)
            Text("Bougez dans la Métropole, gagnez des points et profitez des commerces partenaires.")
            Text("Prototype en préparation", style = MaterialTheme.typography.titleMedium)
            Text(when (connection) {
                ConnectionState.IDLE -> "Connexion à l’API à vérifier."
                ConnectionState.CHECKING -> "Vérification en cours…"
                ConnectionState.CONNECTED -> "API Riveo connectée."
                ConnectionState.UNAVAILABLE -> "API indisponible. Vérifiez le serveur et son adresse."
            })
            Button(onClick = onCheckConnection, enabled = connection != ConnectionState.CHECKING) {
                Text("Vérifier la connexion")
            }
        }
    }
}
