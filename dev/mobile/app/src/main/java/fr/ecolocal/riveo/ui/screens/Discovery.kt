package fr.ecolocal.riveo.ui.screens

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import fr.ecolocal.riveo.R
import fr.ecolocal.riveo.domain.*
import fr.ecolocal.riveo.ui.Badge
import fr.ecolocal.riveo.ui.components.AffluenceBus
import fr.ecolocal.riveo.ui.dateLabel
import fr.ecolocal.riveo.ui.theme.*
import fr.ecolocal.riveo.ui.timeLabel

@Composable
internal fun EventImage(event: RiveoEvent, modifier: Modifier) {
    val drawable = when (event.photo) {
        EventPhoto.QUAYS -> R.drawable.photo_quais
        EventPhoto.MARKET -> R.drawable.photo_marche
        EventPhoto.GARDEN -> R.drawable.photo_jardin
        EventPhoto.REUSE -> R.drawable.photo_reemploi
        EventPhoto.BIKES -> R.drawable.photo_prairie
    }
    Image(painterResource(drawable), null, modifier, contentScale = ContentScale.Crop)
}

@Composable
internal fun FavoriteButton(event: RiveoEvent, saved: Boolean, onClick: () -> Unit, modifier: Modifier) {
    FilledIconButton(onClick, modifier, colors = IconButtonDefaults.filledIconButtonColors(
        containerColor = Night.copy(alpha = .8f), contentColor = Color.White)) {
        Icon(if (saved) Icons.Outlined.Favorite else Icons.Outlined.FavoriteBorder,
            if (saved) "Retirer des favoris · ${event.name}" else "Ajouter aux favoris · ${event.name}",
            tint = if (saved) Yellow else Color.White)
    }
}

@Composable
internal fun EventSearch(value: String, onChange: (String) -> Unit, modifier: Modifier, onSubmit: () -> Unit) {
    val focus = LocalFocusManager.current
    TextField(value, onChange, modifier, singleLine = true, shape = CircleShape,
        placeholder = { Text("Rechercher un événement…", fontSize = 13.sp, maxLines = 1) },
        textStyle = MaterialTheme.typography.bodyMedium,
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
        keyboardActions = KeyboardActions(onSearch = { focus.clearFocus(); onSubmit() }),
        leadingIcon = { IconButton(onClick = { focus.clearFocus(); onSubmit() }) {
            Icon(Icons.Outlined.Search, "Lancer la recherche")
        } },
        trailingIcon = if (value.isEmpty()) null else { {
            IconButton(onClick = { onChange("") }) { Icon(Icons.Outlined.Close, "Effacer la recherche") }
        } },
        colors = TextFieldDefaults.colors(focusedContainerColor = Color.White, unfocusedContainerColor = Color.White,
            focusedIndicatorColor = Color.Transparent, unfocusedIndicatorColor = Color.Transparent))
}

