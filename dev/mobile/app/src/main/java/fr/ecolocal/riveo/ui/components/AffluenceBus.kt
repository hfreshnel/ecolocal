package fr.ecolocal.riveo.ui.components

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import fr.ecolocal.riveo.ui.theme.*
import kotlin.math.min
import fr.ecolocal.riveo.domain.ZoneTraffic
import androidx.compose.ui.graphics.drawscope.scale

private data class AffluenceTier(val count: Int) {
    val position = count.toFloat() / ZoneTraffic.maximum
    val multiplier = ZoneTraffic.multiplier(count)
}

private val tiers = ZoneTraffic.thresholds.map(::AffluenceTier)

/** Le pare-brise sert de jauge des passages dans la zone, sans mesure d'occupation du bus. */
@Composable
fun AffluenceBus(
    passageCount: Int,
    modifier: Modifier = Modifier,
    compact: Boolean = false,
) {
    val target = (passageCount.toFloat() / ZoneTraffic.maximum).coerceIn(0f, 1f)
    val fill by animateFloatAsState(target, tween(650), label = "jauge-affluence-bus")
    val active = tiers.last { passageCount >= it.count }
    val bounds = if (compact) modifier.size(94.dp, 100.dp) else modifier.fillMaxWidth().height(246.dp)
    BoxWithConstraints(bounds.semantics(mergeDescendants = true) {
        contentDescription = "$passageCount passages dans la zone. Multiplicateur atteint : ${active.multiplier}."
    }) {
        val centerX = if (compact) 90.dp else maxWidth * .33f
        val halfWidth = if (compact) 72.dp else min(maxWidth.value * .25f, 72f).dp
        val glassTop = 64.dp
        val glassBottom = 164.dp
        val axisX = centerX + halfWidth + 23.dp
        Canvas(Modifier.fillMaxSize()) {
            scale(if (compact) .4f else 1f, pivot = Offset.Zero) {
                val cx = centerX.toPx()
                val half = halfWidth.toPx()
                val left = cx - half
                val right = cx + half
                val top = 18.dp.toPx()
                val base = 222.dp.toPx()
                val paneTop = glassTop.toPx()
                val paneBottom = glassBottom.toPx()
                // Ombre et pneus derrière la carrosserie.
                for (i in 5 downTo 1) drawOval(Night.copy(alpha = .018f),
                    Offset(left - i, base + 5.dp.toPx() - i), Size(half * 2 + i * 2, 8.dp.toPx() + i * 2))
                listOf(left + 7.dp.toPx(), right - 28.dp.toPx()).forEach { x ->
                    drawRoundRect(Brush.horizontalGradient(listOf(Color(0xFF1B2540), Color(0xFF080F21), Color(0xFF334563))),
                        Offset(x, base - 15.dp.toPx()), Size(21.dp.toPx(), 29.dp.toPx()), CornerRadius(5.dp.toPx()))
                }
                // Rétroviseurs et bras métalliques.
                listOf(left - 13.dp.toPx(), right + 3.dp.toPx()).forEach { x ->
                    drawLine(Color(0xFF64728D), Offset(if (x < cx) x + 7.dp.toPx() else x, 55.dp.toPx()),
                        Offset(if (x < cx) left else right, 47.dp.toPx()), 3.dp.toPx(), StrokeCap.Round)
                    drawRoundRect(Brush.horizontalGradient(listOf(Night, Color(0xFF546DA2), Night)),
                        Offset(x, 54.dp.toPx()), Size(10.dp.toPx(), 25.dp.toPx()), CornerRadius(4.dp.toPx()))
                    drawRoundRect(Color(0xFFA9BDDD), Offset(x + 2.dp.toPx(), 58.dp.toPx()), Size(2.dp.toPx(), 15.dp.toPx()), CornerRadius(1.dp.toPx()))
                }
                // Volume arrondi : flancs sombres, face claire, toit bombé.
                val body = Path().apply { addRoundRect(RoundRect(left, top, right, base, CornerRadius(22.dp.toPx()))) }
                drawPath(body, Brush.horizontalGradient(listOf(Color(0xFF192E9B), BrandBlue, Color(0xFF718BFF), BrandBlue, Color(0xFF182567)), left, right))
                clipPath(body) {
                    drawRect(Brush.verticalGradient(listOf(Color.White.copy(alpha = .28f), Color.Transparent, Night.copy(alpha = .23f)), top, base),
                        Offset(left, top), Size(half * 2, base - top))
                    drawLine(Color.White.copy(alpha = .38f), Offset(left + 4.dp.toPx(), 51.dp.toPx()),
                        Offset(left + 4.dp.toPx(), base - 23.dp.toPx()), 1.4.dp.toPx(), StrokeCap.Round)
                    drawLine(Night.copy(alpha = .3f), Offset(right - 4.dp.toPx(), 51.dp.toPx()),
                        Offset(right - 4.dp.toPx(), base - 23.dp.toPx()), 1.4.dp.toPx(), StrokeCap.Round)
                    // Afficheur de destination.
                    drawRoundRect(Brush.verticalGradient(listOf(Color(0xFF263858), Color(0xFF0B1224))),
                        Offset(left + 11.dp.toPx(), 28.dp.toPx()), Size(half * 2 - 22.dp.toPx(), 25.dp.toPx()), CornerRadius(8.dp.toPx()))
                    drawRoundRect(Color.White.copy(alpha = .22f), Offset(left + 15.dp.toPx(), 30.dp.toPx()),
                        Size(half * 2 - 30.dp.toPx(), 1.dp.toPx()), CornerRadius(1.dp.toPx()))
                    // Pare-brise en verre teinté, encadré par son joint.
                    val paneLeft = left + 10.dp.toPx()
                    val paneRight = right - 10.dp.toPx()
                    val pane = Path().apply { addRoundRect(RoundRect(paneLeft, paneTop, paneRight, paneBottom, CornerRadius(12.dp.toPx()))) }
                    drawPath(pane, Brush.verticalGradient(listOf(Color(0xFF537D8E), Color(0xFF233B54), Color(0xFF101E37)), paneTop, paneBottom))
                    clipPath(pane) {
                        // Éclairage progressif : le niveau monte avec les passages dans la zone.
                        val levelY = paneBottom - (paneBottom - paneTop) * fill
                        if (fill > 0f) {
                            drawRect(Brush.verticalGradient(listOf(Color(0xFF75DDD0), Teal, Color(0xFF067F89)), levelY, paneBottom),
                                Offset(paneLeft, levelY), Size(paneRight - paneLeft, paneBottom - levelY))
                            drawLine(Yellow.copy(alpha = .85f), Offset(paneLeft, levelY), Offset(paneRight, levelY), 2.dp.toPx())
                        }
                        // Reflets obliques sur la vitre, toujours visibles au-dessus de la jauge.
                        val reflection = Path().apply {
                            moveTo(paneLeft + 5.dp.toPx(), paneTop)
                            lineTo(paneLeft + 29.dp.toPx(), paneTop)
                            lineTo(paneLeft + 3.dp.toPx(), paneBottom)
                            lineTo(paneLeft - 7.dp.toPx(), paneBottom)
                            close()
                        }
                        drawPath(reflection, Brush.horizontalGradient(listOf(Color.White.copy(alpha = .2f), Color.White.copy(alpha = .015f))))
                        drawLine(Color.White.copy(alpha = .32f), Offset(paneRight - 4.dp.toPx(), paneTop + 12.dp.toPx()),
                            Offset(paneRight - 4.dp.toPx(), paneBottom - 12.dp.toPx()), 1.dp.toPx(), StrokeCap.Round)
                        // Traits gravés pour relier visuellement le pare-brise à l'échelle.
                        tiers.forEach { tier ->
                            val y = paneBottom - (paneBottom - paneTop) * tier.position
                            drawLine(Chalk.copy(alpha = .45f), Offset(paneRight - 8.dp.toPx(), y), Offset(paneRight, y), 1.dp.toPx())
                        }
                    }
                    drawPath(pane, Night.copy(alpha = .8f), style = Stroke(2.dp.toPx()))
                    // Essuie-glaces, bande corail et calandre de la face avant.
                    drawLine(Night, Offset(cx - 29.dp.toPx(), paneBottom - 5.dp.toPx()), Offset(cx - 4.dp.toPx(), paneBottom - 12.dp.toPx()), 2.dp.toPx(), StrokeCap.Round)
                    drawLine(Night, Offset(cx + 2.dp.toPx(), paneBottom - 5.dp.toPx()), Offset(cx + 27.dp.toPx(), paneBottom - 12.dp.toPx()), 2.dp.toPx(), StrokeCap.Round)
                    drawRoundRect(Orange, Offset(cx - 19.dp.toPx(), 177.dp.toPx()), Size(38.dp.toPx(), 3.dp.toPx()), CornerRadius(2.dp.toPx()))
                    listOf(left + 12.dp.toPx(), right - 34.dp.toPx()).forEach { x ->
                        drawRoundRect(Night.copy(alpha = .45f), Offset(x - 1.dp.toPx(), 192.dp.toPx()), Size(24.dp.toPx(), 10.dp.toPx()), CornerRadius(5.dp.toPx()))
                        drawRoundRect(Brush.verticalGradient(listOf(Color.White, Color(0xFFFFF1B0))), Offset(x, 193.dp.toPx()), Size(22.dp.toPx(), 7.dp.toPx()), CornerRadius(4.dp.toPx()))
                    }
                    for (i in 0..2) drawLine(Night.copy(alpha = .55f), Offset(cx - 13.dp.toPx(), (195 + i * 3).dp.toPx()),
                        Offset(cx + 13.dp.toPx(), (195 + i * 3).dp.toPx()), 1.dp.toPx(), StrokeCap.Round)
                    drawRoundRect(Brush.verticalGradient(listOf(Color(0xFF7895C9), Night)), Offset(left + 5.dp.toPx(), 212.dp.toPx()),
                        Size(half * 2 - 10.dp.toPx(), 11.dp.toPx()), CornerRadius(5.dp.toPx()))
                }
                drawPath(body, Night.copy(alpha = .35f), style = Stroke(1.dp.toPx()))
                // Paliers et repère du niveau à côté du véhicule.
                val axis = axisX.toPx()
                drawLine(Night.copy(alpha = .14f), Offset(axis, paneBottom), Offset(axis, paneTop), 1.dp.toPx())
                tiers.forEach { tier ->
                    val y = paneBottom - (paneBottom - paneTop) * tier.position
                    drawLine(Night.copy(alpha = if (tier.position <= target) .7f else .25f),
                        Offset(axis - 4.dp.toPx(), y), Offset(axis + 3.dp.toPx(), y), 1.dp.toPx(), StrokeCap.Round)
                }
                val y = paneBottom - (paneBottom - paneTop) * fill
                drawPath(Path().apply {
                    moveTo(axis - 6.dp.toPx(), y)
                    lineTo(axis - 13.dp.toPx(), y - 4.dp.toPx())
                    lineTo(axis - 13.dp.toPx(), y + 4.dp.toPx())
                    close()
                }, Orange)
            }
        }
        if (compact) {
            Box(Modifier.offset(10.dp, 34.dp).size(52.dp, 22.dp), contentAlignment = Alignment.Center) {
                Text("×${active.multiplier}", color = Night, fontSize = 13.sp, lineHeight = 16.sp,
                    fontWeight = FontWeight.Bold, modifier = Modifier.background(Yellow, CircleShape).padding(horizontal = 5.dp))
            }
            tiers.forEach { tier ->
                val y = (glassBottom - (glassBottom - glassTop) * tier.position) * .4f
                Text("×${tier.multiplier}", Modifier.offset(78.dp, y - 5.dp), fontSize = 8.sp, lineHeight = 10.sp,
                    color = if (tier == active) BrandBlue else Muted, fontWeight = FontWeight.Bold)
            }
            return@BoxWithConstraints
        }
        Box(Modifier.offset(x = centerX - halfWidth + 11.dp, y = 28.dp).width(halfWidth * 2 - 22.dp).height(25.dp), contentAlignment = Alignment.Center) {
            Text("RIVÉO", fontSize = 10.sp, letterSpacing = 1.sp, fontWeight = FontWeight.Black, color = Yellow)
        }
        Column(Modifier.offset(x = centerX - halfWidth + 19.dp, y = 88.dp).width(halfWidth * 2 - 38.dp)
            .background(Night.copy(alpha = .55f), RoundedCornerShape(12.dp)).padding(vertical = 3.dp),
            horizontalAlignment = Alignment.CenterHorizontally) {
            Text("%,d".format(java.util.Locale.FRANCE, passageCount), fontSize = 27.sp, fontWeight = FontWeight.Black, color = Chalk)
            Text("passages", fontSize = 10.sp, fontWeight = FontWeight.Medium, color = Chalk)
        }
        Box(Modifier.offset(x = centerX - halfWidth, y = 181.dp).width(halfWidth * 2).height(11.dp), contentAlignment = Alignment.Center) {
            Text("DANS LA ZONE", fontSize = 7.sp, lineHeight = 9.sp, letterSpacing = .7.sp, color = Night, fontWeight = FontWeight.Bold)
        }
        tiers.forEach { tier ->
            val y = glassBottom - (glassBottom - glassTop) * tier.position
            Row(Modifier.offset(x = axisX + 8.dp, y = y - 12.dp).height(24.dp), verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                Text("×${tier.multiplier}", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Night,
                    modifier = Modifier.background(if (tier == active) Yellow else Color.Transparent, CircleShape).padding(horizontal = 6.dp, vertical = 3.dp))
                Text("${tier.count}", fontSize = 10.sp, color = Muted)
            }
        }
    }
}
