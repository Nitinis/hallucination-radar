package com.hallucinationradar.pico.redaction

import com.hallucinationradar.pico.api.ReportDraft

data class RedactedDraft(val draft: ReportDraft, val redactionCount: Int)

object SecretRedactor {
    private val patterns = listOf(
        Regex("-----BEGIN [A-Z ]*PRIVATE KEY-----[\\s\\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
        Regex("(?i)\\bBearer\\s+[A-Za-z0-9._~+/=-]{12,}"),
        Regex("(?i)\\b(?:ghp_|github_pat_|sk_live_|sk_test_)[A-Za-z0-9_-]{12,}"),
        Regex("\\bAKIA[0-9A-Z]{16}\\b"),
        Regex(
            "(?i)\\b(?:api[_-]?key|access[_-]?token|secret[_-]?key|password|passwd)\\s*[:=]\\s*[\"']?[^\\s\"']{8,}"
        ),
        Regex("(?i)\\b(?:postgres|postgresql|mysql)://[^\\s:@/]+:[^\\s@/]+@[^\\s]+"),
    )

    fun redact(draft: ReportDraft): RedactedDraft {
        var count = 0
        fun scrub(value: String?): String? {
            var cleaned = value ?: return null
            patterns.forEach { pattern ->
                count += pattern.findAll(cleaned).count()
                cleaned = pattern.replace(cleaned, "[REDACTED:secret]")
            }
            return cleaned
        }
        return RedactedDraft(
            draft = draft.copy(
                claim = scrub(draft.claim).orEmpty(),
                wrongFact = scrub(draft.wrongFact),
                correctFact = scrub(draft.correctFact),
                summary = scrub(draft.summary).orEmpty(),
            ),
            redactionCount = count,
        )
    }
}
