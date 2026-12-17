package fr.ecolocal.riveo.ui

import androidx.activity.compose.BackHandler
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import fr.ecolocal.riveo.R
import fr.ecolocal.riveo.ui.screens.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.*
import androidx.compose.material.icons.outlined.*
import fr.ecolocal.riveo.ui.components.RiveoWordmark
import fr.ecolocal.riveo.ui.components.BrandWaves
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import fr.ecolocal.riveo.domain.*
import fr.ecolocal.riveo.ui.theme.*
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

private val french = Locale.FRANCE
internal fun dateLabel(date: LocalDateTime): String = when (date.toLocalDate()) {
    LocalDate.now() -> "Aujourd’hui"
    LocalDate.now().plusDays(1) -> "Demain"
    else -> date.format(DateTimeFormatter.ofPattern("EEE d MMM", french))
}
internal fun timeLabel(date: LocalDateTime) = date.format(DateTimeFormatter.ofPattern("HH:mm"))
internal fun transportIcon(kind: TransportKind) = when (kind) {
    TransportKind.BUS -> Icons.Outlined.DirectionsBus
    TransportKind.METRO -> Icons.Outlined.Subway
    TransportKind.BIKE -> Icons.Outlined.PedalBike
}
internal fun transportColor(kind: TransportKind) = when (kind) {
    TransportKind.BUS -> BlueTint
    TransportKind.METRO -> TealTint
    TransportKind.BIKE -> Yellow
}

