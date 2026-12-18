package com.hallucinationradar.pico.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hallucinationradar.pico.api.PreparedReport
import com.hallucinationradar.pico.api.RadarApiFactory
import com.hallucinationradar.pico.api.RadarRepository
import com.hallucinationradar.pico.api.ReportDraft
import com.hallucinationradar.pico.api.ScanResult
import com.hallucinationradar.pico.redaction.SecretRedactor
import com.pico.spatial.ui.design.Button
import com.pico.spatial.ui.design.ButtonDefaults
import com.pico.spatial.ui.design.PicoTheme
import com.pico.spatial.ui.design.Switch
import com.pico.spatial.ui.design.Text
import com.pico.spatial.ui.design.TextArea
import com.pico.spatial.ui.design.TextField
import kotlinx.coroutines.launch
import retrofit2.HttpException
import java.io.IOException

private val Ink = Color(0xFFF3F5FA)
private val Muted = Color(0xFFA8B2C7)
private val Canvas = Color(0xFF101522)
private val Panel = Color(0xFF1A2232)
private val Accent = Color(0xFF79E0C3)

@Composable
fun RadarDashboard(modifier: Modifier = Modifier) {
    var backendUrl by rememberSaveable { mutableStateOf("https://your-backend.example/") }
    var apiKey by remember { mutableStateOf("") }
    var snippet by rememberSaveable { mutableStateOf("") }
    var reportClaim by rememberSaveable { mutableStateOf("") }
    var wrongFact by rememberSaveable { mutableStateOf("") }
    var correctFact by rememberSaveable { mutableStateOf("") }
    var summary by rememberSaveable { mutableStateOf("") }
    var localPreview by rememberSaveable { mutableStateOf(true) }
    var scanResult by remember { mutableStateOf<ScanResult?>(null) }
    var prepared by remember { mutableStateOf<PreparedReport?>(null) }
    var message by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    fun repository(): RadarRepository = RadarRepository(RadarApiFactory.create(backendUrl), apiKey.trim())
    fun showError(error: Throwable) {
        message = when (error) {
            is IllegalArgumentException -> error.message ?: "Check the backend URL."
            is HttpException -> "Backend request failed with HTTP ${error.code()}."
            is IOException -> "Cannot reach the backend. Check the URL and network connection."
            else -> "Unexpected failure: ${error.message ?: error.javaClass.simpleName}"
        }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .background(Canvas)
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 30.dp, vertical = 24.dp),
        verticalArrangement = Arrangement.spacedBy(18.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Column {
                Text("HALLUCINATION RADAR", color = Accent, fontSize = 13.sp)
                Spacer(Modifier.height(6.dp))
                Text("Check claims. Keep the evidence.", color = Ink, fontSize = 30.sp)
            }
            Text("PICO SPATIAL · OS 6", color = Muted, fontSize = 14.sp)
        }

        PanelCard(Modifier.fillMaxWidth()) {
            Text("Backend connection", color = Ink, fontSize = 18.sp)
            Spacer(Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                TextField(
                    value = backendUrl,
                    onValueChange = { backendUrl = it; prepared = null },
                    modifier = Modifier.weight(1f),
                    placeholder = { Text("https://your-api.example/") },
                )
                TextField(
                    value = apiKey,
                    onValueChange = { apiKey = it; prepared = null },
                    modifier = Modifier.weight(1f),
                    placeholder = { Text("API key (kept in memory)") },
                )
            }
            Text(
                "API key stays in memory. Offline scans use clearly labeled demo data.",
                color = Muted,
                fontSize = 12.sp,
            )
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(16.dp),
            verticalAlignment = Alignment.Top,
        ) {
            PanelCard(Modifier.weight(1f)) {
                Text("Scan a claim or code", color = Ink, fontSize = 20.sp)
                Spacer(Modifier.height(10.dp))
                TextArea(
                    value = snippet,
                    onValueChange = { snippet = it },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 4,
                    maxLines = 7,
                    placeholder = { Text("Paste an AI claim or code snippet…") },
                )
                Spacer(Modifier.height(12.dp))
                ActionButton(
                    text = if (busy) "Scanning…" else "Scan for Hallucinations",
                    enabled = !busy && snippet.isNotBlank(),
                    onClick = {
                        busy = true
                        message = ""
                        scope.launch {
                            try {
                                scanResult = repository().scan(snippet.trim())
                            } catch (error: IllegalArgumentException) {
                                showError(error)
                            } catch (error: HttpException) {
                                showError(error)
                            } catch (error: IOException) {
                                showError(error)
                            } finally {
                                busy = false
                            }
                        }
                    },
                )
                scanResult?.let { ResultCard(it) }
            }

            PanelCard(Modifier.weight(1f)) {
                Text("Report a new mistake", color = Ink, fontSize = 20.sp)
                Spacer(Modifier.height(10.dp))
                TextField(
                    value = reportClaim,
                    onValueChange = { reportClaim = it; prepared = null },
                    modifier = Modifier.fillMaxWidth(),
                    placeholder = { Text("Incorrect AI claim (required)") },
                )
                Spacer(Modifier.height(8.dp))
                TextArea(
                    value = wrongFact,
                    onValueChange = { wrongFact = it; prepared = null },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 2,
                    maxLines = 3,
                    placeholder = { Text("What was wrong? (optional)") },
                )
                Spacer(Modifier.height(8.dp))
                TextArea(
                    value = correctFact,
                    onValueChange = { correctFact = it; prepared = null },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 2,
                    maxLines = 3,
                    placeholder = { Text("Suggested correction (optional)") },
                )
                Spacer(Modifier.height(8.dp))
                TextArea(
                    value = summary,
                    onValueChange = { summary = it; prepared = null },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 2,
                    maxLines = 3,
                    placeholder = { Text("Context and reproduction steps (required)") },
                )
                Spacer(Modifier.height(8.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Switch(checked = localPreview, onCheckedChange = { localPreview = it })
                    Spacer(Modifier.width(10.dp))
                    Text("Show local secret-redaction preview", color = Ink, fontSize = 14.sp)
                }
                if (localPreview && reportClaim.isNotBlank()) {
                    val local = SecretRedactor.redact(
                        ReportDraft(
                            claim = reportClaim,
                            wrongFact = wrongFact.ifBlank { null },
                            correctFact = correctFact.ifBlank { null },
                            summary = summary.ifBlank { "User-submitted community report." },
                        ),
                    )
                    Text(
                        "On-device preview · ${local.redactionCount} secret(s) masked",
                        color = Accent,
                        fontSize = 12.sp,
                    )
                    Text(local.draft.claim, color = Muted, fontSize = 12.sp)
                    local.draft.wrongFact?.let { Text("Wrong: $it", color = Muted, fontSize = 12.sp) }
                    local.draft.correctFact?.let { Text("Correction: $it", color = Muted, fontSize = 12.sp) }
                    if (summary.isNotBlank()) Text("Context: ${local.draft.summary}", color = Muted, fontSize = 12.sp)
                }
                Spacer(Modifier.height(10.dp))
                ActionButton(
                    text = if (busy) "Preparing…" else "Preview report",
                    enabled = !busy && prepared == null && reportClaim.isNotBlank() && summary.isNotBlank(),
                    onClick = {
                        busy = true
                        message = ""
                        val draft = ReportDraft(
                            claim = reportClaim.trim(),
                            wrongFact = wrongFact.trim().ifBlank { null },
                            correctFact = correctFact.trim().ifBlank { null },
                            summary = summary.trim(),
                        )
                        scope.launch {
                            try {
                                prepared = repository().preview(draft)
                            } catch (error: IllegalArgumentException) {
                                showError(error)
                            } catch (error: HttpException) {
                                showError(error)
                            } catch (error: IOException) {
                                showError(error)
                            } finally {
                                busy = false
                            }
                        }
                    },
                )
                prepared?.let { reviewed ->
                    PreviewCard(reviewed)
                    Spacer(Modifier.height(8.dp))
                    ActionButton(
                        text = if (busy) "Submitting…" else "Submit after review",
                        enabled = !busy,
                        onClick = {
                            busy = true
                            scope.launch {
                                try {
                                    message = repository().submit(reviewed)
                                    prepared = null
                                } catch (error: HttpException) {
                                    showError(error)
                                } catch (error: IOException) {
                                    showError(error)
                                } finally {
                                    busy = false
                                }
                            }
                        },
                    )
                }
            }
        }
        if (message.isNotBlank()) {
            PanelCard(Modifier.fillMaxWidth()) {
                Text(message, color = if (message.contains("failed", true)) Color(0xFFFF9C9C) else Accent)
            }
        }
    }
}