@Composable
internal fun HomeScreen(
    events: List<RiveoEvent>, favorites: Set<String>, onFavorite: (String) -> Unit,
    onEvent: (RiveoEvent) -> Unit, explore: (Boolean, String, String) -> Unit,
) {
    var search by rememberSaveable { mutableStateOf("") }
    val categories = events.map { it.category }.distinct()
    val results = events.filter { it.matchesSearch(search) }
    LazyColumn(contentPadding = PaddingValues(bottom = 20.dp)) {
        item {
            Box(Modifier.fillMaxWidth().clipToBounds()) {
                Box(Modifier.align(Alignment.TopEnd).offset(45.dp, (-48).dp).size(145.dp).background(Teal, CircleShape))
                Box(Modifier.align(Alignment.TopEnd).offset(15.dp, (-44).dp).size(115.dp).background(Yellow, CircleShape))
                Column {
                    Text(buildAnnotatedString {
                        append("Découvrez,\npartagez,\n")
                        withStyle(SpanStyle(color = BrandBlue)) { append("vivez local.") }
                    }, Modifier.padding(start = 22.dp, top = 6.dp), fontSize = 30.sp, lineHeight = 32.sp,
                        fontWeight = FontWeight.Bold, letterSpacing = (-1).sp)
                    Text("Des événements près de chez vous,\nune ville plus durable.",
                        Modifier.padding(start = 22.dp, top = 8.dp), fontSize = 14.sp, lineHeight = 19.sp)
                    Box(Modifier.fillMaxWidth().height(150.dp)) {
                        Image(painterResource(R.drawable.photo_rouen), null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
                        Box(Modifier.fillMaxSize().background(Brush.verticalGradient(
                            0f to Chalk, .35f to Color.Transparent, 1f to Night.copy(alpha = .28f))))
                        EventSearch(search, { search = it }, Modifier.align(Alignment.BottomCenter)
                            .padding(horizontal = 20.dp, vertical = 16.dp).fillMaxWidth()) { explore(false, "", search) }
                    }
                }
            }
        }
        item {
            Row(Modifier.fillMaxWidth().padding(horizontal = 20.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("Catégories", fontWeight = FontWeight.Bold, fontSize = 18.sp, modifier = Modifier.weight(1f))
                TextButton(onClick = { explore(false, "", "") }) { Text("Voir tout") }
            }
            Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp)) {
                categories.forEach { category ->
                    val (icon, color) = when (category) {
                        "Rencontre" -> Icons.Outlined.Groups to Orange.copy(alpha = .30f)
                        "Marché" -> Icons.Outlined.Storefront to BrandBlue.copy(alpha = .20f)
                        "Atelier" -> Icons.Outlined.Eco to Teal.copy(alpha = .26f)
                        else -> Icons.Outlined.Explore to Yellow.copy(alpha = .75f)
                    }
                    Column(Modifier.weight(1f).clip(RoundedCornerShape(14.dp)).clickable { explore(false, category, "") },
                        horizontalAlignment = Alignment.CenterHorizontally) {
                        Box(Modifier.size(48.dp).background(color, CircleShape), contentAlignment = Alignment.Center) {
                            Icon(icon, null)
                        }
                        Text(category, Modifier.padding(top = 5.dp), fontSize = 11.sp, fontWeight = FontWeight.Medium)
                    }
                }
            }
        }
        item {
            Row(Modifier.fillMaxWidth().padding(start = 20.dp, end = 12.dp, top = 2.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("À découvrir autour de vous", Modifier.weight(1f), fontSize = 16.sp, fontWeight = FontWeight.Bold)
                TextButton(onClick = { explore(true, "", search) }) {
                    Icon(Icons.Outlined.Map, null, Modifier.size(18.dp))
                    Text(" Carte", fontSize = 12.sp)
                }
            }
            EventCarousel(results, favorites, onFavorite, onEvent)
        }
    }
}

@Composable
internal fun EventCarousel(events: List<RiveoEvent>, favorites: Set<String>, onFavorite: (String) -> Unit,
                           onEvent: (RiveoEvent) -> Unit, compact: Boolean = false) {
    if (events.isEmpty()) Text("Aucun événement pour cette recherche.", Modifier.padding(20.dp), color = Muted)
    else LazyRow(contentPadding = PaddingValues(horizontal = 18.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        items(events, key = { it.id }) { event ->
            EventCard(event, event.id in favorites, { onFavorite(event.id) }, { onEvent(event) },
                Modifier.width(318.dp), compact)
        }
    }
}

@Composable
internal fun EventCard(event: RiveoEvent, favorite: Boolean, onFavorite: () -> Unit, onClick: () -> Unit,
                       modifier: Modifier, compact: Boolean = false) {
    Surface(onClick = onClick, modifier = modifier, shape = RoundedCornerShape(22.dp),
        color = Color.White, border = BorderStroke(1.dp, Outline)) {
        Column {
            if (!compact) Box {
                EventImage(event, Modifier.fillMaxWidth().height(78.dp))
                FavoriteButton(event, favorite, onFavorite, Modifier.align(Alignment.TopEnd).padding(5.dp))
                Box(Modifier.align(Alignment.BottomStart).padding(10.dp)) { Badge(event.category, Chalk) }
            }
            Row(Modifier.fillMaxWidth().padding(start = 14.dp, end = 8.dp, top = 10.dp, bottom = 10.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text("${dateLabel(event.startsAt)} · ${timeLabel(event.startsAt)}", color = BrandBlue,
                        fontSize = 12.sp, fontWeight = FontWeight.Bold, lineHeight = 16.sp)
                    Text(event.name, fontSize = 16.sp, lineHeight = 19.sp, fontWeight = FontWeight.Bold,
                        maxLines = 2, overflow = TextOverflow.Ellipsis)
                    Text(event.place, fontSize = 12.sp, color = Muted, lineHeight = 16.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Text("${event.passageCount} passages · ${event.basePoints * event.multiplier} pts", fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold, lineHeight = 16.sp)
                }
                AffluenceBus(event.passageCount, compact = true)
            }
        }
    }
}
