#if UNITY_EDITOR
using System.IO;
using System.Reflection;
using System.Linq;
using UnityEditor;
using UnityEditor.Build.Profile;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;

namespace HeroStrike.Editor
{
    [InitializeOnLoad]
    public static class BootstrapSceneBuilder
    {
        private const string ScenePath = "Assets/Scenes/Bootstrap.unity";
        private const string SettingsDirectory = "Assets/Settings";
        private const string RendererAssetPath = SettingsDirectory + "/HERO_STRIKE_UniversalRenderer.asset";
        private const string PipelineAssetPath = SettingsDirectory + "/HERO_STRIKE_URP.asset";
        private const string RuntimeMaterialDirectory = "Assets/Resources";
        private const string RuntimeMaterialPath = RuntimeMaterialDirectory + "/HeroStrikeLit.mat";

        static BootstrapSceneBuilder()
        {
            EditorApplication.delayCall += EnsureProjectSetup;
        }

        private static void EnsureProjectSetup()
        {
            if (EditorApplication.isCompiling || EditorApplication.isUpdating)
            {
                EditorApplication.delayCall += EnsureProjectSetup;
                return;
            }

            Directory.CreateDirectory("Assets/Scenes");
            EnsureUrpConfiguration();
            EnsureScene();

            PlayerSettings.companyName = "HERO STRIKE Studio";
            PlayerSettings.productName = "HERO STRIKE";
            PlayerSettings.SetApplicationIdentifier(BuildTargetGroup.Android, "com.herostrike.battleroyale");
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.LandscapeLeft;
            ConfigureInputHandling();
        }

        private static void EnsureUrpConfiguration()
        {
            if (!AssetDatabase.IsValidFolder(SettingsDirectory))
                AssetDatabase.CreateFolder("Assets", "Settings");
            if (!AssetDatabase.IsValidFolder(RuntimeMaterialDirectory))
                AssetDatabase.CreateFolder("Assets", "Resources");

            UniversalRendererData rendererData =
                AssetDatabase.LoadAssetAtPath<UniversalRendererData>(RendererAssetPath);

            if (rendererData == null)
            {
                rendererData = ScriptableObject.CreateInstance<UniversalRendererData>();
                rendererData.name = "HERO STRIKE Universal Renderer";
                AssetDatabase.CreateAsset(rendererData, RendererAssetPath);
            }

            UniversalRenderPipelineAsset pipeline =
                AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(PipelineAssetPath);

            if (pipeline == null)
            {
                // URP 17.0 does not expose the later UniversalRenderPipelineAsset.Create API.
                // Build the asset with the serialized renderer list supported by URP 17.0.
                pipeline = ScriptableObject.CreateInstance<UniversalRenderPipelineAsset>();
                pipeline.name = "HERO STRIKE URP";

                var pipelineSettings = new SerializedObject(pipeline);
                SerializedProperty rendererList = pipelineSettings.FindProperty("m_RendererDataList");
                if (rendererList == null)
                {
                    Debug.LogError("HERO STRIKE: URP 17.0 renderer list property was not found.");
                    UnityEngine.Object.DestroyImmediate(pipeline);
                    return;
                }

                rendererList.arraySize = 1;
                rendererList.GetArrayElementAtIndex(0).objectReferenceValue = rendererData;

                SerializedProperty defaultRenderer = pipelineSettings.FindProperty("m_DefaultRendererIndex");
                if (defaultRenderer != null)
                    defaultRenderer.intValue = 0;

                pipelineSettings.ApplyModifiedPropertiesWithoutUndo();
                AssetDatabase.CreateAsset(pipeline, PipelineAssetPath);
            }

            // The project uses URP. Assign it globally and to every quality level so
            // that a quality override cannot silently switch the player back to Built-in.
            GraphicsSettings.defaultRenderPipeline = pipeline;

            int previousQuality = QualitySettings.GetQualityLevel();
            string[] qualityLevels = QualitySettings.names;
            for (int i = 0; i < qualityLevels.Length; i++)
            {
                QualitySettings.SetQualityLevel(i, false);
                QualitySettings.renderPipeline = pipeline;
            }
            if (qualityLevels.Length > 0)
                QualitySettings.SetQualityLevel(Mathf.Clamp(previousQuality, 0, qualityLevels.Length - 1), false);

            EnsureRuntimeLitMaterial();
            EditorUtility.SetDirty(rendererData);
            EditorUtility.SetDirty(pipeline);
            AssetDatabase.SaveAssets();

            Debug.Log("HERO STRIKE: URP is assigned in Graphics and all Quality levels; runtime Lit material is included through Resources.");
        }

        private static void EnsureRuntimeLitMaterial()
        {
            Shader litShader = Shader.Find("Universal Render Pipeline/Lit");
            if (litShader == null)
            {
                Debug.LogError("HERO STRIKE: URP/Lit was not found. Check that com.unity.render-pipelines.universal is installed and imported.");
                return;
            }

            Material material = AssetDatabase.LoadAssetAtPath<Material>(RuntimeMaterialPath);
            if (material == null)
            {
                material = new Material(litShader);
                material.name = "HERO STRIKE Runtime Lit";
                AssetDatabase.CreateAsset(material, RuntimeMaterialPath);
            }
            else if (material.shader != litShader)
            {
                material.shader = litShader;
                EditorUtility.SetDirty(material);
            }
        }

        private static void EnsureScene()
        {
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
