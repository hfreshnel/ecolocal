package fr.ecolocal.riveo.ui

import android.content.Intent
import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import fr.ecolocal.riveo.domain.*
import fr.ecolocal.riveo.platform.rememberNetworkAvailable
import fr.ecolocal.riveo.ui.screens.RiveoMap
import fr.ecolocal.riveo.ui.theme.*
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

private val french = Locale.FRANCE
private fun dateLabel(date: LocalDateTime): String = when (date.toLocalDate()) {
    LocalDate.now() -> "Aujourd’hui"
    LocalDate.now().plusDays(1) -> "Demain"
    else -> date.format(DateTimeFormatter.ofPattern("EEE d MMM", french))
}
private fun timeLabel(date: LocalDateTime) = date.format(DateTimeFormatter.ofPattern("HH:mm"))
private fun transportIcon(kind: TransportKind) = when (kind) {
    TransportKind.BUS -> Icons.Default.DirectionsBus
    TransportKind.METRO -> Icons.Default.Subway
    TransportKind.BIKE -> Icons.Default.PedalBike
}
private fun transportColor(kind: TransportKind) = when (kind) {
    TransportKind.BUS -> Sky
    TransportKind.METRO -> Lavender
    TransportKind.BIKE -> Citron
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RiveoApp(
    events: List<RiveoEvent>, stops: List<TransportStop>, passages: List<Passage>,
    onBegin: (String) -> Unit, onQr: (String) -> Unit, onNfc: (String) -> Unit,
    nfcEventId: String?, nfcAvailable: Boolean, nfcEnabled: Boolean,
    onCancelNfc: () -> Unit, onNfcSettings: () -> Unit,
    message: String?, onMessageShown: () -> Unit, onReset: () -> Unit,
) {
    var tab by rememberSaveable { mutableIntStateOf(0) }
    var selectedId by rememberSaveable { mutableStateOf<String?>(null) }
    var validationId by rememberSaveable { mutableStateOf<String?>(null) }
    var stopId by rememberSaveable { mutableStateOf<String?>(null) }
    var resetDialog by remember { mutableStateOf(false) }
    val snackbar = remember { SnackbarHostState() }
    val balance = passages.filter { it.completed }.sumOf { it.earnedPoints }
    val selected = events.find { it.id == selectedId }
    val validation = events.find { it.id == validationId }
    val selectedStop = stops.find { it.id == stopId }
    LaunchedEffect(message) { message?.let { snackbar.showSnackbar(it); onMessageShown() } }
    BackHandler(enabled = validationId != null) { validationId = null }
    Scaffold(containerColor = Ivory, snackbarHost = { SnackbarHost(snackbar) }, bottomBar = {
        if (validation == null) NavigationBar(containerColor = Ivory, tonalElevation = 0.dp) {
            listOf("Explorer" to Icons.Default.Map, "Mes passages" to Icons.Default.CheckCircle,
                "Mes points" to Icons.Default.Stars).forEachIndexed { index, item ->
                NavigationBarItem(selected = tab == index, onClick = { tab = index },
                    icon = { Icon(item.second, null) },
                    label = { Text(item.first, fontSize = 11.sp, fontWeight = FontWeight.SemiBold) },
                    colors = NavigationBarItemDefaults.colors(indicatorColor = Citron,
                        selectedIconColor = Forest, selectedTextColor = Forest, unselectedTextColor = Muted))
            }
        }
    }) { padding ->
        Column(Modifier.fillMaxSize().padding(padding)) {
            if (validation != null) ValidationScreen(validation, passages.find { it.eventId == validation.id },
                onBack = { validationId = null }, onQr = { onQr(validation.id) }, onNfc = { onNfc(validation.id) },
                onWallet = { validationId = null; tab = 2 })
            else {
                Header(balance) { tab = 2 }
                when (tab) {
                    0 -> ExploreScreen(events, stops, onEvent = { selectedId = it.id }, onStop = { stopId = it.id })
                    1 -> PassagesScreen(events, passages) { onBegin(it.id); validationId = it.id }
                    else -> WalletScreen(passages, onExplore = { tab = 0 }, onReset = { resetDialog = true })
                }
            }
        }
    }
    if (selected != null && validation == null) ModalBottomSheet(
        onDismissRequest = { selectedId = null }, containerColor = Ivory,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)) {
        EventDetails(selected, stops.filter { selected.id in it.eventIds }, passages.find { it.eventId == selected.id },
            onStart = { onBegin(selected.id); validationId = selected.id; selectedId = null }, onStop = { stopId = it.id })
    }
    if (selectedStop != null) AlertDialog(onDismissRequest = { stopId = null },
        icon = { Icon(transportIcon(selectedStop.kind), null) }, title = { Text(selectedStop.name) },
        text = { Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Badge(selectedStop.kind.label, transportColor(selectedStop.kind)); Text(selectedStop.detail)
            Text("Horaires et disponibilités de démonstration.", style = MaterialTheme.typography.bodySmall, color = Muted)
        } }, confirmButton = { TextButton(onClick = { stopId = null }) { Text("Compris") } })
    if (nfcEventId != null) AlertDialog(onDismissRequest = onCancelNfc,
        icon = { Icon(Icons.Default.Nfc, null, Modifier.size(48.dp), tint = Forest) },
        title = { Text(if (!nfcAvailable) "NFC non disponible" else if (!nfcEnabled) "Activez le NFC" else "Approchez votre carte") },
        text = { Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
            Text(when {
                !nfcAvailable -> "Ce téléphone ne possède pas de lecteur NFC. Utilisez un appareil compatible pour cette étape."
                !nfcEnabled -> "Activez le NFC dans les paramètres du téléphone, puis revenez ici."
                else -> "Placez une carte ou un tag NFC au dos du téléphone et maintenez-le quelques instants."
            })
            if (nfcAvailable && nfcEnabled) {
                LinearProgressIndicator(Modifier.fillMaxWidth(), color = Vegetal)
                Text("En attente de lecture…", color = Muted)
            }
            Text("POC : tout tag détectable est accepté.", style = MaterialTheme.typography.bodySmall, color = Muted)
        } }, confirmButton = {
            if (nfcAvailable && !nfcEnabled) TextButton(onClick = onNfcSettings) { Text("Ouvrir les paramètres") }
            else TextButton(onClick = onCancelNfc) { Text("Fermer") }
        }, dismissButton = {
            if (nfcAvailable && !nfcEnabled) TextButton(onClick = onCancelNfc) { Text("Annuler") }
        })
    if (resetDialog) AlertDialog(onDismissRequest = { resetDialog = false }, title = { Text("Recommencer la démo ?") },
        text = { Text("Le solde, les passages et les lectures enregistrés seront remis à zéro sur ce téléphone.") },
        confirmButton = { TextButton(onClick = { onReset(); resetDialog = false }) { Text("Réinitialiser") } },
        dismissButton = { TextButton(onClick = { resetDialog = false }) { Text("Annuler") } })
}

