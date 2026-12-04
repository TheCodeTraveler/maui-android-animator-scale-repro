namespace AnimatorScaleRepro;

static class AnimatorDurationScale
{
	public static float Read() => Android.Provider.Settings.Global.GetFloat(Android.App.Application.Context.ContentResolver, Android.Provider.Settings.Global.AnimatorDurationScale, 1f);
}
