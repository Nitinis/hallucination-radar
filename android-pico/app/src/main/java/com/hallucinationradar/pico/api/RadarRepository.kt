package com.hallucinationradar.pico.api

import com.hallucinationradar.pico.redaction.SecretRedactor
import java.io.IOException

class RadarRepository(
    private val api: RadarApi,
    private val apiKey: String,
) {
    suspend fun scan(query: String): ScanResult {
        val page = try {
            api.health()
            api.searchReports("Bearer $apiKey", query.take(200), limit = 10)
        } catch (error: IOException) {
            return mockScan(query)
        }
        return ScanClassifier.fromReports(query, page.items)
    }

    suspend fun preview(draft: ReportDraft): PreparedReport {
        val preview = try {
            api.health()
            api.previewConsent("Bearer $apiKey", ConsentRequest(draft))
        } catch (error: IOException) {
            val local = SecretRedactor.redact(draft)
            return PreparedReport(local.draft, "local-demo", local.redactionCount, isDemo = true)
        }
        return PreparedReport(preview.payload, preview.consentToken, preview.redactions.total, isDemo = false)
    }

    suspend fun submit(prepared: PreparedReport): String {
        if (prepared.isDemo) return "Saved in local demo mode only; nothing was sent to the backend."
        val result = api.submitReport(
            "Bearer $apiKey",
            SubmitRequest(prepared.consentToken, prepared.payload),
        )
        return if (result.duplicate) {
            "This report already exists in your visible community reports."
        } else {
            "Report submitted for moderator review."
        }
    }

    private fun mockScan(query: String): ScanResult {
        val text = query.lowercase()
        val knownMistake = when {
            "usestate" in text && "react-dom" in text -> "Import useState from the react package, not react-dom."
            "defaultdict" in text && "builtins" in text ->
                "Import defaultdict from collections; it is not in Python builtins."
            else -> null
        }
        return if (knownMistake == null) {
            ScanResult(
                title = "Insufficient Evidence",
                confidence = null,
                confidenceLabel = "Demo confidence unavailable",
                suggestedFix = "Try one of the offline demo examples or connect the FastAPI backend.",
                detail = "No seeded local demo matched. This is not a real verification.",
                demo = true,
            )
        } else {
            ScanResult(
                title = "Detected Hallucination",
                confidence = 0.96,
                confidenceLabel = "Local demo estimate",
                suggestedFix = knownMistake,
                detail = "Matched a seeded example. This offline demo is not a model or moderator review.",
                demo = true,
            )
        }
    }
}

data class PreparedReport(
    val payload: ReportDraft,
    val consentToken: String,
    val redactionCount: Int,
    val isDemo: Boolean,
)
