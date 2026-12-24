#if UNITY_EDITOR
using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace HeroStrike.Editor
{
    [InitializeOnLoad]
    public static class Terrain001Importer
    {
        private const string Root = "Assets/Environment/Terrain001";
        private const string Source = Root + "/Source";
        private const string PngFolder = Root + "/Textures/PNG";
        private const string JpgFolder = Root + "/Textures/JPG";
        private const string Generated = Root + "/Generated";
        private const string ResourcesFolder = "Assets/Resources/Terrain001";
        private const string HeightmapPath = Source + "/Terrain001_4K.exr";
        private const string TerrainDataPath = ResourcesFolder + "/Terrain001_Data.asset";
        private const string TerrainMaterialPath = ResourcesFolder + "/Terrain001_Material.mat";

        static Terrain001Importer()
        {
            EditorApplication.delayCall += AutoBuild;
        }

        private static void AutoBuild()
        {
            if (EditorApplication.isCompiling || EditorApplication.isUpdating)
            {
                EditorApplication.delayCall += AutoBuild;
                return;
            }

            if (AssetDatabase.LoadAssetAtPath<TerrainData>(TerrainDataPath) != null)
                return;

            if (!File.Exists(HeightmapPath))
            {
                Debug.LogWarning("HERO STRIKE Terrain001: source EXR is not present yet. Import will run after the LFS assets are available.");
                return;
            }

            try { Build(); }
            catch (Exception ex) { Debug.LogError("HERO STRIKE Terrain001 import failed: " + ex); }
        }

        [MenuItem("HERO STRIKE/Map/Rebuild Terrain001 5km Terrain")]
        public static void Build()
        {
            Directory.CreateDirectory(PngFolder);
            Directory.CreateDirectory(JpgFolder);
            Directory.CreateDirectory(Generated);
            Directory.CreateDirectory(ResourcesFolder);

            ExtractIfPresent(Source + "/Terrain001_4K-PNG.zip", PngFolder);
            ExtractIfPresent(Source + "/Terrain001_4K-JPG.zip", JpgFolder);
            AssetDatabase.Refresh();

            Texture2D heightTexture = ImportHeightmap();
            if (heightTexture == null)
                throw new InvalidOperationException("Terrain001_4K.exr could not be imported as a readable texture.");

            const int resolution = 1025; // Mobile/WebGL-friendly terrain density from the 4K source.
            const float worldSize = 5000f;
            const float maxHeight = 2000f;

            int texWidth = heightTexture.width;
            int texHeight = heightTexture.height;
            if (texWidth < 2 || texHeight < 2)
                throw new InvalidOperationException("The EXR heightmap has invalid dimensions.");

            float min = float.PositiveInfinity;
            float max = float.NegativeInfinity;
            float[,] raw = new float[resolution, resolution];

            for (int y = 0; y < resolution; y++)
            for (int x = 0; x < resolution; x++)
            {
                float u = x / (float)(resolution - 1);
                float v = y / (float)(resolution - 1);
                float value = heightTexture.GetPixelBilinear(u, v).r;
                if (float.IsNaN(value) || float.IsInfinity(value)) value = 0f;
                raw[y, x] = value;
                if (value < min) min = value;
                if (value > max) max = value;
            }

            float range = Mathf.Max(0.00001f, max - min);
            float[,] heights = new float[resolution, resolution];
            for (int y = 0; y < resolution; y++)
            for (int x = 0; x < resolution; x++)
                heights[y, x] = Mathf.Clamp01((raw[y, x] - min) / range);

            // Create level, playable areas for the central settlement and initial player spawn.
            int center = (resolution - 1) / 2;
            float townLevel = heights[center, center];
            int spawnX = Mathf.RoundToInt(((-300f + worldSize * 0.5f) / worldSize) * (resolution - 1));
            int spawnY = Mathf.RoundToInt(((-300f + worldSize * 0.5f) / worldSize) * (resolution - 1));
            float spawnLevel = heights[Mathf.Clamp(spawnY, 0, resolution - 1), Mathf.Clamp(spawnX, 0, resolution - 1)];

            for (int y = 0; y < resolution; y++)
            for (int x = 0; x < resolution; x++)
            {
                float wx = (x / (float)(resolution - 1) - 0.5f) * worldSize;
                float wz = (y / (float)(resolution - 1) - 0.5f) * worldSize;
                float townBlend = 1f - SmoothStep(170f, 300f, Mathf.Sqrt(wx * wx + wz * wz));
                float dx = wx + 300f;
                float dz = wz + 300f;
                float spawnBlend = 1f - SmoothStep(45f, 90f, Mathf.Sqrt(dx * dx + dz * dz));
                heights[y, x] = Mathf.Lerp(heights[y, x], townLevel, townBlend);
                heights[y, x] = Mathf.Lerp(heights[y, x], spawnLevel, spawnBlend);
            }

            TerrainData data = AssetDatabase.LoadAssetAtPath<TerrainData>(TerrainDataPath);
            if (data == null)
            {
                data = new TerrainData();
                AssetDatabase.CreateAsset(data, TerrainDataPath);
            }

            data.heightmapResolution = resolution;
            data.size = new Vector3(worldSize, maxHeight, worldSize);
            data.SetHeights(0, 0, heights);
            data.baseMapResolution = 1024;

            string colorPath = FindColorTexture();
            if (!string.IsNullOrEmpty(colorPath))
            {
                AssetDatabase.ImportAsset(colorPath, ImportAssetOptions.ForceSynchronousImport);
                Texture2D color = AssetDatabase.LoadAssetAtPath<Texture2D>(colorPath);
                if (color != null)
                {
                    string layerPath = Generated + "/Terrain001_Color.terrainlayer";
                    TerrainLayer layer = AssetDatabase.LoadAssetAtPath<TerrainLayer>(layerPath);
                    if (layer == null)
                    {
                        layer = new TerrainLayer();
                        AssetDatabase.CreateAsset(layer, layerPath);
                    }
                    layer.diffuseTexture = color;
                    layer.tileSize = new Vector2(worldSize, worldSize);
                    layer.tileOffset = Vector2.zero;
                    EditorUtility.SetDirty(layer);
                    data.terrainLayers = new[] { layer };
                }
            }

            Shader terrainShader = Shader.Find("Universal Render Pipeline/Terrain/Lit");
            if (terrainShader != null)
            {
                Material material = AssetDatabase.LoadAssetAtPath<Material>(TerrainMaterialPath);
                if (material == null)
                {
                    material = new Material(terrainShader);
                    material.name = "Terrain001 URP Terrain";
                    AssetDatabase.CreateAsset(material, TerrainMaterialPath);
                }
                else material.shader = terrainShader;
                EditorUtility.SetDirty(material);
            }

            EditorUtility.SetDirty(data);
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            Debug.Log("HERO STRIKE Terrain001 ready: editable Unity Terrain, 5,000 x 5,000 m, 2,000 m height range, 1025 heightmap resolution. Heightmap source: Terrain001_4K.exr. Color map: " + (colorPath ?? "not found; default terrain layer will be used") + ".");
        }

        private static Texture2D ImportHeightmap()
        {
            if (!File.Exists(HeightmapPath)) return null;
            AssetDatabase.ImportAsset(HeightmapPath, ImportAssetOptions.ForceSynchronousImport);
            TextureImporter importer = AssetImporter.GetAtPath(HeightmapPath) as TextureImporter;
            if (importer != null)
            {
                importer.textureType = TextureImporterType.Default;
                importer.sRGBTexture = false;
                importer.isReadable = true;
                importer.mipmapEnabled = false;
                importer.textureCompression = TextureImporterCompression.Uncompressed;
                importer.maxTextureSize = 4096;
                importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(HeightmapPath);
        }

        private static string FindColorTexture()
        {
            string[] files = Directory.GetFiles(PngFolder, "*.*", SearchOption.AllDirectories)
                .Where(IsImage).ToArray();
            string selected = files.FirstOrDefault(f =>
                Path.GetFileName(f).IndexOf("Color", StringComparison.OrdinalIgnoreCase) >= 0 ||
                Path.GetFileName(f).IndexOf("Albedo", StringComparison.OrdinalIgnoreCase) >= 0 ||
                Path.GetFileName(f).IndexOf("BaseColor", StringComparison.OrdinalIgnoreCase) >= 0);

            if (string.IsNullOrEmpty(selected))
                selected = Directory.GetFiles(JpgFolder, "*.*", SearchOption.AllDirectories)
                    .Where(IsImage)
                    .FirstOrDefault(f => Path.GetFileName(f).IndexOf("Color", StringComparison.OrdinalIgnoreCase) >= 0 ||
                                         Path.GetFileName(f).IndexOf("Albedo", StringComparison.OrdinalIgnoreCase) >= 0);
            return string.IsNullOrEmpty(selected) ? null : selected.Replace("\\", "/");
        }

        private static bool IsImage(string path)
        {
            string ext = Path.GetExtension(path).ToLowerInvariant();
            return ext == ".png" || ext == ".jpg" || ext == ".jpeg" || ext == ".tif" || ext == ".tiff";
        }

        private static void ExtractIfPresent(string zipPath, string destination)
        {
            if (!File.Exists(zipPath)) return;
            if (Directory.GetFiles(destination, "*.*", SearchOption.AllDirectories).Length > 0) return;

            using (FileStream stream = File.OpenRead(zipPath))
            using (ZipArchive archive = new ZipArchive(stream, ZipArchiveMode.Read))
            {
                string root = Path.GetFullPath(destination) + Path.DirectorySeparatorChar;
                foreach (ZipArchiveEntry entry in archive.Entries)
                {
                    if (string.IsNullOrEmpty(entry.Name)) continue;
                    string target = Path.GetFullPath(Path.Combine(destination, entry.FullName));
                    if (!target.StartsWith(root, StringComparison.OrdinalIgnoreCase)) continue;
                    Directory.CreateDirectory(Path.GetDirectoryName(target));
                    using (Stream input = entry.Open())
                    using (FileStream output = new FileStream(target, FileMode.Create, FileAccess.Write))
                        input.CopyTo(output);
                }
            }
        }

        private static float SmoothStep(float edge0, float edge1, float value)
        {
            float t = Mathf.Clamp01((value - edge0) / (edge1 - edge0));
            return t * t * (3f - 2f * t);
        }
    }
}
#endif
