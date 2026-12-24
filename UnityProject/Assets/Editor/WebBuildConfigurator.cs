#if UNITY_EDITOR
using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace HeroStrike.Editor
{
    /// <summary>
    /// WebGL/Web player settings for the browser prototype.
    /// Runs automatically before every WebGL build, including Unity Build Automation.
    /// </summary>
    public sealed class WebBuildConfigurator : IPreprocessBuildWithReport
    {
        public int callbackOrder => -100;

        public void OnPreprocessBuild(BuildReport report)
        {
            if (report.summary.platform != BuildTarget.WebGL)
                return;

            ConfigureWebPlayer();
            Debug.Log("HERO STRIKE WEB: browser build settings applied.");
        }

        [MenuItem("HERO STRIKE/Configure Web Prototype")]
        public static void ConfigureWebPlayer()
        {
            // Gzip plus fallback is compatible with ordinary static hosting even when
            // the host does not provide Unity's expected Content-Encoding headers.
            PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Gzip;
            PlayerSettings.WebGL.decompressionFallback = true;
            PlayerSettings.WebGL.dataCaching = true;

            // Keep the first mobile-browser prototype single-threaded so it does not
            // require cross-origin isolation headers (COOP/COEP) from the host.
            PlayerSettings.WebGL.threadsSupport = false;
            PlayerSettings.WebGL.memorySize = 256;
            PlayerSettings.runInBackground = true;

            Debug.Log("HERO STRIKE WEB: Gzip + decompression fallback, browser cache enabled, threads disabled, 256 MB WebAssembly memory.");
        }

        [MenuItem("HERO STRIKE/Build Web Prototype (Development)")]
        public static void BuildDevelopmentWeb()
        {
            ConfigureWebPlayer();

            const string scenePath = "Assets/Scenes/Bootstrap.unity";
            if (!File.Exists(scenePath))
            {
                Debug.LogError("HERO STRIKE WEB: Bootstrap scene is missing: " + scenePath);
                return;
            }

            const string output = "Builds/WebGL";
            Directory.CreateDirectory(output);

            BuildPlayerOptions options = new BuildPlayerOptions
            {
                scenes = new[] { scenePath },
                locationPathName = output,
                target = BuildTarget.WebGL,
                options = BuildOptions.Development | BuildOptions.AllowDebugging
            };

            BuildReport report = BuildPipeline.BuildPlayer(options);
            Debug.Log("HERO STRIKE WEB: build result = " + report.summary.result +
                      ", errors = " + report.summary.totalErrors +
                      ", output = " + output);
        }
    }
}
#endif