@Composable
private fun Header(balance: Int, onBalance: () -> Unit) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 22.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween) {
        Column {
            Text("RIVEO", fontSize = 31.sp, fontWeight = FontWeight.Black, letterSpacing = (-1.6).sp)
            Box(Modifier.width(68.dp).height(4.dp).clip(CircleShape).background(Coral))
        }
        Surface(onClick = onBalance, shape = CircleShape, color = Forest) {
            Row(Modifier.padding(horizontal = 15.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Icon(Icons.Default.Stars, null, tint = Citron, modifier = Modifier.size(18.dp))
                Text("$balance pts", color = Ivory, fontWeight = FontWeight.Bold)
            }
        }
    }
}

@Composable
private fun ExploreScreen(events: List<RiveoEvent>, stops: List<TransportStop>, onEvent: (RiveoEvent) -> Unit, onStop: (TransportStop) -> Unit) {
    var filter by rememberSaveable { mutableStateOf("Tout") }
    var recenter by remember { mutableIntStateOf(0) }
    var focusId by rememberSaveable { mutableStateOf<String?>(null) }
    val selectEvent: (RiveoEvent) -> Unit = { focusId = it.id; onEvent(it) }
    var search by rememberSaveable { mutableStateOf("") }
    var searching by rememberSaveable { mutableStateOf(false) }
    val visible = events.filter { search.isBlank() || "${it.name} ${it.zone} ${it.place}".contains(search, ignoreCase = true) }
    val context = LocalContext.current
    val networkAvailable = rememberNetworkAvailable()
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 22.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween) {
            Column {
                Text("On sort, on bouge ?", fontSize = 23.sp, fontWeight = FontWeight.Bold, letterSpacing = (-0.5).sp)
                Text("Rouen, les deux rives et vous.", color = Muted, fontSize = 13.sp)
            }
            IconButton(onClick = { searching = !searching; if (!searching) search = "" }) {
                Icon(if (searching) Icons.Default.Close else Icons.Default.Search, "Rechercher un événement")
            }
        }
        if (searching) OutlinedTextField(value = search, onValueChange = { search = it }, singleLine = true,
            placeholder = { Text("Nom, lieu ou quartier") }, modifier = Modifier.fillMaxWidth().padding(horizontal = 20.dp), shape = CircleShape)
        LazyRow(contentPadding = PaddingValues(horizontal = 20.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            items(listOf("Tout", "Événements", "Bus", "Métro", "Lovélo")) { item ->
                FilterChip(selected = filter == item, onClick = { filter = item }, label = { Text(item, fontSize = 12.sp) },
                    colors = FilterChipDefaults.filterChipColors(selectedContainerColor = Forest, selectedLabelColor = Ivory), shape = CircleShape)
            }
        }
        Box(Modifier.weight(1f).fillMaxWidth().clipToBounds()) {
            RiveoMap(visible, stops, filter, focus = events.find { it.id == focusId }, recenter = recenter, modifier = Modifier.fillMaxSize(), onEvent = selectEvent, onStop = onStop)
            Surface(Modifier.align(Alignment.TopStart).padding(14.dp), shape = CircleShape, color = Ivory.copy(alpha = .96f), shadowElevation = 2.dp) {
                Row(Modifier.padding(horizontal = 12.dp, vertical = 7.dp), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    Box(Modifier.size(7.dp).background(Vegetal, CircleShape))
                    Text("Démonstration · données fictives", fontSize = 10.sp, fontWeight = FontWeight.Medium)
                }
            }
            FilledIconButton(onClick = { focusId = null; recenter++ }, modifier = Modifier.align(Alignment.TopEnd).padding(12.dp),
                colors = IconButtonDefaults.filledIconButtonColors(containerColor = Ivory, contentColor = Forest)) {
                Icon(Icons.Default.CenterFocusStrong, "Recentrer sur Rouen")
            }
            if (!networkAvailable) Surface(
                modifier = Modifier.align(Alignment.BottomStart).padding(start = 12.dp, bottom = 40.dp),
                shape = RoundedCornerShape(12.dp), color = Ivory,
            ) {
                Text("Hors connexion · fond de carte en cache si disponible", Modifier.padding(10.dp), fontSize = 10.sp, color = Forest)
            }
            Surface(Modifier.align(Alignment.BottomEnd).clickable {
                context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://www.openstreetmap.org/copyright")))
            }, color = Ivory.copy(alpha = .9f)) {
                Text("© OpenStreetMap contributors", Modifier.padding(horizontal = 6.dp, vertical = 3.dp), fontSize = 9.sp)
            }
        }
        Row(Modifier.fillMaxWidth().padding(start = 22.dp, end = 22.dp, top = 14.dp, bottom = 9.dp), horizontalArrangement = Arrangement.SpaceBetween) {
            Text("À découvrir autour de vous", fontWeight = FontWeight.Bold, fontSize = 15.sp)
            Text("${visible.size} lieux", color = Muted, fontSize = 12.sp)
        }
        if (visible.isEmpty()) Text("Aucun événement pour cette recherche.", Modifier.padding(22.dp), color = Muted)
        else LazyRow(contentPadding = PaddingValues(start = 20.dp, end = 20.dp, bottom = 12.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            items(visible, key = { it.id }) { event -> EventCard(event) { selectEvent(event) } }
        }
    }
}

