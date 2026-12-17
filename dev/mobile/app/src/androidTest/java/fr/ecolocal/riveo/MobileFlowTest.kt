package fr.ecolocal.riveo

import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MobileFlowTest {
    @get:Rule val compose = createAndroidComposeRule<MainActivity>()

    @Test fun navigationAndZoneValidationAreAccessible() {
        compose.onNodeWithText("Catégories").assertIsDisplayed()
        compose.onNodeWithText("Mes points").performClick()
        compose.onNodeWithText("VOTRE SOLDE").assertIsDisplayed()
        compose.onNodeWithText("Explorer").performClick()
        compose.onNodeWithText("Les quais en mouvement").performClick()
        val action = listOf("Valider mon passage", "Reprendre ma validation", "Voir mon passage validé")
            .first { compose.onAllNodesWithText(it).fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithText(action).assertIsDisplayed().performClick()
        compose.onNodeWithText("Confirmer mon passage").performScrollTo().assertIsDisplayed()
        if (compose.onAllNodesWithText("Lire ma carte NFC").fetchSemanticsNodes().isNotEmpty()) {
            compose.onNodeWithText("Lire ma carte NFC").performScrollTo().performClick()
            compose.onNodeWithText("POC : tout tag détectable est accepté.").assertIsDisplayed()
            compose.onNodeWithText("Fermer").performClick()
            compose.onNodeWithText("Lire ma carte NFC").assertIsDisplayed()
        }
    }

    @Test fun categorySurvivesListMapSwitchAndDetail() {
        compose.onNodeWithText("Atelier").performClick()
        compose.onNodeWithText("Pause verte au jardin").assertIsDisplayed()
        compose.onNodeWithText("Carte").performClick()
        compose.onNodeWithText("Les quais en mouvement").assertDoesNotExist()
        compose.onNodeWithText("Pause verte au jardin").performClick()
        compose.onNodeWithText("100 points × 1 = 100 points").performScrollTo().assertIsDisplayed()
        compose.onNodeWithContentDescription("Retour").performClick()
        compose.onNodeWithText("Liste").performClick()
        compose.onNodeWithText("Pause verte au jardin").assertIsDisplayed()
        compose.onNodeWithText("Mes sorties").performClick()
        compose.onNodeWithText("Passées").performClick().assertIsSelected()
    }
}
