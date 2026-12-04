using System.Diagnostics;
using Android.OS;
using Android.Util;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Maui.Animations;

namespace AnimatorScaleRepro;

public class ReproPage : ContentPage
{
	const string logTag = "AnimatorScaleRepro";
	const uint fadeLengthMilliseconds = 250;
	static readonly TimeSpan startupSettleDelay = TimeSpan.FromMilliseconds(1500);
	static readonly TimeSpan hangTimeout = TimeSpan.FromSeconds(10);

	readonly Label label = new() { Text = "Fading" };

	public ReproPage()
	{
		Content = new VerticalStackLayout { Children = { label } };
		Loaded += async (_, _) => await RunAsync();
	}

	async Task RunAsync()
	{
		var completed = false;
		try
		{
			// Lets the first frame render so the fade starts on a settled page.
			await Task.Delay(startupSettleDelay);

			var ticker = Handler!.MauiContext!.Services.GetRequiredService<IAnimationManager>().Ticker;
			Report("sdk", (int)Build.VERSION.SdkInt);
			Report("animatorDurationScale", AnimatorDurationScale.Read());
			Report("tickerType", ticker.GetType().Name);
			Report("tickerSystemEnabled", ticker.SystemEnabled);

			var stopwatch = Stopwatch.StartNew();
			var fadeTask = label.FadeToAsync(0, fadeLengthMilliseconds);
			var finishedTask = await Task.WhenAny(fadeTask, Task.Delay(hangTimeout));
			stopwatch.Stop();

			var fadeCompleted = finishedTask == fadeTask;
			Report("fade", fadeCompleted ? "COMPLETED" : "HUNG");
			Report("fadeMilliseconds", stopwatch.ElapsedMilliseconds);
			Report("opacityAfterFade", label.Opacity);
			Report("tickerRunningAfterFade", ticker.IsRunning);

			var animateSource = new TaskCompletionSource();
			stopwatch.Restart();
			label.Animate("c08", value => label.Scale = value, 1, 0.5, length: fadeLengthMilliseconds, finished: (_, _) => animateSource.TrySetResult());
			var animateFinishedTask = await Task.WhenAny(animateSource.Task, Task.Delay(hangTimeout));
			stopwatch.Stop();
			Report("animate", animateFinishedTask == animateSource.Task ? "COMPLETED" : "HUNG");
			Report("animateMilliseconds", stopwatch.ElapsedMilliseconds);
			completed = true;
		}
		catch (Exception exception)
		{
			Report("exception", exception.ToString().ReplaceLineEndings(" | "));
		}
		finally
		{
			Report("completed", completed);
			Log.Info(logTag, "DONE");
		}
	}

	static void Report(string key, object? value) => Log.Info(logTag, $"RESULT {key}={Convert.ToString(value, System.Globalization.CultureInfo.InvariantCulture)}");
}
