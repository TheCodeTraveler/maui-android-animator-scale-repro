#if FIXED_TICKER
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Maui.Animations;
using Microsoft.Maui.Platform;
#endif

namespace AnimatorScaleRepro;

public static class MauiProgram
{
	public static MauiApp CreateMauiApp()
	{
		var builder = MauiApp.CreateBuilder();
		builder.UseMauiApp<App>();

#if FIXED_TICKER
		// The last registration wins over MAUI's TryAddScoped<ITicker>.
		builder.Services.AddScoped<ITicker>(services => new DurationScaleAwareTicker(services.GetRequiredService<IEnergySaverListenerManager>()));
#endif

		return builder.Build();
	}
}
