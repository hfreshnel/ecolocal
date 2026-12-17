package fr.ecolocal.riveo

import android.content.Intent
import android.nfc.NfcAdapter
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.*
import androidx.core.view.WindowCompat
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import fr.ecolocal.riveo.data.mock.MockRiveoRepository
import fr.ecolocal.riveo.platform.QrCaptureActivity
import fr.ecolocal.riveo.ui.RiveoApp
import fr.ecolocal.riveo.ui.RiveoViewModel
import fr.ecolocal.riveo.ui.theme.RiveoTheme

class MainActivity : ComponentActivity() {
    private lateinit var model: RiveoViewModel
    private var qrEventId: String? = null
    private var nfcEventId by mutableStateOf<String?>(null)
    private var nfcEnabled by mutableStateOf(false)
    private var message by mutableStateOf<String?>(null)
    private val nfcAdapter: NfcAdapter? by lazy { NfcAdapter.getDefaultAdapter(this) }

    private val qrLauncher = registerForActivityResult(ScanContract()) { result ->
        val eventId = qrEventId
        qrEventId = null
        if (result.contents != null && eventId != null) {
            model.validateQr(eventId)
            message = "Passage dans la zone confirmé"
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        qrEventId = savedInstanceState?.getString("qrEventId")
        model = ViewModelProvider(this, object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T =
                RiveoViewModel(MockRiveoRepository(applicationContext)) as T
        })[RiveoViewModel::class.java]
        WindowCompat.getInsetsController(window, window.decorView).apply {
            isAppearanceLightStatusBars = true
            isAppearanceLightNavigationBars = true
        }
        setContent {
            val passages by model.passages.collectAsStateWithLifecycle()
            val favorites by model.favorites.collectAsStateWithLifecycle()
            RiveoTheme {
                RiveoApp(
                    events = model.events, stops = model.stops, passages = passages,
                    archivedEvents = model.archivedEvents, favorites = favorites, onFavorite = model::toggleFavorite,
                    onBegin = model::begin, onQr = ::scanQr,
                    onNfc = { id -> nfcEventId = id; enableNfcReader() },
                    nfcEventId = nfcEventId, nfcAvailable = nfcAdapter != null,
                    nfcEnabled = nfcEnabled,
                    onCancelNfc = { nfcEventId = null; nfcAdapter?.disableReaderMode(this) },
                    onNfcSettings = { startActivity(Intent(Settings.ACTION_NFC_SETTINGS)) },
                    message = message, onMessageShown = { message = null },
                    onReset = { model.reset(); message = "La démonstration a été réinitialisée" },
                )
            }
        }
    }

    private fun scanQr(eventId: String) {
        qrEventId = eventId
        qrLauncher.launch(ScanOptions().apply {
            setDesiredBarcodeFormats(ScanOptions.QR_CODE)
            setPrompt("Scannez un QR code pour confirmer votre passage")
            setBeepEnabled(false)
            setOrientationLocked(true)
            setCaptureActivity(QrCaptureActivity::class.java)
        })
    }

    private fun enableNfcReader() {
        nfcEnabled = nfcAdapter?.isEnabled == true
        if (!nfcEnabled || nfcEventId == null) return
        nfcAdapter?.enableReaderMode(this, {
            runOnUiThread {
                // Le POC valide la détection : aucun contenu de carte n'est inspecté.
                nfcEventId?.let { id ->
                    model.validateNfc(id)
                    nfcEventId = null
                    nfcAdapter?.disableReaderMode(this)
                    message = "Transport validé"
                }
            }
        }, NfcAdapter.FLAG_READER_NFC_A or NfcAdapter.FLAG_READER_NFC_B or
            NfcAdapter.FLAG_READER_NFC_F or NfcAdapter.FLAG_READER_NFC_V or
            NfcAdapter.FLAG_READER_SKIP_NDEF_CHECK, null)
    }

    override fun onResume() {
        super.onResume()
        enableNfcReader()
    }

    override fun onPause() {
        nfcAdapter?.disableReaderMode(this)
        super.onPause()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putString("qrEventId", qrEventId)
        super.onSaveInstanceState(outState)
    }
}
