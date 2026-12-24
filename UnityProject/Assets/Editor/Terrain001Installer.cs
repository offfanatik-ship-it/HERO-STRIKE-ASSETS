#if UNITY_EDITOR
using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace HeroStrike.EditorTools
{
    // Converts the uploaded ambientCG Terrain001 height map into a native,
    // editable Unity Terrain before a player build is created.
    public sealed class Terrain001Installer : IPreprocessBuildWithReport
    {
        private const string Root = "Assets/Environment/Terrain001";
        private const string Source = Root + "/Source";
        private const string ResourcesRoot = "Assets/Resources/Terrain001";
        private const string HeightMapPath = Source + "/Terrain001_4K.exr";
        private const string TextureArchive = Source + "/Terrain001_4K-JPG.zip";
        private const string TerrainDataPath = ResourcesRoot + "/Terrain001_Data.asset";
        private const string TerrainLayerPath = ResourcesRoot + "/Terrain001_Layer.terrainlayer";

        public int callbackOrder => -1000;

        public void OnPreprocessBuild(BuildReport report)
        {
            Install();
        }

        [MenuItem("HERO STRIKE/Install Terrain001 Map")]
        public static void Install()
        {
            Directory.CreateDirectory(ResourcesRoot);

            if (!File.Exists(HeightMapPath) || IsLfsPointer(HeightMapPath))
                throw new BuildFailedException("Terrain001 4K EXR is missing or is still a Git LFS pointer. Check that Git LFS downloaded the source asset.");

            if (File.Exists(TextureArchive) && !IsLfsPointer(TextureArchive))
            {
                string textureFolder = Root + "/Imported/Textures";
                string absoluteFolder = Path.GetFullPath(textureFolder);
                if (!Directory.Exists(absoluteFolder) || !Directory.EnumerateFiles(absoluteFolder, "*", SearchOption.AllDirectories).Any())
                {
                    Directory.CreateDirectory(absoluteFolder);
                    ZipFile.ExtractToDirectory(Path.GetFullPath(TextureArchive), absoluteFolder, true);
                    AssetDatabase.Refresh();
                }
            }

            AssetDatabase.ImportAsset(HeightMapPath, ImportAssetOptions.ForceUpdate);
            var importer = AssetImporter.GetAtPath(HeightMapPath) as TextureImporter;
            if (importer == null)
                throw new BuildFailedException("Unity could not import Terrain001_4K.exr as a texture.");

            importer.textureType = TextureImporterType.Default;
            importer.sRGBTexture = false;
            importer.isReadable = true;
            importer.mipmapEnabled = false;
            importer.textureCompression = TextureImporterCompression.Uncompressed;
            importer.maxTextureSize = 4096;
            importer.SaveAndReimport();

            Texture2D heightTexture = AssetDatabase.LoadAssetAtPath<Texture2D>(HeightMapPath);
            if (heightTexture == null)
                throw new BuildFailedException("Terrain001 height map could not be loaded.");

            const int resolution = 4097;
            var terrainData = AssetDatabase.LoadAssetAtPath<TerrainData>(TerrainDataPath);
            if (terrainData == null)
            {
                terrainData = new TerrainData { name = "Terrain001_Data" };
                AssetDatabase.CreateAsset(terrainData, TerrainDataPath);
            }

            terrainData.heightmapResolution = resolution;
            terrainData.size = new Vector3(5000f, 2000f, 5000f);
            var heights = new float[resolution, resolution];

            for (int z = 0; z < resolution; z++)
            {
                float v = z / (float)(resolution - 1);
                for (int x = 0; x < resolution; x++)
                {
                    float u = x / (float)(resolution - 1);
                    heights[z, x] = Mathf.Clamp01(heightTexture.GetPixelBilinear(u, v).grayscale);
                }
            }

            terrainData.SetHeights(0, 0, heights);
            terrainData.baseMapResolution = 1024;
            terrainData.SetDetailResolution(512, 16);

            var layer = AssetDatabase.LoadAssetAtPath<TerrainLayer>(TerrainLayerPath);
            if (layer == null)
            {
                layer = new TerrainLayer { name = "Terrain001_Layer" };
                AssetDatabase.CreateAsset(layer, TerrainLayerPath);
            }

            string[] textureFiles = Directory.Exists(Path.GetFullPath(Root + "/Imported/Textures"))
                ? Directory.GetFiles(Path.GetFullPath(Root + "/Imported/Textures"), "*.*", SearchOption.AllDirectories)
                : Array.Empty<string>();

            string colorFile = textureFiles.FirstOrDefault(p =>
                (p.EndsWith(".jpg", StringComparison.OrdinalIgnoreCase) ||
                 p.EndsWith(".png", StringComparison.OrdinalIgnoreCase)) &&
                (Path.GetFileName(p).IndexOf("Color", StringComparison.OrdinalIgnoreCase) >= 0 ||
                 Path.GetFileName(p).IndexOf("Albedo", StringComparison.OrdinalIgnoreCase) >= 0 ||
                 Path.GetFileName(p).IndexOf("Diffuse", StringComparison.OrdinalIgnoreCase) >= 0));

            if (!string.IsNullOrEmpty(colorFile))
            {
                string assetPath = colorFile.Replace(Path.GetFullPath("Assets").TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar, "Assets").Replace('\\', '/');
                AssetDatabase.ImportAsset(assetPath, ImportAssetOptions.ForceUpdate);
                layer.diffuseTexture = AssetDatabase.LoadAssetAtPath<Texture2D>(assetPath);
                layer.tileSize = new Vector2(5000f, 5000f);
            }

            terrainData.terrainLayers = new[] { layer };
            EditorUtility.SetDirty(terrainData);
            EditorUtility.SetDirty(layer);
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();

            Debug.Log("HERO STRIKE: Terrain001 installed as editable 5 km x 5 km Unity Terrain (4K height map).");
        }

        private static bool IsLfsPointer(string path)
        {
            using (var reader = new StreamReader(path))
            {
                char[] header = new char[64];
                int count = reader.Read(header, 0, header.Length);
                string text = new string(header, 0, count);
                return text.StartsWith("version https://git-lfs.github.com/spec/v1", StringComparison.Ordinal);
            }
        }
    }
}
#endif
