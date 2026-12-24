#if UNITY_EDITOR
using System.IO;
using System.Reflection;
using System.Linq;
using UnityEditor;
using UnityEditor.Build.Profile;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace HeroStrike.Editor
{
    [InitializeOnLoad]
    public static class BootstrapSceneBuilder
    {
        private const string ScenePath = "Assets/Scenes/Bootstrap.unity";

        static BootstrapSceneBuilder()
        {
            EditorApplication.delayCall += EnsureScene;
        }

        private static void EnsureScene()
        {
            if (EditorApplication.isCompiling || EditorApplication.isUpdating)
            {
                EditorApplication.delayCall += EnsureScene;
                return;
            }

            Directory.CreateDirectory("Assets/Scenes");

            if (!File.Exists(ScenePath))
            {
                var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
                EditorSceneManager.SaveScene(scene, ScenePath);
            }

            var scenes = new System.Collections.Generic.List<EditorBuildSettingsScene>(EditorBuildSettings.scenes);
            bool exists = scenes.Exists(s => s.path == ScenePath);
            if (!exists)
            {
                scenes.Add(new EditorBuildSettingsScene(ScenePath, true));
                EditorBuildSettings.scenes = scenes.ToArray();
            }

            PlayerSettings.companyName = "HERO STRIKE Studio";
            PlayerSettings.productName = "HERO STRIKE";
            PlayerSettings.SetApplicationIdentifier(BuildTargetGroup.Android, "com.herostrike.battleroyale");
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.LandscapeLeft;
            ConfigureInputHandling();
        }

        private static void ConfigureInputHandling()
        {
            PlayerSettings settings = null;

#if UNITY_6000_0_OR_NEWER
            // Unity 6 stores global Player Settings behind BuildProfile.
            FieldInfo globalField = typeof(BuildProfile).GetField(
                "s_GlobalPlayerSettings", BindingFlags.Static | BindingFlags.NonPublic);
            if (globalField != null)
                settings = globalField.GetValue(null) as PlayerSettings;

            BuildProfile activeProfile = BuildProfile.GetActiveBuildProfile();
            if (activeProfile != null)
            {
                FieldInfo profileSettingsField = typeof(BuildProfile).GetField(
                    "m_PlayerSettings", BindingFlags.Instance | BindingFlags.NonPublic);
                if (profileSettingsField != null)
                {
                    PlayerSettings profileSettings = profileSettingsField.GetValue(activeProfile) as PlayerSettings;
                    if (profileSettings != null) settings = profileSettings;
                }
            }
#else
            settings = Resources.FindObjectsOfTypeAll<PlayerSettings>().FirstOrDefault();
#endif

            if (settings == null)
            {
                Debug.LogWarning("HERO STRIKE: PlayerSettings asset was not available; set Active Input Handling to Input Manager (Old) manually.");
                return;
            }

            var serializedSettings = new SerializedObject(settings);
            SerializedProperty inputHandler = serializedSettings.FindProperty("activeInputHandler");
            if (inputHandler == null)
            {
                Debug.LogWarning("HERO STRIKE: activeInputHandler setting was not found; set Active Input Handling to Input Manager (Old) manually.");
                return;
            }

            // The runtime currently uses UnityEngine.Input only. Old Input Manager
            // avoids enabling an unused second backend on Android.
            if (inputHandler.intValue != 0)
            {
                inputHandler.intValue = 0;
                serializedSettings.ApplyModifiedProperties();
            }
        }
    }
}
#endif
