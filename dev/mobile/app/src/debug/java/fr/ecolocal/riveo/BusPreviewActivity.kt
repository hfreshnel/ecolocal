package fr.ecolocal.riveo

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.view.WindowCompat
import fr.ecolocal.riveo.ui.components.RiveoWordmark
import fr.ecolocal.riveo.ui.components.AffluenceBus
import fr.ecolocal.riveo.domain.ZoneTraffic
import kotlin.math.roundToInt
import fr.ecolocal.riveo.ui.theme.*

/** Écran d'étude graphique uniquement présent dans les builds debug. */
class BusPreviewActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        WindowCompat.getInsetsController(window, window.decorView).isAppearanceLightStatusBars = true
        setContent {
            RiveoTheme {
                var level by rememberSaveable { mutableFloatStateOf(.78f) }
                Column(Modifier.fillMaxSize().background(Chalk).safeDrawingPadding()
                    .verticalScroll(rememberScrollState()).padding(22.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                    RiveoWordmark()
                    Text("Le bus d’affluence.", fontSize = 24.sp, fontWeight = FontWeight.Bold)
                    Text("Étude graphique · graduations illustratives", fontSize = 12.sp, color = Muted)
                    BusCard("Aujourd’hui · 18:00", "Les quais en mouvement", "Quai de la Bourse", level)
                    Surface(color = TealTint, shape = RoundedCornerShape(20.dp)) {
                        Column(Modifier.padding(16.dp)) {
                            Text("Essayer le remplissage", fontWeight = FontWeight.SemiBold)
                            Slider(value = level, onValueChange = { level = it }, valueRange = 0f..1f)
                            Text("${(level * ZoneTraffic.maximum).roundToInt()} passages · seuils de démonstration", fontSize = 11.sp, color = Muted)
                        }
                    }
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        TextButton(onClick = { level = .15f }) { Text("Bas") }
                        TextButton(onClick = { level = .48f }) { Text("Moyen") }
                        TextButton(onClick = { level = .78f }) { Text("Pic") }
                        TextButton(onClick = { level = 1f }) { Text("Maximum") }
                    }
                    Text("Trois niveaux, un même objet", fontWeight = FontWeight.Bold, fontSize = 17.sp)
                    listOf(.15f to "Zone calme", .48f to "Affluence soutenue", .78f to "Pic d’affluence").forEach { (fill, label) ->
                        Surface(color = Color.White, shape = RoundedCornerShape(18.dp)) {
                            Column(Modifier.fillMaxWidth().padding(12.dp)) {
                                Text(label, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                                AffluenceBus(passageCount = (fill * ZoneTraffic.maximum).roundToInt())
                            }
                        }
                    }
                    TextButton(onClick = { finish() }) { Text("Fermer l’aperçu") }
                }
            }
        }
    }
}

@Composable
private fun BusCard(date: String, title: String, place: String, level: Float) {
    Surface(color = Color.White, shape = RoundedCornerShape(24.dp), shadowElevation = 1.dp) {
        Column(Modifier.fillMaxWidth().padding(18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(date, color = Night, fontSize = 12.sp, fontWeight = FontWeight.SemiBold,
                modifier = Modifier.background(Orange.copy(alpha = .18f), RoundedCornerShape(20.dp)).padding(horizontal = 12.dp, vertical = 7.dp))
            Text(title, fontSize = 19.sp, fontWeight = FontWeight.Bold)
            Text(place, color = Muted, fontSize = 12.sp)
            Spacer(Modifier.height(2.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text("Pic d’affluence", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                Text("Dans la zone", fontSize = 11.sp, color = Muted)
            }
            AffluenceBus(passageCount = (level * ZoneTraffic.maximum).roundToInt())
            Text("Jusqu’à ${100 * ZoneTraffic.multiplier((level * ZoneTraffic.maximum).roundToInt())} points", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
        }
    }
}
