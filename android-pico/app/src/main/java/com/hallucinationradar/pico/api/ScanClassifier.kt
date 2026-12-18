package com.hallucinationradar.pico.api

object ScanClassifier {
    fun fromReports(query: String, reports: List<Report>): ScanResult {
        val exact = reports.firstOrNull { it.claim.trim().equals(query.trim(), ignoreCase = true) }
        val confirmed = exact?.takeIf {
            it.humanVerified && it.aiVerdict == "CONFIRMED_HALLUCINATION"
        }
        if (confirmed != null) {
            return ScanResult(
                title = "Detected Hallucination",
                confidence = confirmed.aiConfidence,
                confidenceLabel = "Submitter AI estimate (not proof)",
                suggestedFix = confirmed.correctFact ?: "Review the verified report and its linked evidence.",
                detail = "This exact claim has a report verified by a human moderator.",
            )
        }
        val verifiedInformation = exact?.takeIf {
            it.humanVerified && it.aiVerdict == "VERIFIED_INFORMATION"
        }
        if (verifiedInformation != null) {
            return ScanResult(
                title = "Verified Information",
                confidence = verifiedInformation.aiConfidence,
                confidenceLabel = "Submitter AI estimate (not proof)",
                suggestedFix = verifiedInformation.correctFact ?: "No correction was suggested in the report.",
                detail = "This exact claim was reviewed by a human moderator as verified information.",
            )
        }
        return ScanResult(
            title = if (reports.isEmpty()) "Insufficient Evidence" else "Needs Human Review",
            confidence = null,
            confidenceLabel = "No verified confidence score",
            suggestedFix = reports.firstNotNullOfOrNull { it.correctFact }
                ?: "Compare the claim with the official documentation before changing code.",
            detail = when {
                reports.isEmpty() -> "No visible community report matched. No match does not prove a claim is correct."
                exact == null -> "${reports.size} related report(s) found, but none exactly verifies this claim."
                else -> "A matching report exists, but it has not been verified by a human moderator."
            },
        )
    }
}
