package com.hallucinationradar.pico.redaction

import com.hallucinationradar.pico.api.ReportDraft
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class SecretRedactorTest {
    @Test
    fun redactsCredentialPatternsAcrossReportText() {
        val result = SecretRedactor.redact(
            ReportDraft(
                claim = "Authorization: Bearer abcdefghijklmnopqrstuv",
                wrongFact = "api_key=abcdefgh12345678", // gitleaks:allow
                correctFact = null,
                summary = "Use postgresql://reader:password123@db.example.org/radar",
            ),
        )

        assertEquals(3, result.redactionCount)
        assertFalse(result.draft.claim.contains("abcdefghijklmnopqrstuv"))
        assertFalse(result.draft.wrongFact!!.contains("abcdefgh12345678"))
        assertFalse(result.draft.summary.contains("password123"))
    }

    @Test
    fun leavesOrdinaryTechnicalTextAlone() {
        val draft = ReportDraft(
            claim = "React useState belongs to react.",
            wrongFact = null,
            correctFact = null,
            summary = "Reproduced with a clean installation.",
        )

        val result = SecretRedactor.redact(draft)

        assertEquals(0, result.redactionCount)
        assertEquals(draft, result.draft)
    }
}
