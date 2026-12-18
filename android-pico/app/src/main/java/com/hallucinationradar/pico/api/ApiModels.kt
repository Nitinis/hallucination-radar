package com.hallucinationradar.pico.api

import com.google.gson.annotations.SerializedName

data class HealthResponse(val status: String)

data class ReportPage(
    val items: List<Report> = emptyList(),
    val total: Int = 0,
)

data class Report(
    val id: String,
    @SerializedName("moderation_status") val moderationStatus: String,
    @SerializedName("human_verified") val humanVerified: Boolean,
    @SerializedName("ai_verdict") val aiVerdict: String,
    @SerializedName("ai_confidence") val aiConfidence: Double?,
    val claim: String,
    @SerializedName("wrong_fact") val wrongFact: String?,
    @SerializedName("correct_fact") val correctFact: String?,
    val summary: String,
)

data class ReportDraft(
    val claim: String,
    @SerializedName("wrong_fact") val wrongFact: String?,
    @SerializedName("correct_fact") val correctFact: String?,
    val summary: String,
    val visibility: String = "private",
    @SerializedName("ai_verdict") val aiVerdict: String = "POTENTIAL_HALLUCINATION",
    @SerializedName("ai_confidence") val aiConfidence: Double? = null,
    val evidence: List<String> = emptyList(),
)

data class ConsentRequest(val draft: ReportDraft)

data class ConsentPreview(
    val payload: ReportDraft,
    @SerializedName("consent_token") val consentToken: String,
    val redactions: RedactionSummary = RedactionSummary(),
)

data class RedactionSummary(val total: Int = 0)

data class SubmitRequest(
    @SerializedName("consent_token") val consentToken: String,
    val payload: ReportDraft,
)

data class SubmitResponse(val duplicate: Boolean, val report: Report)

data class ScanResult(
    val title: String,
    val confidence: Double?,
    val confidenceLabel: String,
    val suggestedFix: String,
    val detail: String,
    val demo: Boolean = false,
)