@Composable
private fun EventCard(event: RiveoEvent, onClick: () -> Unit) {
    Surface(onClick = onClick, modifier = Modifier.width(285.dp), shape = RoundedCornerShape(22.dp), color = Color.White,
        border = BorderStroke(1.dp, Color(0xFFE2E9DF))) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Badge("${dateLabel(event.startsAt)} · ${timeLabel(event.startsAt)}", Coral.copy(alpha = .18f))
                Text("×${event.multiplier}", fontWeight = FontWeight.Black, fontSize = 18.sp)
            }
            Text(event.name, fontSize = 16.sp, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                Icon(Icons.Default.Place, null, Modifier.size(13.dp), tint = Muted)
                Text(event.place, fontSize = 12.sp, color = Muted, maxLines = 1)
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("Jusqu’à ${event.basePoints * event.multiplier} points", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                Icon(Icons.AutoMirrored.Filled.ArrowForward, null, Modifier.size(16.dp))
            }
        }
    }
}

@Composable
private fun EventDetails(event: RiveoEvent, stops: List<TransportStop>, passage: Passage?, onStart: () -> Unit, onStop: (TransportStop) -> Unit) {
    Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(start = 24.dp, end = 24.dp, bottom = 28.dp),
        verticalArrangement = Arrangement.spacedBy(18.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            Badge(event.category, Coral.copy(alpha = .22f))
            Text("${dateLabel(event.startsAt)} · ${timeLabel(event.startsAt)}", fontWeight = FontWeight.Bold, fontSize = 13.sp)
        }
        Text(event.name, style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
        InfoLine(Icons.Default.Place, "${event.place}\n${event.zone}")
        InfoLine(Icons.Default.Schedule, "${timeLabel(event.startsAt)} – ${timeLabel(event.endsAt)}")
        Text(event.description, color = Muted, style = MaterialTheme.typography.bodyMedium)
        AffluenceCard(event)
        Text("Pour vous y rendre", fontSize = 18.sp, fontWeight = FontWeight.Bold)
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
        Button(onClick = onStart, modifier = Modifier.fillMaxWidth().height(54.dp), shape = RoundedCornerShape(18.dp)) {
            Text(if (passage?.completed == true) "Voir mon passage validé" else if (passage != null) "Reprendre ma validation" else "Valider mon passage", fontWeight = FontWeight.Bold)
            Spacer(Modifier.width(10.dp)); Icon(Icons.AutoMirrored.Filled.ArrowForward, null, Modifier.size(18.dp))
        }
    }
}

