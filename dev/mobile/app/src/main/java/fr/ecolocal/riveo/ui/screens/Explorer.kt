package fr.ecolocal.riveo.ui.screens

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.List
import androidx.compose.material.icons.filled.CenterFocusStrong
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import fr.ecolocal.riveo.domain.*
import fr.ecolocal.riveo.platform.rememberNetworkAvailable
import fr.ecolocal.riveo.ui.theme.*
import fr.ecolocal.riveo.ui.transportIcon
import java.time.LocalDate

@Composable
internal fun ExploreScreen(
    events: List<RiveoEvent>, stops: List<TransportStop>, favorites: Set<String>,
    onFavorite: (String) -> Unit, onEvent: (RiveoEvent) -> Unit, onStop: (TransportStop) -> Unit,
    query: String, onQuery: (String) -> Unit, category: String, onCategory: (String) -> Unit,
    day: Int, onDay: (Int) -> Unit, mapMode: Boolean, onMapMode: (Boolean) -> Unit,
    focusId: String?, clearFocus: () -> Unit,
) {
    var layers by rememberSaveable { mutableStateOf(TransportKind.entries.map { it.label }) }
    var recenter by remember { mutableIntStateOf(0) }
    val today = LocalDate.now()
    val visible = events.filter {
        it.matchesSearch(query) && (category.isEmpty() || it.category == category) &&
            (day < 0 || it.startsAt.toLocalDate() == today.plusDays(day.toLong()))
    }
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp), verticalAlignment = Alignment.CenterVertically) {
            EventSearch(query, onQuery, Modifier.weight(1f)) { onMapMode(false) }
            TextButton(onClick = { onMapMode(!mapMode) }) {
                Icon(if (mapMode) Icons.AutoMirrored.Outlined.List else Icons.Outlined.Map, null, Modifier.size(19.dp))
                Spacer(Modifier.width(4.dp))
                Text(if (mapMode) "Liste" else "Carte")
            }
        }
        LazyRow(contentPadding = PaddingValues(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            item { Chip("Tout", day == -1 && category.isEmpty() && query.isEmpty()) {
                onDay(-1); onCategory(""); onQuery("")
            } }
            if (category.isNotEmpty()) item { Chip(category, true) { onCategory("") } }
            items(listOf(0, 1)) { offset ->
                Chip(if (offset == 0) "Aujourd’hui" else "Demain", day == offset) {
                    onDay(if (day == offset) -1 else offset)
                }
            }
            items(events.map { it.category }.distinct() - category) { label ->
                Chip(label, false) { onCategory(label) }
            }
        }
        if (!mapMode) {
            if (visible.isEmpty()) Text("Aucun événement pour cette recherche.", Modifier.padding(20.dp), color = Muted)
            LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                items(visible, key = { it.id }) { event ->
                    EventCard(event, event.id in favorites, { onFavorite(event.id) }, { onEvent(event) }, Modifier.fillMaxWidth())
                }
            }
        } else {
            LazyRow(contentPadding = PaddingValues(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                items(TransportKind.entries) { kind ->
                    val enabled = kind.label in layers
                    FilterChip(selected = enabled, onClick = {
                        layers = if (enabled) layers - kind.label else layers + kind.label
                    }, label = { Text(kind.label, fontSize = 11.sp) },
                        leadingIcon = { Icon(transportIcon(kind), null, Modifier.size(16.dp)) },
                        colors = FilterChipDefaults.filterChipColors(selectedContainerColor = BlueTint,
                            selectedLeadingIconColor = BrandBlue, selectedLabelColor = BrandBlue), shape = CircleShape)
                }
            }
            val context = LocalContext.current
            val networkAvailable = rememberNetworkAvailable()
            Box(Modifier.weight(1f).fillMaxWidth().clipToBounds()) {
                RiveoMap(visible, stops.filter { it.kind.label in layers }, focus = visible.find { it.id == focusId },
                    recenter = recenter, modifier = Modifier.fillMaxSize(), onEvent = onEvent, onStop = onStop)
                Surface(Modifier.align(Alignment.TopStart).padding(14.dp), shape = CircleShape, color = Chalk.copy(alpha = .96f), shadowElevation = 2.dp) {
                    Row(Modifier.padding(horizontal = 12.dp, vertical = 7.dp), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Box(Modifier.size(7.dp).background(Teal, CircleShape))
                        Text("Démonstration · données fictives", fontSize = 10.sp, fontWeight = FontWeight.Medium)
                    }
                }
                FilledIconButton(onClick = { clearFocus(); recenter++ }, modifier = Modifier.align(Alignment.TopEnd).padding(12.dp),
                    colors = IconButtonDefaults.filledIconButtonColors(containerColor = Chalk, contentColor = Night)) {
                    Icon(Icons.Default.CenterFocusStrong, "Recentrer sur Rouen")
                }
                if (!networkAvailable) Surface(
                    modifier = Modifier.align(Alignment.BottomStart).padding(start = 12.dp, bottom = 40.dp),
                    shape = RoundedCornerShape(12.dp), color = Chalk,
                ) {
                    Text("Hors connexion · fond de carte en cache si disponible", Modifier.padding(10.dp), fontSize = 10.sp, color = Night)
                }
                Surface(Modifier.align(Alignment.BottomEnd).clickable {
                    context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://www.openstreetmap.org/copyright")))
                }, color = Chalk.copy(alpha = .9f)) {
                    Text("© OpenStreetMap contributors", Modifier.padding(horizontal = 6.dp, vertical = 3.dp), fontSize = 9.sp)
                }
            }
            Row(Modifier.fillMaxWidth().padding(horizontal = 18.dp, vertical = 7.dp),
                horizontalArrangement = Arrangement.SpaceBetween) {
                Text("À découvrir autour de vous", fontSize = 14.sp, fontWeight = FontWeight.Bold)
                Text("${visible.size} lieu${if (visible.size > 1) "x" else ""}", color = Muted, fontSize = 12.sp)
            }
            EventCarousel(visible, favorites, onFavorite, onEvent, compact = true)
            Spacer(Modifier.height(8.dp))
        }
    }
}

@Composable
private fun Chip(label: String, selected: Boolean, onClick: () -> Unit) {
    FilterChip(selected = selected, onClick = onClick, label = { Text(label, fontSize = 12.sp) },
        colors = FilterChipDefaults.filterChipColors(selectedContainerColor = BrandBlue, selectedLabelColor = Color.White),
        shape = CircleShape)
}
