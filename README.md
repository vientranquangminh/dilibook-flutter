# Dilibook

An English dictionary app: clear English-English definitions with examples and pronunciation, optional English-Vietnamese translations, and vocabulary practice through short review games.

## Usage

Clone the repository

`git clone https://github.com/vientranquangminh/dilibook-flutter.git`

## Prerequisite

- Flutter 3.50.0 (pinned in `.fvmrc`)
- Flutter version manager (recommend): [fvm](https://fvm.app/)

## Getting Started

### Setup

- Create these `.env` files in the root directory according to the flavors and add the required
  environment variables into them. The example environment variable is in `.env.sample`.

    - Dev: `.env.dev`

    - Staging: `.env.staging`

    - Production: `.env`

- Get packages (this also generates the localizations from `lib/l10n/*.arb` into `lib/generated/`; run `$ fvm flutter gen-l10n` after editing an ARB file):

    - `$ fvm flutter pub get`

- Run code generator:

    - `$ fvm dart run build_runner build --delete-conflicting-outputs`

### Run

- Run the app with the desire app flavor:

    - Dev: `$ fvm flutter run --flavor dev --target lib/main_dev.dart --dart-define-from-file=.env.dev`

    - Staging: `$ fvm flutter run --flavor staging --target lib/main_staging.dart --dart-define-from-file=.env.staging`

    - Production: `$ fvm flutter run --flavor production --target lib/main.dart --dart-define-from-file=.env`

## Firebase

- Install the FlutterFire CLI: `$ dart pub global activate flutterfire_cli`
- Every flavor uses the Firebase project `dilibook-flutter` with its own app (`com.dilibook.app.dev`, `.staging`, `.prod`). Run `flutterfire-config.sh` (or `flutterfire-config.ps1` on Windows) once per flavor:

    - `$ ./flutterfire-config.sh dev|staging|prod`

## CI/CD (GitHub Actions)

- `.github/workflows/ci.yml`: on pull requests and pushes to `main`, analyzes, tests, checks translations and builds the production release APK.
- `.github/workflows/distribute-staging.yml`: on pushes to `staging`, builds the `dev` flavor and sends it to testers through Firebase App Distribution.

Setup (secrets, keystore, Firebase): [docs/ci-cd.md](docs/ci-cd.md).

## License

This project is Copyright (c) 2014 and onwards. It is free software,
and may be redistributed under the terms specified in the [LICENSE] file.

[LICENSE]: /LICENSE