@Composable
private fun AffluenceCard(event: RiveoEvent) {
    Surface(color = Forest, shape = RoundedCornerShape(22.dp)) {
        Row(Modifier.fillMaxWidth().padding(20.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                Text("LA ZONE EST EN MOUVEMENT", color = Ivory.copy(alpha = .65f), fontSize = 9.sp, letterSpacing = 1.sp)
                Text("Affluence ${event.attendance.lowercase(french)}", color = Ivory, fontWeight = FontWeight.Bold, fontSize = 18.sp)
                Text("${event.basePoints} points × ${event.multiplier} = ${event.basePoints * event.multiplier} points", color = Citron, fontSize = 13.sp)
                Text("Indicateur simulé pour le POC", color = Ivory.copy(alpha = .6f), fontSize = 10.sp)
            }
            Text("×${event.multiplier}", color = Citron, fontSize = 44.sp, fontWeight = FontWeight.Black)
        }
    }
}

@Composable
private fun ValidationScreen(event: RiveoEvent, passage: Passage?, onBack: () -> Unit, onQr: () -> Unit, onNfc: () -> Unit, onWallet: () -> Unit) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 22.dp), verticalArrangement = Arrangement.spacedBy(20.dp)) {
        Row(Modifier.fillMaxWidth().padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Retour à la carte") }
            Text("Mon passage", fontSize = 18.sp, fontWeight = FontWeight.Bold)
        }
        Badge(event.zone, Mint)
        Text(if (passage?.completed == true) "Bien joué,\nvous faites bouger Rouen." else "Deux gestes,\nun passage récompensé.",
            fontSize = 29.sp, lineHeight = 34.sp, fontWeight = FontWeight.Bold, letterSpacing = (-0.7).sp)
        Text("${event.name}\n${dateLabel(event.startsAt)} · ${timeLabel(event.startsAt)}", color = Muted, fontSize = 14.sp)
        if (passage?.completed == true) Surface(color = Citron, shape = RoundedCornerShape(28.dp)) {
            Column(Modifier.fillMaxWidth().padding(28.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Icon(Icons.Default.CheckCircle, null, Modifier.size(48.dp))
                Text("+${passage.earnedPoints}", fontSize = 54.sp, fontWeight = FontWeight.Black)
                Text("points ajoutés à votre solde", fontWeight = FontWeight.Medium)
                Text("${passage.basePoints} points × multiplicateur ${passage.multiplier}", fontSize = 12.sp)
            }
        }
        ValidationStep("01", "Confirmer mon passage", "Scannez un QR code dans la zone.", Icons.Default.QrCodeScanner,
            passage?.qrValidated == true, "Scanner le QR code", onQr)
        ValidationStep("02", "Valider mon transport", "Approchez votre carte de transport en NFC.", Icons.Default.Nfc,
            passage?.nfcValidated == true, "Lire ma carte NFC", onNfc)
        if (passage?.completed != true) {
            AffluenceCard(event.copy(multiplier = passage?.multiplier ?: event.multiplier))
            Text("Les deux lectures débloquent vos points, dans l’ordre de votre choix. Le multiplicateur est fixé au début de ce passage.", fontSize = 12.sp, color = Muted)
        } else Button(onClick = onWallet, modifier = Modifier.fillMaxWidth().height(54.dp)) {
            Text("Voir mes points"); Spacer(Modifier.width(10.dp)); Icon(Icons.AutoMirrored.Filled.ArrowForward, null)
        }
        Text("DÉMONSTRATION · QR et NFC quelconques acceptés. Aucun contenu de ticket ou de carte n’est conservé.", fontSize = 10.sp, color = Muted,
            modifier = Modifier.padding(bottom = 24.dp))
    }
}

