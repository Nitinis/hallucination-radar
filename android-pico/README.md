# Hallucination Radar — PICO Spatial client

A native Kotlin/Jetpack Compose client for PICO OS 6, built with PICO Spatial SDK 6.3.4. The launcher is registered as a planar Spatial `DefaultWindowContainer`; the dashboard is sized for a floating spatial panel and uses PICO's `PicoTheme` and Spatial UI controls.

## Build a debug APK

Requirements: JDK 17–23, Android SDK Platform 35, and Android Build Tools. The PICO Spatial SDK artifacts are resolved from the public Volcengine Maven repository configured in `settings.gradle.kts`.

From this directory:

```sh
./gradlew assembleDebug
```

Windows PowerShell:

```powershell
.\gradlew.bat assembleDebug
```

The APK is at `app/build/outputs/apk/debug/app-debug.apk`. Install it on a PICO OS 6 headset to verify the Spatial window placement and controls; Android emulators can exercise the ordinary Compose UI and offline demo. Spatial presentation has not been device-tested as part of this repository build.

## Backend

Enter the FastAPI service URL and a user API key in the dashboard. The client calls:

- `GET /healthz` to distinguish an offline service from an HTTP/API error.
- `GET /v1/reports?q=...` to search visible community reports.
- `POST /v1/consent/preview` to get the server-redacted payload and single-use consent token.
- `POST /v1/reports` only after the user reviews and confirms that preview.

Configure the backend using the existing steps in [`../docs/installation.md`](../docs/installation.md). The API key remains in app memory and is sent only in the `Authorization: Bearer` header. Use HTTPS for a deployed backend; HTTP is accepted only for local development (`localhost`, `127.0.0.1`, or the Android emulator host `10.0.2.2`). Point the app at `http://10.0.2.2:8000/` to reach a backend running on the development computer from an Android emulator.

The report form includes an optional on-device secret-redaction preview. It is a convenience preview, not a replacement for the backend redactor. Before any online submission the client displays the backend's exact redacted payload and requires a separate submit action.

When `/healthz` cannot be reached, scan and preview use seeded local demo behavior, explicitly labeled as offline/demo and never presented as a real verification or backend submission. HTTP errors (including missing/invalid API keys) are shown rather than silently replaced with mock responses. A mock report is never sent to the backend.

Search results come from community reports, not an AI verdict endpoint. Only moderator-verified reports are presented as verified; no match is shown as insufficient evidence. Confidence is shown only when supplied by the report submitter and is labeled as an AI estimate, not proof.
