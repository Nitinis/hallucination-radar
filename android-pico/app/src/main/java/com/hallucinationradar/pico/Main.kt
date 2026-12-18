package com.hallucinationradar.pico

import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.hallucinationradar.pico.ui.RadarDashboard
import com.pico.spatial.ui.design.PicoTheme
import com.pico.spatial.ui.foundation.dsl.DefaultWindowContainer
import com.pico.spatial.ui.foundation.dsl.SpatialAppScope

fun mainApp(scope: SpatialAppScope) = with(scope) {
    DefaultWindowContainer {
        PicoTheme {
            RadarDashboard(
                modifier = Modifier.windowConstraints(width = 1280.dp, height = 820.dp),
            )
        }
    }
}
