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

// Palette de la nouvelle charte RIVÉO fournie le 17 décembre 2026.
val BrandBlue = Color(0xFF2B4FFF)
val Orange = Color(0xFFFF5A1F)
val Teal = Color(0xFF00B7A7)
val Yellow = Color(0xFFFFD42A)
val Night = Color(0xFF111A31)
val Chalk = Color(0xFFFAFAF6)
val Muted = Color(0xFF626A7C)
val BlueTint = Color(0xFFEDF0FF)
val TealTint = Color(0xFFE0F4EF)
val Outline = Color(0xFFE1E4EB)

@OptIn(ExperimentalTextApi::class)
@Composable
fun RiveoTheme(content: @Composable () -> Unit) {
    val montserrat = FontFamily(
        Font(R.font.montserrat, FontWeight.Normal, variationSettings = FontVariation.Settings(FontVariation.weight(400))),
        Font(R.font.montserrat, FontWeight.Medium, variationSettings = FontVariation.Settings(FontVariation.weight(500))),
        Font(R.font.montserrat, FontWeight.SemiBold, variationSettings = FontVariation.Settings(FontVariation.weight(600))),
        Font(R.font.montserrat, FontWeight.Bold, variationSettings = FontVariation.Settings(FontVariation.weight(700))),
        Font(R.font.montserrat, FontWeight.Black, variationSettings = FontVariation.Settings(FontVariation.weight(900))),
    )
    val base = Typography()
    MaterialTheme(
        typography = Typography(
            displayLarge = base.displayLarge.copy(fontFamily = montserrat),
            displayMedium = base.displayMedium.copy(fontFamily = montserrat),
            displaySmall = base.displaySmall.copy(fontFamily = montserrat),
            headlineLarge = base.headlineLarge.copy(fontFamily = montserrat),
            headlineMedium = base.headlineMedium.copy(fontFamily = montserrat),
            headlineSmall = base.headlineSmall.copy(fontFamily = montserrat),
            titleLarge = base.titleLarge.copy(fontFamily = montserrat),
            titleMedium = base.titleMedium.copy(fontFamily = montserrat),
            titleSmall = base.titleSmall.copy(fontFamily = montserrat),
            bodyLarge = base.bodyLarge.copy(fontFamily = montserrat),
            bodyMedium = base.bodyMedium.copy(fontFamily = montserrat),
            bodySmall = base.bodySmall.copy(fontFamily = montserrat),
            labelLarge = base.labelLarge.copy(fontFamily = montserrat),
            labelMedium = base.labelMedium.copy(fontFamily = montserrat),
            labelSmall = base.labelSmall.copy(fontFamily = montserrat),
        ),
        colorScheme = lightColorScheme(
            primary = BrandBlue, onPrimary = Color.White, secondary = Orange, onSecondary = Night,
            tertiary = Teal, onTertiary = Night, background = Chalk, surface = Color.White,
            onBackground = Night, onSurface = Night,
            surfaceVariant = BlueTint, onSurfaceVariant = Muted,
            outline = Outline, outlineVariant = Outline,
            primaryContainer = BlueTint, onPrimaryContainer = BrandBlue,
            secondaryContainer = Yellow, onSecondaryContainer = Night,
            tertiaryContainer = TealTint, onTertiaryContainer = Night,
        ),
        shapes = Shapes(
            small = androidx.compose.foundation.shape.RoundedCornerShape(12),
            medium = androidx.compose.foundation.shape.RoundedCornerShape(20),
            large = androidx.compose.foundation.shape.RoundedCornerShape(28),
        ),
        content = { androidx.compose.runtime.CompositionLocalProvider(LocalContentColor provides Night, content = content) },
    )
}