@Composable
private fun ResultCard(result: ScanResult) {
    Spacer(Modifier.height(14.dp))
    PanelCard(Modifier.fillMaxWidth()) {
        Text(result.title, color = if (result.title == "Detected Hallucination") Color(0xFFFF9C9C) else Accent, fontSize = 18.sp)
        Spacer(Modifier.height(4.dp))
        Text(
            result.confidence?.let { "${(it * 100).toInt()}% · ${result.confidenceLabel}" } ?: result.confidenceLabel,
            color = Muted,
            fontSize = 12.sp,
        )
        Text(result.detail + if (result.demo) " · LOCAL DEMO" else "", color = Muted, fontSize = 12.sp)
        Spacer(Modifier.height(8.dp))
        Text("Suggested fix", color = Accent, fontSize = 13.sp)
        Text(result.suggestedFix, color = Ink, fontSize = 14.sp)
    }
}

@Composable
private fun PreviewCard(prepared: PreparedReport) {
    Spacer(Modifier.height(12.dp))
    PanelCard(Modifier.fillMaxWidth()) {
        Text(
            if (prepared.isDemo) "Offline demo preview — not sent" else "Backend-redacted payload — review before submit",
            color = if (prepared.isDemo) Color(0xFFFFD27A) else Accent,
            fontSize = 13.sp,
        )
        Spacer(Modifier.height(6.dp))
        Text("Claim: ${prepared.payload.claim}", color = Ink, fontSize = 12.sp)
        prepared.payload.wrongFact?.let { Text("Wrong: $it", color = Muted, fontSize = 12.sp) }
        prepared.payload.correctFact?.let { Text("Correction: $it", color = Muted, fontSize = 12.sp) }
        Text("Context: ${prepared.payload.summary}", color = Muted, fontSize = 12.sp)
        Text("Visibility: ${prepared.payload.visibility}", color = Muted, fontSize = 12.sp)
        Text("AI verdict: ${prepared.payload.aiVerdict}", color = Muted, fontSize = 12.sp)
        Text("${prepared.redactionCount} secret(s) masked", color = Muted, fontSize = 12.sp)
    }
}

@Composable
private fun PanelCard(modifier: Modifier = Modifier, content: @Composable ColumnScope.() -> Unit) {
    Column(
        modifier = modifier
            .background(Panel, RoundedCornerShape(20.dp))
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
        content = content,
    )
}

@Composable
private fun ActionButton(
    text: String,
    enabled: Boolean,
    onClick: () -> Unit,
) {
    Button(
        onClick = onClick,
        enabled = enabled,
        colors = ButtonDefaults.buttonColors(
            containerColor = Accent,
            contentColor = Canvas,
        ),
    ) {
        Text(text)
    }
}
