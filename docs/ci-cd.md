# CI/CD (GitHub Actions)

Two workflows, the same as in talkuni-flutter:

- `.github/workflows/ci.yml`: on every pull request to `main` and every push to `main`, it
  runs `flutter analyze`, `flutter test` and `scripts/check-untranslated.sh`, builds the
  `production` release APK and checks that the APK contains no Google API key and only
  64-bit native libraries.
- `.github/workflows/distribute-staging.yml`: on every push to the `staging` branch (and by
  hand from Actions → Build & Distribute Android (staging) → Run workflow), it analyzes,
  tests, builds the `dev` flavor as a signed release APK (`com.dilibook.app.dev`, build
  number = run number) and sends it to the tester groups of Firebase project
  `dilibook-flutter`, with the commit as release notes. The Firebase app id is read from
  `firebase.json`, which `./flutterfire-config.sh dev` writes.

To send a build to testers, bring `staging` up to the commit you want and push it:

```bash
git fetch origin
```

```bash
git push origin origin/main:staging
```

Testers get an email from App Distribution (first time: accept the invite and install the
App Tester app or open the link), then install the new build from there.

Until `FIREBASE_SERVICE_ACCOUNT` or `FIREBASE_DISTRIBUTION_GROUPS` exists, the staging
workflow skips the build and reports a notice instead of failing, so merges send no failure
emails. Once one is set, it fails within seconds if the other is missing.

The release keystore (§1) is optional for test builds. Without the four `ANDROID_*` secrets,
the APK is signed with a debug key that the workflow keeps in the Actions cache
(`android-debug-keystore-v1`), so testers can update over the previous build. GitHub drops a
cache that is unused for 7 days; after such a gap the key changes and testers uninstall once.
The run summary prints the key's SHA-1. Set all four `ANDROID_*` secrets to switch to the
release keystore (testers uninstall once when the key changes).

The "Set up sign-in in Firebase" step registers the signing key's SHA-1/SHA-256 with the
Android app, turns on Anonymous and Email link sign-in and refreshes
`android/app/src/dev/google-services.json`. It never fails the build: what it could not do
is listed in the run summary.

## 1. Release keystore (optional for test builds)

Create it on your machine and keep a backup outside the repo: every build must be signed
with the same key, or testers cannot update over the previous install.

```bash
keytool -genkeypair -v -keystore dilibook-release.jks -alias upload -keyalg RSA -keysize 2048 -validity 10000
```

```bash
base64 -w0 dilibook-release.jks > dilibook-release.jks.b64
```

On macOS use `base64 -i dilibook-release.jks -o dilibook-release.jks.b64`.

To build release locally, copy the keystore to `android/app/key-release.jks` and create
`android/signing.properties` with `KEYSTORE_PASSWORD`, `KEY_ALIAS` and `KEY_PASSWORD`
(both are git-ignored). Without them, release builds are signed with the debug key.

## 2. Firebase

1. Run `./flutterfire-config.sh dev` once and commit `firebase.json`,
   `lib/firebase_options_dev.dart` and `android/app/src/dev/google-services.json`.
2. Firebase console → project `dilibook-flutter` → App Distribution → Get started, for the
   Android app `com.dilibook.app.dev`.
3. Testers & Groups → add a group (e.g. alias `testers`) and its testers' emails.
4. Project settings → Service accounts → Manage service account permissions (Google Cloud
   console) → create a service account with the role **Firebase App Distribution Admin**
   (add **Firebase Admin** if the sign-in setup step should register keys and turn on
   sign-in) → Keys → Add key → JSON. Download the JSON file.

## 3. GitHub (Settings → Secrets and variables → Actions)

| Kind | Name | Value |
|---|---|---|
| Secret | `FIREBASE_SERVICE_ACCOUNT` | Full content of the service account JSON file |
| Secret | `ANDROID_KEYSTORE_BASE64` | Content of `dilibook-release.jks.b64` (optional) |
| Secret | `ANDROID_KEYSTORE_PASSWORD` | Keystore password (optional) |
| Secret | `ANDROID_KEY_ALIAS` | `upload` (or the alias you chose) (optional) |
| Secret | `ANDROID_KEY_PASSWORD` | Key password (optional) |
| Variable | `FIREBASE_DISTRIBUTION_GROUPS` | Group alias(es), comma-separated, e.g. `testers` |
| Variable | `REST_API_ENDPOINT` | API endpoint written into `.env.dev` (optional) |
