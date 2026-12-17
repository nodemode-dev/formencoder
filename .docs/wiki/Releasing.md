# Releasing

formencoder builds nothing for release in this repository. formcompiler (`nodemode-dev/formcompiler`) builds, signs and drafts every release from its registry entry for formencoder, with the pinned FFmpeg, and its publishing pipeline feeds the catalogue and the download store at formai.tools. This repository's job is to land a version bump on main with CI green.

## The steps

1. **The work.** Land the work branches through pull requests, each merged with a merge commit.
2. **The release commit.** The last commit of the series is `chore(release): X.Y.Z`. It changes every version site at once and adds the release's section to `CHANGELOG.md`. Nothing lands after it in the same series.
3. **The pull request.** The owner's `fpush` (or `formpr`) signs the commits, opens the pull request and merges it with a merge commit when CI passes. Never squash.
4. **The build.** The owner runs `formai-build`. It offers formencoder when the version on main is new, and after the owner confirms it creates or moves `compile_vX.Y.Z` to main's head and starts formcompiler's release. Nobody creates or pushes a `compile_v*` branch by hand. formcompiler's watch also runs every hour.
5. **The gate and the builds.** formcompiler waits for `ci.yml` to pass on that exact commit and checks the branch name against `src-tauri/tauri.conf.json`. It builds the desktop bundles for macOS (Apple silicon and Intel), Linux and Windows with the pinned FFmpeg and attaches the FFmpeg source and notices, plus the experimental Android extra (`setup/build_android`, see [[Android]]); an experimental extra that fails does not block the release.
6. **Publish.** formcompiler drafts the release `vX.Y.Z`; the owner reviews it and publishes it.

Signing identities (Apple Developer ID, Windows code signing, the Tauri updater key, the Android release key `FORMAI_ANDROID_*`) live only in formcompiler.

## Version sites

The v0.17.2 release commit (`git show --stat 8d362c7`) changed these, and every release changes the same set:

| File | What changes |
| --- | --- |
| `src-tauri/tauri.conf.json` | `version` (formcompiler reads it here) |
| `src-tauri/Cargo.toml`, `src-tauri/Cargo.lock` | The shell crate |
| `native/Cargo.toml`, `native/Cargo.lock` | The workspace version and the seven `fencoder-*` entries |
| `native/fencoder-py/pyproject.toml` | `fe_core`'s version |
| `backend/requirements_android.txt` | The `fe-core` pin for Android |
| `frontend/package.json`, `frontend/package-lock.json`, `frontend/src/version.ts` | The interface version |
| `backend/app/__init__.py` | The engine service's version |
| `form-functions.json` | `app_version` |
| `README.md` | The version badge, the status badge and the version line |
| `CHANGELOG.md` | The release's section |

## The CHANGELOG

`CHANGELOG.md` has one section per version, `## vX.Y.Z · date`, newest first, written for the people who use the app.

## Related

[[Development-Workflow]] · [[Desktop]] · [[Android]]
