package fr.ecolocal.riveo.ui.components

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.width
import androidx.compose.ui.res.painterResource
import fr.ecolocal.riveo.R
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.unit.dp
import fr.ecolocal.riveo.ui.theme.*

@Composable
fun RiveoWordmark(modifier: Modifier = Modifier, logo: Int = R.drawable.logo_riveo_nuit) {
    Image(painterResource(logo), "RIVÉO", modifier.width(98.dp))
}

/** Courbes colorées évoquant les deux rives, d'après la charte fournie. */
@Composable
fun BrandWaves(modifier: Modifier = Modifier) {
    Canvas(modifier) {
        val w = size.width
        val h = size.height
        drawPath(Path().apply {
            moveTo(w * .25f, h); cubicTo(w * .25f, h * .1f, w * .55f, -h * .3f, w, h * .05f)
            lineTo(w, h); close()
        }, BrandBlue)
        drawPath(Path().apply {
            moveTo(0f, h); cubicTo(w * .25f, h * .35f, w * .70f, h * .35f, w, h * .65f)
            lineTo(w, h); close()
        }, Orange)
        drawPath(Path().apply {
            moveTo(w * .35f, h); cubicTo(w * .48f, h * .4f, w * .8f, h * .35f, w, h * .25f)
            lineTo(w, h); close()
        }, Teal)
        drawPath(Path().apply {
            moveTo(w * .72f, h); cubicTo(w * .7f, h * .65f, w * .85f, h * .45f, w, h * .55f)
            lineTo(w, h); close()
        }, Yellow)
    }
}
