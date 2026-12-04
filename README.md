# [Android 7.x] Awaited MAUI animations never finish when `animator_duration_scale` is 0

On Android 7.0 and 7.1 (API 24-25), with the developer option "Animator duration scale" set to "Animation off" (0), `await view.FadeToAsync(...)` never returns. `label.Animate(..., finished)` hangs too (measured). `TranslateToAsync` and the other extensions share the same `Tweener.Start` path (code reading, not run here). API 26+ handles the setting (the `contrast-api26` leg); MAUI 11 supports API 24+.

Affects .NET MAUI 11.0.10 and `main` (`PlatformTicker.Android.cs` is identical in both). CI pipelines that disable animations on API 24/25 emulators hang on any awaited animation.

## Reproduce locally

```bash
dotnet publish AnimatorScaleRepro.csproj -c Release -f net11.0-android -p:Ticker=stock && bash ci/run-leg.sh local 0 && cat artifacts/local/repro.txt
```

Run it on a booted API 24 or 25 emulator (x86_64, google_apis). The script installs the APK, sets the scale, launches the app and waits for `DONE`. Results are in `artifacts/local/repro.txt`. Use `-p:Ticker=fixed` for the fix.

On Apple Silicon, boot an arm64-v8a API 24 or 25 google_apis image and add `-r android-arm64` to the `dotnet publish` command.

Restore the setting afterwards:

```bash
adb shell settings put global animator_duration_scale 1
```

## Observed vs expected (API 24 and 25, scale 0, stock ticker)

| | Observed | Expected |
| --- | --- | --- |
| `await label.FadeToAsync(0, 250)` | never completes (`RESULT fade=HUNG` after 10 s) | completes at once, as on API 26+ |
| `ITicker.SystemEnabled` | `True` | `False` |
| `label.Animate(..., finished)` | never completes (`RESULT animate=HUNG`) | completes at once |
| `IAnimationManager.Ticker.IsRunning` after the timeout | `False` | n/a |

## Versions

- .NET SDK 11.0.100 (`global.json`), `net11.0-android`, Release, `SupportedOSPlatformVersion` 24
- Microsoft.Maui.Controls 11.0.10
- Emulators: Android API 24, 25 and 26, google_apis, x86_64 (arm64-v8a API 24 for local runs on Apple Silicon)

## Legs

One app, built with `-p:Ticker=<stock|fixed>`. At startup it logs `RESULT key=value` lines and a `DONE` marker; `ci/assert-leg.py` checks them and writes `results.json` and a job-summary table. Every leg reports `tickerRunningAfterFade`; bug legs assert it is `False` (the ticker stopped while the fade is pending), which rules out a merely slow emulator. A leg fails if the app did not reach `DONE`.

| Leg | API | Scale | Ticker | Expected |
| --- | --- | --- | --- | --- |
| `bug-api25` | 25 | 0 | stock | `FadeToAsync` hangs |
| `bug-api24` | 24 | 0 | stock | `FadeToAsync` hangs |
| `control-api24` | 24 | 1 | stock | fade completes in about 250 ms (only the scale differs from `bug-api24`) |
| `control-api25` | 25 | 1 | stock | fade completes in about 250 ms (only the scale differs from `bug-api25`) |
| `fix-api25` | 25 | 0 | fixed | fade completes at once (`DurationScaleAwareTicker`, user code) |
| `contrast-api26` | 26 | 0 | stock | fade completes at once (API 26+ reads the scale; only the API level differs from `bug-api25`) |

The workflow is green only when both bug legs show the hang and both controls, fix and contrast legs are clean. The scale is set with `adb shell settings put global animator_duration_scale` and read back by the app.

CI: [proving run](https://github.com/TheCodeTraveler/maui-android-animator-scale-repro/actions/runs/47284401578)

Upstream issue: dotnet/maui#41250

## Root cause

- [`PlatformTicker.Android.cs`](https://github.com/dotnet/maui/blob/5e4acac29f253a7e969c2bf0f6479eb110783be2/src/Core/src/Animations/PlatformTicker.Android.cs#L85-L100), `AreAnimationsEnabled`: below API 26 it checks only `Battery.EnergySaverStatus`. The duration-scale listener exists only on API 33+. So `SystemEnabled` stays `true` at scale 0.
- [`Tweener.Start`](https://github.com/dotnet/maui/blob/5e4acac29f253a7e969c2bf0f6479eb110783be2/src/Controls/src/Core/Tweener.cs#L162) finishes the animation at once only when `SystemEnabled` is `false`. Otherwise it adds the animation to `AnimationManager` and starts the ticker's infinite `ValueAnimator`.
- On Android 7.0 and 7.1, `ValueAnimator` ends any 0-duration animator after its first frame and ignores `RepeatCount = INFINITE`. The ticker stops, the animation stalls and `Finished` never runs.
- Android 6.0 keeps repeating the animator, so it does not hang. This is a regression from Xamarin.Forms 5.0.0, whose `AndroidTicker.IsAnimatorEnabled` read `Settings.Global.AnimatorDurationScale` below API 26. MAUI's port (dotnet/maui#17287) dropped it.

## Recommended fix

In `AreAnimationsEnabled`, below API 26 and after the energy-saver check, return `Settings.Global.GetFloat(Application.Context.ContentResolver, Settings.Global.AnimatorDurationScale, 1f) > 0`. `DurationScaleAwareTicker.cs` is the same check applied from user code (the `fix` leg), registered as a replacement `ITicker`.