@Composable
private fun ValidationStep(number: String, title: String, description: String, icon: ImageVector, done: Boolean, action: String, onClick: () -> Unit) {
    Surface(color = if (done) Mint else Color.White, shape = RoundedCornerShape(22.dp),
        border = BorderStroke(1.dp, if (done) Vegetal.copy(alpha = .4f) else Color(0xFFE2E9DF))) {
        Column(Modifier.fillMaxWidth().padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                IconBubble(if (done) Icons.Default.Check else icon, if (done) Vegetal.copy(alpha = .2f) else Lavender.copy(alpha = .3f))
                Column(Modifier.weight(1f)) {
                    Text(title, fontWeight = FontWeight.Bold, fontSize = 16.sp)
                    Text(if (done) "Validé" else description, color = if (done) Forest else Muted, fontSize = 12.sp)
                }
                Text(number, color = Muted, fontSize = 12.sp)
            }
            if (!done) OutlinedButton(onClick = onClick, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(12.dp)) { Text(action) }
        }
    }
}

@Composable
private fun PassagesScreen(events: List<RiveoEvent>, passages: List<Passage>, onResume: (RiveoEvent) -> Unit) {
    LazyColumn(contentPadding = PaddingValues(22.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item { PageTitle("Mes passages", "Vos découvertes, une rive après l’autre.") }
        if (passages.isEmpty()) item { EmptyCard(Icons.Default.Explore, "Votre premier passage vous attend",
            "Choisissez un événement sur la carte, puis confirmez votre passage dans sa zone.") }
        items(passages.reversed(), key = { it.eventId }) { passage ->
            val event = events.find { it.id == passage.eventId }
            Surface(onClick = { event?.let(onResume) }, enabled = event != null, color = Color.White, shape = RoundedCornerShape(20.dp)) {
                Column(Modifier.fillMaxWidth().padding(18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Badge(if (passage.completed) "Validé" else "À terminer", if (passage.completed) Mint else Coral.copy(alpha = .2f))
                        Text(if (passage.completed) "+${passage.earnedPoints} pts" else "×${passage.multiplier}", fontWeight = FontWeight.Bold)
                    }
                    Text(passage.eventName, fontWeight = FontWeight.Bold, fontSize = 17.sp)
                    Text(passage.zone, color = Muted, fontSize = 12.sp)
                    Text("QR ${if (passage.qrValidated) "✓" else "à lire"}   ·   NFC ${if (passage.nfcValidated) "✓" else "à lire"}", fontSize = 12.sp)
                }
            }
        }
    }
}

@Composable
private fun WalletScreen(passages: List<Passage>, onExplore: () -> Unit, onReset: () -> Unit) {
    val completed = passages.filter { it.completed }
    val balance = completed.sumOf { it.earnedPoints }
    LazyColumn(contentPadding = PaddingValues(22.dp), verticalArrangement = Arrangement.spacedBy(20.dp)) {
        item { PageTitle("Mes points", "Chaque déplacement fait la différence.") }
        item { Surface(color = Forest, shape = RoundedCornerShape(28.dp)) {
            Column(Modifier.fillMaxWidth().padding(26.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("VOTRE SOLDE RIVEO", color = Ivory.copy(alpha = .7f), letterSpacing = 1.5.sp, fontSize = 10.sp)
                Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("$balance", fontSize = 64.sp, fontWeight = FontWeight.Black, color = Citron)
                    Text("points", color = Ivory, modifier = Modifier.padding(bottom = 13.dp), fontSize = 18.sp)
                }
                Text("${completed.size} passage${if (completed.size > 1) "s" else ""} validé${if (completed.size > 1) "s" else ""}", color = Ivory, fontSize = 13.sp)
            }
        } }
        item { Surface(color = Lavender.copy(alpha = .25f), shape = RoundedCornerShape(20.dp)) {
            Row(Modifier.padding(18.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Icon(Icons.Default.Redeem, null)
                Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                    Text("Bientôt, des avantages locaux", fontWeight = FontWeight.Bold)
                    Text("La conversion en bons chez les commerces partenaires arrivera dans une prochaine étape.", fontSize = 12.sp, color = Muted)
                }
            }
        } }
        item { Text("Historique", fontWeight = FontWeight.Bold, fontSize = 20.sp) }
        if (completed.isEmpty()) item {
            EmptyCard(Icons.Default.Stars, "Tout commence par une sortie", "Vos points apparaîtront ici après la validation de vos deux lectures.")
            Spacer(Modifier.height(16.dp)); Button(onClick = onExplore, modifier = Modifier.fillMaxWidth()) { Text("Explorer la carte") }
        }
        items(completed.reversed(), key = { it.eventId }) { passage ->
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                IconBubble(Icons.Default.Check, Mint)
                Column(Modifier.weight(1f)) {
                    Text(passage.eventName, fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                    Text("${passage.zone} · ×${passage.multiplier}", color = Muted, fontSize = 12.sp)
                }
                Text("+${passage.earnedPoints}", fontWeight = FontWeight.Bold)
            }
            HorizontalDivider(Modifier.padding(top = 14.dp), color = Mint)
        }
        item { TextButton(onClick = onReset, modifier = Modifier.fillMaxWidth().padding(top = 12.dp)) {
            Icon(Icons.Default.Refresh, null, Modifier.size(16.dp)); Spacer(Modifier.width(8.dp)); Text("Réinitialiser la démonstration", fontSize = 12.sp)
        } }
    }
}

@Composable
private fun PageTitle(title: String, subtitle: String) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(title, fontSize = 29.sp, fontWeight = FontWeight.Bold, letterSpacing = (-0.7).sp)
        Text(subtitle, color = Muted, fontSize = 13.sp)
    }
}
@Composable
private fun EmptyCard(icon: ImageVector, title: String, description: String) {
    Surface(color = Mint, shape = RoundedCornerShape(22.dp)) {
        Column(Modifier.fillMaxWidth().padding(24.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Icon(icon, null, Modifier.size(32.dp)); Text(title, fontWeight = FontWeight.Bold, fontSize = 18.sp)
            Text(description, color = Muted, fontSize = 13.sp)
        }
    }
}
@Composable
private fun Badge(text: String, color: Color) {
    Surface(color = color, shape = CircleShape) { Text(text, Modifier.padding(horizontal = 11.dp, vertical = 6.dp), fontSize = 11.sp, fontWeight = FontWeight.SemiBold) }
}
@Composable
private fun IconBubble(icon: ImageVector, color: Color) {
    Box(Modifier.size(42.dp).background(color, RoundedCornerShape(14.dp)), contentAlignment = Alignment.Center) {
        Icon(icon, null, Modifier.size(22.dp), tint = Forest)
    }
}
@Composable
private fun InfoLine(icon: ImageVector, label: String) {
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, Modifier.size(18.dp), tint = Forest); Text(label, fontSize = 14.sp, color = Muted)
    }
}
