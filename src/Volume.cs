using System;
using System.Runtime.InteropServices;
using System.Threading;

namespace MeowCursor
{
    [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumerator { }
    [ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IMMDeviceEnumerator { int EnumAudioEndpoints(int flow, int mask, out IntPtr list); [PreserveSig] int GetDefaultAudioEndpoint(int flow, int role, out IMMDevice dev); }
    [ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IMMDevice { [PreserveSig] int Activate(ref Guid iid, int ctx, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
    [ComImport, Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAudioEndpointVolume
    {
        int RegisterControlChangeNotify(IntPtr p); int UnregisterControlChangeNotify(IntPtr p); int GetChannelCount(out uint n);
        int SetMasterVolumeLevel(float v, IntPtr g); int SetMasterVolumeLevelScalar(float v, IntPtr g); int GetMasterVolumeLevel(out float v);
        [PreserveSig] int GetMasterVolumeLevelScalar(out float v);
        int SetChannelVolumeLevel(uint c, float v, IntPtr g); int SetChannelVolumeLevelScalar(uint c, float v, IntPtr g);
        int GetChannelVolumeLevel(uint c, out float v); int GetChannelVolumeLevelScalar(uint c, out float v);
        int SetMute(bool m, IntPtr g); [PreserveSig] int GetMute(out bool m);
    }

    /// <summary>Notices when somebody turns the speakers up or down.</summary>
    sealed class VolumeWatch
    {
        int changed; volatile bool quit;
        public bool TakeChange() { return Interlocked.Exchange(ref changed, 0) != 0; }
        public void Stop() { quit = true; }
        public void Start() { var t = new Thread(Run) { IsBackground = true, Name = "volume" }; t.SetApartmentState(ApartmentState.MTA); t.Start(); }
        void Run()
        {
            IAudioEndpointVolume ep = null; float last = -1; bool lastMute = false; int age = 0;
            while (!quit)
            {
                try
                {
                    if (ep == null || ++age > 40) { ep = Open(); age = 0; if (ep == null) last = -1; }      // the default speaker may have changed
                    float v; bool m;
                    if (ep != null && ep.GetMasterVolumeLevelScalar(out v) == 0 && ep.GetMute(out m) == 0)
                    {
                        if (last >= 0 && age > 0 && (Math.Abs(v - last) > .001f || m != lastMute)) Interlocked.Exchange(ref changed, 1);
                        last = v; lastMute = m;
                    }
                    else ep = null;
                }
                catch (COMException) { ep = null; }
                catch (InvalidCastException) { ep = null; }
                Thread.Sleep(ep == null ? 3000 : 120);
            }
        }
        static IAudioEndpointVolume Open()
        {
            IMMDevice d; object o; var iid = typeof(IAudioEndpointVolume).GUID;
            if (((IMMDeviceEnumerator)new MMDeviceEnumerator()).GetDefaultAudioEndpoint(0, 1, out d) != 0 || d == null) return null;
            return d.Activate(ref iid, 23, IntPtr.Zero, out o) == 0 ? (IAudioEndpointVolume)o : null;
        }
    }
}
