package com.hallucinationradar.pico.api

import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST
import retrofit2.http.Query
import java.util.concurrent.TimeUnit

interface RadarApi {
    @GET("healthz")
    suspend fun health(): HealthResponse

    @GET("v1/reports")
    suspend fun searchReports(
        @Header("Authorization") authorization: String,
        @Query("q") query: String,
        @Query("limit") limit: Int = 10,
    ): ReportPage

    @POST("v1/consent/preview")
    suspend fun previewConsent(
        @Header("Authorization") authorization: String,
        @Body request: ConsentRequest,
    ): ConsentPreview

    @POST("v1/reports")
    suspend fun submitReport(
        @Header("Authorization") authorization: String,
        @Body request: SubmitRequest,
    ): SubmitResponse
}

object RadarApiFactory {
    private val client = OkHttpClient.Builder()
        .connectTimeout(4, TimeUnit.SECONDS)
        .readTimeout(8, TimeUnit.SECONDS)
        .callTimeout(12, TimeUnit.SECONDS)
        .build()

    fun create(baseUrl: String): RadarApi {
        val normalized = baseUrl.trim().let { if (it.endsWith("/")) it else "$it/" }
        val parsed = java.net.URL(normalized)
        require(parsed.protocol == "https" || parsed.host in setOf("localhost", "127.0.0.1", "10.0.2.2")) {
            "Use HTTPS for the backend URL (HTTP is allowed only for local development)."
        }
        return Retrofit.Builder()
            .baseUrl(normalized)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(RadarApi::class.java)
    }
}