@Composable
fun RiveoApp(
    events: List<RiveoEvent>, stops: List<TransportStop>, passages: List<Passage>,
    archivedEvents: List<RiveoEvent>, favorites: Set<String>, onFavorite: (String) -> Unit,
    onBegin: (String) -> Unit, onQr: (String) -> Unit, onNfc: (String) -> Unit,
    nfcEventId: String?, nfcAvailable: Boolean, nfcEnabled: Boolean,
    onCancelNfc: () -> Unit, onNfcSettings: () -> Unit,
    message: String?, onMessageShown: () -> Unit, onReset: () -> Unit,
) {
    var tab by rememberSaveable { mutableIntStateOf(0) }
    var selectedId by rememberSaveable { mutableStateOf<String?>(null) }
    var validating by rememberSaveable { mutableStateOf(false) }
    var stopId by rememberSaveable { mutableStateOf<String?>(null) }
    var profile by rememberSaveable { mutableStateOf(false) }
    var resetDialog by remember { mutableStateOf(false) }
    var query by rememberSaveable { mutableStateOf("") }
    var category by rememberSaveable { mutableStateOf("") }
    var day by rememberSaveable { mutableIntStateOf(-1) }
    var mapMode by rememberSaveable { mutableStateOf(true) }
    var focusId by rememberSaveable { mutableStateOf<String?>(null) }
    val screenState = rememberSaveableStateHolder()
    val snackbar = remember { SnackbarHostState() }
    val balance = passages.filter { it.completed }.sumOf { it.earnedPoints }
    val catalog = events + archivedEvents
    val selected = catalog.find { it.id == selectedId }
    val selectedStop = stops.find { it.id == stopId }
    val openEvent: (RiveoEvent) -> Unit = {
        selectedId = it.id
        if (tab == 1) focusId = it.id
    }
    fun explore(map: Boolean, filter: String = "", search: String = "") {
        category = filter
        query = search
        day = -1
        mapMode = map
        focusId = null
        tab = 1
    }
    fun back() {
        when {
            validating -> validating = false
            selectedId != null -> selectedId = null
            else -> tab = 0
        }
    }
    LaunchedEffect(message) { message?.let { snackbar.showSnackbar(it); onMessageShown() } }
    BackHandler(enabled = selectedId != null || tab != 0) { back() }
    Scaffold(containerColor = Chalk, snackbarHost = { SnackbarHost(snackbar) }, bottomBar = {
        if (selected == null) NavigationBar(containerColor = Color.White, tonalElevation = 0.dp) {
            listOf("Accueil" to Icons.Outlined.Home, "Explorer" to Icons.Outlined.Map,
                "Mes sorties" to Icons.Outlined.CalendarMonth, "Mes points" to Icons.Outlined.Stars)
                .forEachIndexed { index, item ->
                    NavigationBarItem(selected = tab == index, onClick = { tab = index },
                        icon = { Icon(item.second, null) },
                        label = { Text(item.first, fontSize = 11.sp, maxLines = 1, fontWeight = FontWeight.SemiBold) },
                        colors = NavigationBarItemDefaults.colors(indicatorColor = BlueTint,
                            selectedIconColor = BrandBlue, selectedTextColor = BrandBlue, unselectedTextColor = Muted))
                }
        }
    }) { padding ->
        Column(Modifier.fillMaxSize().padding(padding).consumeWindowInsets(padding).imePadding()) {
            if (selected != null) {
                val passage = passages.find { it.eventId == selected.id }
                if (validating) ValidationScreen(selected, passage, onBack = ::back,
                    onQr = { onQr(selected.id) }, onNfc = { onNfc(selected.id) },
                    onWallet = { validating = false; selectedId = null; tab = 3 })
                else screenState.SaveableStateProvider("detail") {
                    EventDetails(selected, stops.filter { selected.id in it.eventIds }, passage,
                        favorite = selected.id in favorites, onFavorite = { onFavorite(selected.id) },
                        onBack = ::back, onStart = { onBegin(selected.id); validating = true },
                        onStop = { stopId = it.id })
                }
            } else {
                Header(balance, onBalance = { tab = 3 }, onProfile = { profile = true })
                screenState.SaveableStateProvider(tab) {
                    when (tab) {
                        0 -> HomeScreen(events, favorites, onFavorite, openEvent, ::explore)
                        1 -> ExploreScreen(events, stops, favorites, onFavorite, openEvent, { stopId = it.id },
                            query, { query = it }, category, { category = it }, day, { day = it },
                            mapMode, { mapMode = it }, focusId, { focusId = null })
                        2 -> OutingsScreen(catalog, passages, favorites, openEvent, onExplore = { explore(false) })
                        else -> WalletScreen(passages, onExplore = { explore(true) }, onReset = { resetDialog = true })
                    }
                }
            }
        }
    }
    LaunchedEffect(selectedId) {
        if (selectedId == null) screenState.removeState("detail")
    }
    if (profile) AlertDialog(onDismissRequest = { profile = false },
        icon = { RiveoWordmark(Modifier.width(80.dp), R.drawable.logo_riveo_bleu) },
        title = { Text("Mon profil de démo") },
        text = { Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text("Rouen · $balance points", fontWeight = FontWeight.Bold)
            Text("Retrouvez vos favoris et vos passages dans Mes sorties. Ils sont enregistrés sur ce téléphone.")
            Text("Les événements, les transports et les passages comptés dans chaque zone sont simulés.", color = Muted)
        } },
        confirmButton = { TextButton(onClick = { profile = false; tab = 2 }) { Text("Mes sorties") } },
        dismissButton = { TextButton(onClick = { profile = false }) { Text("Fermer") } })
    if (selectedStop != null) AlertDialog(onDismissRequest = { stopId = null },
        icon = { Icon(transportIcon(selectedStop.kind), null) }, title = { Text(selectedStop.name) },
        text = { Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Badge(selectedStop.kind.label, transportColor(selectedStop.kind)); Text(selectedStop.detail)
            Text("Horaires et disponibilités de démonstration.", style = MaterialTheme.typography.bodySmall, color = Muted)
        } }, confirmButton = { TextButton(onClick = { stopId = null }) { Text("Compris") } })
    if (nfcEventId != null) AlertDialog(onDismissRequest = onCancelNfc,
        icon = { Icon(Icons.Outlined.Nfc, null, Modifier.size(48.dp), tint = Night) },
        title = { Text(if (!nfcAvailable) "NFC non disponible" else if (!nfcEnabled) "Activez le NFC" else "Approchez votre carte") },
        text = { Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
            Text(when {
                !nfcAvailable -> "Ce téléphone ne possède pas de lecteur NFC. Utilisez un appareil compatible pour cette étape."
                !nfcEnabled -> "Activez le NFC dans les paramètres du téléphone, puis revenez ici."
                else -> "Placez une carte ou un tag NFC au dos du téléphone et maintenez-le quelques instants."
            })
            if (nfcAvailable && nfcEnabled) {
                LinearProgressIndicator(Modifier.fillMaxWidth(), color = Teal)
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
        text = { Text("Le solde, les favoris, les passages et les lectures enregistrés seront remis à zéro sur ce téléphone.") },
        confirmButton = { TextButton(onClick = { onReset(); resetDialog = false }) { Text("Réinitialiser") } },
        dismissButton = { TextButton(onClick = { resetDialog = false }) { Text("Annuler") } })
}

@Composable
private fun Header(balance: Int, onBalance: () -> Unit, onProfile: () -> Unit) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 22.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween) {
        RiveoWordmark()
        Spacer(Modifier.weight(1f))
        Surface(onClick = onBalance, shape = CircleShape, color = Night) {
            Row(Modifier.padding(horizontal = 15.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Icon(Icons.Default.Stars, null, tint = Yellow, modifier = Modifier.size(18.dp))
                Text("$balance pts", color = Chalk, fontWeight = FontWeight.Bold)
            }
        }
        IconButton(onClick = onProfile) { Icon(Icons.Outlined.PersonOutline, "Mon profil") }
    }
}

