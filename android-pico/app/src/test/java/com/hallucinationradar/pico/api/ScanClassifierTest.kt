package com.hallucinationradar.pico.api

import org.junit.Assert.assertEquals
import org.junit.Test

class ScanClassifierTest {
    @Test
    fun onlyCallsAnExactHumanVerifiedHallucinationDetected() {
        val result = ScanClassifier.fromReports(
            "Claim A",
            listOf(report(claim = "Claim A", humanVerified = true, verdict = "CONFIRMED_HALLUCINATION")),
        )

        assertEquals("Detected Hallucination", result.title)
        assertEquals(0.91, result.confidence!!, 0.001)
        assertEquals("Use the documented API.", result.suggestedFix)
    }

    @Test
    fun aRelatedReportIsNotTreatedAsVerificationOfAnotherClaim() {
        val result = ScanClassifier.fromReports(
            "Claim A",
            listOf(report(claim = "A related claim", humanVerified = true, verdict = "CONFIRMED_HALLUCINATION")),
        )

        assertEquals("Needs Human Review", result.title)
        assertEquals(null, result.confidence)
    }

    @Test
    fun noMatchesRemainInsufficientEvidence() {
        val result = ScanClassifier.fromReports("Claim A", emptyList())

        assertEquals("Insufficient Evidence", result.title)
        assertEquals(null, result.confidence)
    }

    private fun report(
        claim: String,
        humanVerified: Boolean,
        verdict: String,
    ) = Report(
        id = "report-1",
        moderationStatus = if (humanVerified) "VERIFIED" else "PENDING",
        humanVerified = humanVerified,
        aiVerdict = verdict,
        aiConfidence = 0.91,
        claim = claim,
        wrongFact = null,
        correctFact = "Use the documented API.",
        summary = "A test report.",
    )
}
