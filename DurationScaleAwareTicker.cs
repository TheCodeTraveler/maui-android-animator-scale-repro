#if FIXED_TICKER
using Microsoft.Maui.Animations;
using Microsoft.Maui.Platform;

namespace AnimatorScaleRepro;

// Restores Xamarin.Forms 5.0.0's AndroidTicker.IsAnimatorEnabled check, which MAUI dropped below API 26.
public class DurationScaleAwareTicker(IEnergySaverListenerManager energySaverListenerManager) : PlatformTicker(energySaverListenerManager)
{
	public override bool SystemEnabled => base.SystemEnabled && AnimatorDurationScale.Read() > 0;
}
#endif