@Composable
private fun ValidationScreen(event: RiveoEvent, passage: Passage?, onBack: () -> Unit, onQr: () -> Unit, onNfc: () -> Unit, onWallet: () -> Unit) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 22.dp), verticalArrangement = Arrangement.spacedBy(20.dp)) {
        Row(Modifier.fillMaxWidth().padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Retour à la fiche") }
            Text("Mon passage", fontSize = 18.sp, fontWeight = FontWeight.Bold)
        }
        Badge(event.zone, TealTint)
        Text(if (passage?.completed == true) "Bien joué,\nvous faites bouger Rouen." else "Deux gestes,\nun passage récompensé.",
            fontSize = 29.sp, lineHeight = 34.sp, fontWeight = FontWeight.Bold, letterSpacing = (-0.7).sp)
        Text("${event.name}\n${dateLabel(event.startsAt)} · ${timeLabel(event.startsAt)}", color = Muted, fontSize = 14.sp)
        if (passage?.completed == true) Surface(color = Yellow, shape = RoundedCornerShape(28.dp)) {
            Column(Modifier.fillMaxWidth().padding(28.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Icon(Icons.Default.CheckCircle, null, Modifier.size(48.dp))
                Text("+${passage.earnedPoints}", fontSize = 54.sp, fontWeight = FontWeight.Black)
                Text("points ajoutés à votre solde", fontWeight = FontWeight.Medium)
                Text("${passage.basePoints} points × multiplicateur ${passage.multiplier}", fontSize = 12.sp)
            }
        }
        ValidationStep("01", "Confirmer mon passage", "Scannez un QR code dans la zone.", Icons.Outlined.QrCodeScanner,
            passage?.qrValidated == true, "Scanner le QR code", onQr)
        ValidationStep("02", "Valider mon transport", "Approchez votre carte de transport en NFC.", Icons.Outlined.Nfc,
            passage?.nfcValidated == true, "Lire ma carte NFC", onNfc)
        if (passage?.completed != true) {
            val base = passage?.basePoints ?: event.basePoints
            val multiplier = passage?.multiplier ?: event.multiplier
            Badge("$base points × $multiplier = ${base * multiplier} points", Yellow)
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
    Surface(color = if (done) TealTint else Color.White, shape = RoundedCornerShape(22.dp),
        border = BorderStroke(1.dp, if (done) Teal.copy(alpha = .4f) else Outline)) {
        Column(Modifier.fillMaxWidth().padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                IconBubble(if (done) Icons.Default.Check else icon, if (done) Teal.copy(alpha = .2f) else BlueTint.copy(alpha = .3f))
                Column(Modifier.weight(1f)) {
                    Text(title, fontWeight = FontWeight.Bold, fontSize = 16.sp)
                    Text(if (done) "Validé" else description, color = if (done) Night else Muted, fontSize = 12.sp)
                }
                Text(number, color = Muted, fontSize = 12.sp)
            }
            if (!done) OutlinedButton(onClick = onClick, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(12.dp)) { Text(action) }
        }
    }
}

@Composable
private fun WalletScreen(passages: List<Passage>, onExplore: () -> Unit, onReset: () -> Unit) {
    val completed = passages.filter { it.completed }
    val balance = completed.sumOf { it.earnedPoints }
    LazyColumn(contentPadding = PaddingValues(22.dp), verticalArrangement = Arrangement.spacedBy(20.dp)) {
        item { PageTitle("Mes points", "Chaque déplacement fait la différence.") }
        item { Surface(color = Night, shape = RoundedCornerShape(28.dp)) {
            Box {
            BrandWaves(Modifier.align(Alignment.TopEnd).size(width = 112.dp, height = 68.dp))
            Column(Modifier.fillMaxWidth().padding(26.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                RiveoWordmark(Modifier.width(74.dp), R.drawable.logo_riveo_craie)
                Text("VOTRE SOLDE", color = Chalk.copy(alpha = .7f), letterSpacing = 1.5.sp, fontSize = 10.sp)
                Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("$balance", fontSize = 64.sp, fontWeight = FontWeight.Black, color = Yellow)
                    Text("points", color = Chalk, modifier = Modifier.padding(bottom = 13.dp), fontSize = 18.sp)
                }
                Text("${completed.size} passage${if (completed.size > 1) "s" else ""} validé${if (completed.size > 1) "s" else ""}", color = Chalk, fontSize = 13.sp)
            }
            }
        } }
        item { Surface(color = BlueTint.copy(alpha = .25f), shape = RoundedCornerShape(20.dp)) {
            Row(Modifier.padding(18.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Icon(Icons.Outlined.Redeem, null)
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
                IconBubble(Icons.Default.Check, TealTint)
                Column(Modifier.weight(1f)) {
                    Text(passage.eventName, fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                    Text("${passage.zone} · ×${passage.multiplier}", color = Muted, fontSize = 12.sp)
                }
                Text("+${passage.earnedPoints}", fontWeight = FontWeight.Bold)
            }
            HorizontalDivider(Modifier.padding(top = 14.dp), color = TealTint)
        }
        item { TextButton(onClick = onReset, modifier = Modifier.fillMaxWidth().padding(top = 12.dp)) {
            Icon(Icons.Outlined.Refresh, null, Modifier.size(16.dp)); Spacer(Modifier.width(8.dp)); Text("Réinitialiser la démonstration", fontSize = 12.sp)
        } }
    }
}

@Composable
internal fun PageTitle(title: String, subtitle: String) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(title, fontSize = 29.sp, fontWeight = FontWeight.Bold, letterSpacing = (-0.7).sp)
        Text(subtitle, color = Muted, fontSize = 13.sp)
    }
}
@Composable
internal fun EmptyCard(icon: ImageVector, title: String, description: String) {
    Surface(color = TealTint, shape = RoundedCornerShape(22.dp)) {
        Column(Modifier.fillMaxWidth().padding(24.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Icon(icon, null, Modifier.size(32.dp)); Text(title, fontWeight = FontWeight.Bold, fontSize = 18.sp)
            Text(description, color = Muted, fontSize = 13.sp)
        }
    }
}
@Composable
internal fun Badge(text: String, color: Color) {
    Surface(color = color, shape = CircleShape) { Text(text, Modifier.padding(horizontal = 11.dp, vertical = 6.dp), fontSize = 11.sp, fontWeight = FontWeight.SemiBold) }
}
@Composable
internal fun IconBubble(icon: ImageVector, color: Color) {
    Box(Modifier.size(42.dp).background(color, RoundedCornerShape(14.dp)), contentAlignment = Alignment.Center) {
        Icon(icon, null, Modifier.size(22.dp), tint = Night)
    }
}
@Composable
internal fun InfoLine(icon: ImageVector, label: String) {
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, Modifier.size(18.dp), tint = Night); Text(label, fontSize = 14.sp, color = Muted)
    }
}
