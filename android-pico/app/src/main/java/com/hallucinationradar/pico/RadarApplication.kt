package com.hallucinationradar.pico

import android.app.Application
import com.pico.spatial.ui.foundation.dsl.launch

class RadarApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        launch(::mainApp)
    }
}
