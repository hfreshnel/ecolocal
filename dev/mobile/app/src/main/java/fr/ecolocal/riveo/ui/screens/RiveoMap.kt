package fr.ecolocal.riveo.ui.screens

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.drawable.BitmapDrawable
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import fr.ecolocal.riveo.domain.*
import fr.ecolocal.riveo.ui.theme.*
import androidx.compose.ui.graphics.toArgb
import fr.ecolocal.riveo.R
import org.osmdroid.config.Configuration
import org.osmdroid.tileprovider.tilesource.TileSourceFactory
import org.osmdroid.util.GeoPoint
import org.osmdroid.views.MapView
import org.osmdroid.views.CustomZoomButtonsController
import org.osmdroid.views.overlay.Marker
import org.osmdroid.views.overlay.Polygon
import java.io.File

@Composable
fun RiveoMap(
    events: List<RiveoEvent>, stops: List<TransportStop>,
    focus: RiveoEvent?, recenter: Int, modifier: Modifier = Modifier,
    onEvent: (RiveoEvent) -> Unit, onStop: (TransportStop) -> Unit,
) {
    val context = LocalContext.current
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    val eventCallback by rememberUpdatedState(onEvent)
    val stopCallback by rememberUpdatedState(onStop)
    val map = remember {
        Configuration.getInstance().apply {
            userAgentValue = "Riveo-POC/0.1 (fr.ecolocal.riveo)"
            osmdroidBasePath = File(context.cacheDir, "osm")
            osmdroidTileCache = File(context.cacheDir, "osm/tiles")
        }
        MapView(context).apply {
            setTileSource(TileSourceFactory.MAPNIK)
            setMultiTouchControls(true)
            zoomController.setVisibility(CustomZoomButtonsController.Visibility.NEVER)
            minZoomLevel = 11.0
            maxZoomLevel = 19.0
            controller.setZoom(14.1)
            controller.setCenter(GeoPoint(49.4354, 1.0890))
        }
    }
    DisposableEffect(map, lifecycle) {
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_RESUME -> map.onResume()
                Lifecycle.Event.ON_PAUSE -> map.onPause()
                else -> Unit
            }
        }
        lifecycle.addObserver(observer)
        map.onResume()
        onDispose { lifecycle.removeObserver(observer); map.onPause(); map.onDetach() }
    }
    LaunchedEffect(events, stops, focus) {
        map.overlays.clear()
        focus?.let { event ->
            map.overlays.add(Polygon(map).apply {
                points = Polygon.pointsAsCircle(GeoPoint(event.latitude, event.longitude), event.radiusMeters)
                fillPaint.color = BrandBlue.copy(alpha = .13f).toArgb()
                outlinePaint.color = BrandBlue.toArgb()
                outlinePaint.strokeWidth = 3f
            })
        }
        stops.forEach { stop ->
            map.overlays.add(Marker(map).apply {
                position = GeoPoint(stop.latitude, stop.longitude)
                val (label, color) = when (stop.kind) {
                    TransportKind.BUS -> "B" to BrandBlue.toArgb()
                    TransportKind.METRO -> "M" to Teal.toArgb()
                    TransportKind.BIKE -> "V" to Yellow.toArgb()
                }
                icon = markerIcon(context.resources, label, color, false)
                setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_CENTER)
                title = stop.name
                setOnMarkerClickListener { _, _ -> stopCallback(stop); true }
            })
        }
        events.forEach { event ->
            map.overlays.add(Marker(map).apply {
                position = GeoPoint(event.latitude, event.longitude)
                icon = markerIcon(context.resources, "E", Orange.toArgb(), event.id == focus?.id)
                setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_CENTER)
                title = event.name
                setOnMarkerClickListener { _, _ -> eventCallback(event); true }
            })
        }
        map.invalidate()
    }
    LaunchedEffect(focus?.id) {
        focus?.let { map.controller.animateTo(GeoPoint(it.latitude, it.longitude)); map.controller.setZoom(15.3) }
    }
    LaunchedEffect(recenter) {
        if (recenter > 0 && focus == null) {
            map.controller.animateTo(GeoPoint(49.4354, 1.0890))
            map.controller.setZoom(14.1)
        }
    }
    AndroidView(factory = { map }, modifier = modifier.clipToBounds())
}

private fun markerIcon(resources: android.content.res.Resources, text: String, color: Int, selected: Boolean): BitmapDrawable {
    val size = (if (selected) 46 else if (text == "E") 38 else 29) * resources.displayMetrics.density
    val bitmap = Bitmap.createBitmap(size.toInt(), size.toInt(), Bitmap.Config.ARGB_8888)
    val canvas = Canvas(bitmap)
    val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    paint.color = 0x22000000
    canvas.drawCircle(size / 2, size / 2 + 2, size * 0.46f, paint)
    paint.color = 0xFFFFFFFF.toInt()
    canvas.drawCircle(size / 2, size / 2, size * 0.44f, paint)
    paint.color = color
    canvas.drawCircle(size / 2, size / 2, size * 0.37f, paint)
    paint.color = if (color == BrandBlue.toArgb()) android.graphics.Color.WHITE else Night.toArgb()
    paint.textSize = size * 0.38f
    paint.typeface = Typeface.create(resources.getFont(R.font.montserrat), Typeface.BOLD)
    paint.textAlign = Paint.Align.CENTER
    canvas.drawText(text, size / 2, size / 2 - (paint.ascent() + paint.descent()) / 2, paint)
    return BitmapDrawable(resources, bitmap)
}
