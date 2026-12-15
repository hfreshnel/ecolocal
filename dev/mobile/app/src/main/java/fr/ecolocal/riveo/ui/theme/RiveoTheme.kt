package fr.ecolocal.riveo.ui.theme

import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.ExperimentalTextApi
import fr.ecolocal.riveo.R

val Forest = Color(0xFF12372A)
val Vegetal = Color(0xFF4CAF7A)
val Citron = Color(0xFFDBF36A)
val Coral = Color(0xFFFF7A6B)
val Lavender = Color(0xFFC9B6FF)
val Sky = Color(0xFF8ED1FC)
val Ivory = Color(0xFFFAF8F2)
val Muted = Color(0xFF61736B)
val Mint = Color(0xFFE9F3EC)

@OptIn(ExperimentalTextApi::class)
@Composable
fun RiveoTheme(content: @Composable () -> Unit) {
    val inter = FontFamily(
        Font(R.font.inter, FontWeight.Normal, variationSettings = FontVariation.Settings(FontVariation.weight(400))),
        Font(R.font.inter, FontWeight.Medium, variationSettings = FontVariation.Settings(FontVariation.weight(500))),
        Font(R.font.inter, FontWeight.SemiBold, variationSettings = FontVariation.Settings(FontVariation.weight(600))),
        Font(R.font.inter, FontWeight.Bold, variationSettings = FontVariation.Settings(FontVariation.weight(700))),
        Font(R.font.inter, FontWeight.Black, variationSettings = FontVariation.Settings(FontVariation.weight(900))),
    )
    val base = Typography()
    MaterialTheme(
        typography = Typography(
            displayLarge = base.displayLarge.copy(fontFamily = inter),
            displayMedium = base.displayMedium.copy(fontFamily = inter),
            displaySmall = base.displaySmall.copy(fontFamily = inter),
            headlineLarge = base.headlineLarge.copy(fontFamily = inter),
            headlineMedium = base.headlineMedium.copy(fontFamily = inter),
            headlineSmall = base.headlineSmall.copy(fontFamily = inter),
            titleLarge = base.titleLarge.copy(fontFamily = inter),
            titleMedium = base.titleMedium.copy(fontFamily = inter),
            titleSmall = base.titleSmall.copy(fontFamily = inter),
            bodyLarge = base.bodyLarge.copy(fontFamily = inter),
            bodyMedium = base.bodyMedium.copy(fontFamily = inter),
            bodySmall = base.bodySmall.copy(fontFamily = inter),
            labelLarge = base.labelLarge.copy(fontFamily = inter),
            labelMedium = base.labelMedium.copy(fontFamily = inter),
            labelSmall = base.labelSmall.copy(fontFamily = inter),
        ),
        colorScheme = lightColorScheme(
            primary = Forest, onPrimary = Ivory, secondary = Vegetal,
            tertiary = Coral, background = Ivory, surface = Ivory,
            onBackground = Forest, onSurface = Forest,
            surfaceVariant = Mint, onSurfaceVariant = Muted,
            primaryContainer = Citron, onPrimaryContainer = Forest,
        ),
        shapes = Shapes(
            small = androidx.compose.foundation.shape.RoundedCornerShape(12),
            medium = androidx.compose.foundation.shape.RoundedCornerShape(20),
            large = androidx.compose.foundation.shape.RoundedCornerShape(28),
        ),
        content = content,
    )
}
