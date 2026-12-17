package fr.ecolocal.riveo.ui.screens

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import fr.ecolocal.riveo.domain.*
import fr.ecolocal.riveo.ui.*
import fr.ecolocal.riveo.ui.Badge
import fr.ecolocal.riveo.ui.components.AffluenceBus
import fr.ecolocal.riveo.ui.theme.*
import java.time.LocalDateTime

@Composable
internal fun EventDetails(event: RiveoEvent, stops: List<TransportStop>, passage: Passage?,
    favorite: Boolean, onFavorite: () -> Unit, onBack: () -> Unit, onStart: () -> Unit, onStop: (TransportStop) -> Unit) {
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Retour") }
            Text("Détail de l’événement", fontWeight = FontWeight.Bold)
        }
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
            Box {
                EventImage(event, Modifier.fillMaxWidth().height(205.dp))
                FavoriteButton(event, favorite, onFavorite, Modifier.align(Alignment.TopEnd).padding(10.dp))
            }
            Column(Modifier.offset(y = (-20).dp).background(Chalk, RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp))
                .fillMaxWidth().padding(20.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                Text(event.name, fontSize = 24.sp, lineHeight = 28.sp, fontWeight = FontWeight.Bold)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Badge(event.category, TealTint)
                    Badge(event.tag, BlueTint)
                }
                InfoLine(Icons.Outlined.CalendarMonth, "${dateLabel(event.startsAt)} · ${timeLabel(event.startsAt)} – ${timeLabel(event.endsAt)}")
                InfoLine(Icons.Outlined.Place, "${event.place}, Rouen\n${event.zone}")
                Text(event.description, color = Muted, style = MaterialTheme.typography.bodyMedium)
                Surface(color = Color.White, shape = RoundedCornerShape(22.dp)) {
                    Column(Modifier.fillMaxWidth().padding(14.dp)) {
                        Text("Pic d’affluence dans la zone", fontWeight = FontWeight.Bold)
                        AffluenceBus(event.passageCount)
                        Text("${event.basePoints} points × ${event.multiplier} = ${event.basePoints * event.multiplier} points",
                            color = BrandBlue, fontWeight = FontWeight.Bold)
                        Text("Passages et seuils simulés", fontSize = 12.sp, color = Muted)
                    }
                }
                if (stops.isNotEmpty()) Text("Pour vous y rendre", fontSize = 18.sp, fontWeight = FontWeight.Bold)
                stops.forEach { stop ->
                    Surface(onClick = { onStop(stop) }, color = Color.White, shape = RoundedCornerShape(16.dp)) {
                        Row(Modifier.fillMaxWidth().padding(12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            IconBubble(transportIcon(stop.kind), transportColor(stop.kind))
                            Column(Modifier.weight(1f)) {
                                Text(stop.name, fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                                Text(stop.detail, fontSize = 12.sp, color = Muted)
                            }
                        }
                    }
                }
                Text("Votre passage dans la zone est récompensé. Aucune participation à l’événement n’est vérifiée.", fontSize = 12.sp, color = Muted)
            }
        }
        Button(onClick = onStart, modifier = Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 10.dp).heightIn(min = 54.dp), shape = CircleShape,
            colors = ButtonDefaults.buttonColors(containerColor = Orange, contentColor = Night)) {
            Text(if (passage?.completed == true) "Voir mon passage validé" else if (passage != null) "Reprendre ma validation" else "Valider mon passage", fontWeight = FontWeight.Bold)
            Spacer(Modifier.width(10.dp)); Icon(Icons.AutoMirrored.Filled.ArrowForward, null, Modifier.size(18.dp))
        }
    }
}

@Composable
internal fun OutingsScreen(events: List<RiveoEvent>, passages: List<Passage>, favorites: Set<String>,
    onEvent: (RiveoEvent) -> Unit, onExplore: () -> Unit) {
    var past by rememberSaveable { mutableStateOf(false) }
    val visible = outings(events, favorites, passages, past, LocalDateTime.now())
    Column {
        Box(Modifier.padding(20.dp)) { PageTitle("Mes sorties", "Vos favoris et vos passages dans les zones.") }
        TabRow(selectedTabIndex = if (past) 1 else 0, containerColor = Chalk) {
            Tab(!past, onClick = { past = false }, text = { Text("À venir") })
            Tab(past, onClick = { past = true }, text = { Text("Passées") })
        }
        LazyColumn(contentPadding = PaddingValues(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            if (visible.isEmpty()) item {
                EmptyCard(Icons.Outlined.FavoriteBorder, if (past) "Aucune sortie passée" else "Aucune sortie à venir",
                    "Touchez le cœur d’une fiche pour retrouver la sortie ici.")
                Button(onClick = onExplore, Modifier.fillMaxWidth().padding(top = 16.dp)) { Text("Découvrir les sorties") }
            }
            items(visible, key = { it.id }) { event ->
                val passage = passages.find { it.eventId == event.id }
                Surface(onClick = { onEvent(event) }, shape = RoundedCornerShape(18.dp), color = Color.White) {
                    Row(Modifier.fillMaxWidth().padding(12.dp), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        EventImage(event, Modifier.size(74.dp).clip(RoundedCornerShape(12.dp)))
                        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text(event.name, fontWeight = FontWeight.Bold, fontSize = 15.sp, lineHeight = 18.sp)
                            Text("${dateLabel(event.startsAt)} · ${timeLabel(event.startsAt)}", fontSize = 12.sp, color = Muted)
                            if (passage != null) {
                                Badge(if (passage.completed) "Passage validé · +${passage.earnedPoints} pts" else "À terminer",
                                    if (passage.completed) TealTint else BlueTint)
                                Text("QR ${if (passage.qrValidated) "✓" else "à lire"} · NFC ${if (passage.nfcValidated) "✓" else "à lire"}", fontSize = 11.sp)
                            }
                        }
                        if (event.id in favorites) Icon(Icons.Outlined.Favorite, "Favori", tint = BrandBlue)
                        else Icon(Icons.Outlined.ChevronRight, null)
                    }
                }
            }
        }
    }
}
