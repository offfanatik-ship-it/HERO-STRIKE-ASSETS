using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace HeroStrike
{
    public sealed class GameBootstrap : MonoBehaviour
    {
        public static GameBootstrap Instance { get; private set; }
        public Transform Player { get; private set; }
        public BattleRoyaleSystem BattleRoyale { get; private set; }

        private const float WorldHalfSize = 2500f;
#if UNITY_WEBGL && !UNITY_EDITOR
        // Lower scene density keeps the first browser build responsive on Android phones.
        private const int TerrainResolution = 65;
        private const int BotCount = 8;
        private const int LootCount = 24;
        private const int TreeCount = 55;
#else
        private const int TerrainResolution = 81;
        private const int BotCount = 12;
        private const int LootCount = 36;
        private const int TreeCount = 90;
#endif
        private const float TerrainMaxHeight = 42f;
        private float dustGroundHeight;
        private Bounds activeMapBounds;
        private bool hasActiveMapBounds;
        private static readonly Dictionary<Color, Material> MaterialCache = new Dictionary<Color, Material>();
        private static Material runtimeLitTemplate;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void CreateRuntime()
        {
            if (FindFirstObjectByType<GameBootstrap>() != null) return;
            new GameObject("HERO STRIKE Runtime").AddComponent<GameBootstrap>();
        }

        private void Awake()
        {
            if (Instance != null && Instance != this) { Destroy(gameObject); return; }
            Instance = this;
            DontDestroyOnLoad(gameObject);
            gameObject.AddComponent<MainMenuController>();
        }

        private bool matchStarted;

        public void StartGame()
        {
            if (matchStarted) return;
            matchStarted = true;
            StartCoroutine(LoadGoldenPavilionAndBuildWorld());
        }

        private System.Collections.IEnumerator LoadGoldenPavilionAndBuildWorld()
        {
            const string mapSceneName = "GoldenPavilion";
            Scene mapScene = SceneManager.GetSceneByName(mapSceneName);
            if (!mapScene.isLoaded)
            {
                AsyncOperation loadOperation = null;
                try
                {
                    loadOperation = SceneManager.LoadSceneAsync(mapSceneName, LoadSceneMode.Additive);
                }
                catch (System.Exception exception)
                {
                    Debug.LogWarning("HERO STRIKE: Golden Pavilion scene could not be loaded: " + exception.Message);
                }

                if (loadOperation == null)
                {
                    Debug.LogWarning("HERO STRIKE: Golden Pavilion is not in Build Settings. Using the procedural fallback map.");
                    matchStarted = false;
                    BuildProceduralWorld();
                    yield break;
                }

                yield return loadOperation;
                mapScene = SceneManager.GetSceneByName(mapSceneName);
            }

            if (!mapScene.IsValid() || !mapScene.isLoaded)
            {
                Debug.LogError("HERO STRIKE: Golden Pavilion scene did not finish loading. Using the procedural fallback map.");
                matchStarted = false;
                BuildProceduralWorld();
                yield break;
            }

            SceneManager.SetActiveScene(mapScene);
            foreach (GameObject root in mapScene.GetRootGameObjects())
            {
                foreach (Camera mapCamera in root.GetComponentsInChildren<Camera>(true))
                    mapCamera.enabled = false;
                foreach (AudioListener listener in root.GetComponentsInChildren<AudioListener>(true))
                    listener.enabled = false;
            }

            // Imported FBX colliders and scene transforms must be registered before spawn raycasts.
            Physics.SyncTransforms();
            BuildGoldenPavilionWorld(mapScene);
        }

        private void BuildGoldenPavilionWorld(Scene mapScene)
        {
            Random.InitState(20261225);
            List<Renderer> mapRenderers = new List<Renderer>();
            foreach (GameObject root in mapScene.GetRootGameObjects())
                mapRenderers.AddRange(root.GetComponentsInChildren<Renderer>(true));

            bool hasBounds = false;
            Bounds bounds = new Bounds(Vector3.zero, Vector3.one);
            foreach (Renderer mapRenderer in mapRenderers)
            {
                if (mapRenderer == null || !mapRenderer.enabled || !mapRenderer.gameObject.activeInHierarchy)
                    continue;
                if (!hasBounds) { bounds = mapRenderer.bounds; hasBounds = true; }
                else bounds.Encapsulate(mapRenderer.bounds);
            }

            if (!hasBounds)
            {
                Debug.LogError("HERO STRIKE: Golden Pavilion scene contains no visible renderers. Using procedural fallback.");
                matchStarted = false;
                BuildProceduralWorld();
                return;
            }

            activeMapBounds = bounds;
            hasActiveMapBounds = true;
            Vector3 spawnGround = FindMapGroundPoint(bounds, bounds.center);
            dustGroundHeight = spawnGround.y;
            Debug.Log("HERO STRIKE: Golden Pavilion loaded. World bounds: " + bounds + "; player spawn: " + spawnGround);

            var player = GameObject.CreatePrimitive(PrimitiveType.Capsule);
            player.name = "Player - Vanguard";
            player.transform.position = spawnGround + Vector3.up * 1.1f;
            player.GetComponent<Renderer>().material = MakeMat(new Color(.10f, .55f, .92f));
            Destroy(player.GetComponent<CapsuleCollider>());
            var controller = player.AddComponent<CharacterController>();
            controller.height = 1.8f;
            controller.radius = .38f;
            controller.center = new Vector3(0f, .9f, 0f);
            controller.skinWidth = .08f;
            controller.stepOffset = .3f;
            controller.slopeLimit = 50f;
            Player = player.transform;

            var camObj = new GameObject("Third Person Camera");
            var cam = camObj.AddComponent<Camera>();
            cam.fieldOfView = 72f;
            cam.nearClipPlane = .05f;
            cam.farClipPlane = 1000f;
            cam.allowHDR = false;
            cam.allowMSAA = false;
            cam.depth = 0;
            camObj.tag = "MainCamera";
            player.AddComponent<BRPlayer>();
            player.AddComponent<BRCombatSystem>();
            var motor = player.AddComponent<PlayerMotor>();
            motor.Initialize(cam.transform);

            float spawnRadius = Mathf.Clamp(Mathf.Min(bounds.extents.x, bounds.extents.z) * .28f, 8f, 35f);
            for (int i = 0; i < BotCount; i++)
            {
                float angle = (i / (float)Mathf.Max(1, BotCount)) * Mathf.PI * 2f;
                Vector3 candidate = spawnGround + new Vector3(Mathf.Cos(angle) * spawnRadius, 0f, Mathf.Sin(angle) * spawnRadius);
                Vector3 botGround = FindMapGroundPoint(bounds, candidate);
                CreateBot(botGround + Vector3.up, i);
            }

            var battleRoyaleObject = new GameObject("Battle Royale Match System");
            BattleRoyale = battleRoyaleObject.AddComponent<BattleRoyaleSystem>();
            CreateLoot();
            CreateHudHint();
            StartCoroutine(StartMatchWhenPlayersRegister());
        }

        private Vector3 FindMapGroundPoint(Bounds bounds, Vector3 preferred)
        {
            float[] offsets = { 0f, .10f, -.10f, .20f, -.20f, .30f, -.30f, .40f, -.40f };
            float castHeight = bounds.max.y + Mathf.Max(80f, bounds.size.y + 40f);
            float castDistance = Mathf.Max(500f, bounds.size.y + 500f);

            foreach (float zOffset in offsets)
            foreach (float xOffset in offsets)
            {
                Vector3 candidate = new Vector3(
                    preferred.x + xOffset * bounds.extents.x,
                    castHeight,
                    preferred.z + zOffset * bounds.extents.z);

                if (!Physics.Raycast(candidate, Vector3.down, out RaycastHit hit, castDistance, ~0, QueryTriggerInteraction.Ignore))
                    continue;
                if (hit.normal.y < .55f) continue;

                string colliderName = hit.collider.name.ToLowerInvariant();
                if (colliderName.Contains("water") || colliderName.Contains("pond") ||
                    colliderName.Contains("leaf") || colliderName.Contains("card"))
                    continue;

                return hit.point;
            }

            Debug.LogWarning("HERO STRIKE: No walkable Golden Pavilion surface was found by raycast; using the scene bounds floor.");
            return new Vector3(preferred.x, bounds.min.y, preferred.z);
        }

        private void BuildProceduralWorld()
        {
            hasActiveMapBounds = false;
            Random.InitState(20261224);
            RenderSettings.ambientLight = new Color(.48f, .52f, .58f);
            RenderSettings.fog = true;
            RenderSettings.fogColor = new Color(.55f, .62f, .68f);
            RenderSettings.fogDensity = .00045f;

            var sun = new GameObject("Sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.intensity = 1.15f;
            sun.transform.rotation = Quaternion.Euler(48f, -32f, 0f);

            CreateTerrain();
            BuildTown();
            BuildCover();

            var player = GameObject.CreatePrimitive(PrimitiveType.Capsule);
            player.name = "Player - Vanguard";
            player.transform.position = new Vector3(-320f, dustGroundHeight + 1.1f, -320f);
            player.GetComponent<Renderer>().material = MakeMat(new Color(.10f, .55f, .92f));
            Destroy(player.GetComponent<CapsuleCollider>());
            var controller = player.AddComponent<CharacterController>();
            controller.height = 1.8f;
            controller.radius = .38f;
            controller.center = new Vector3(0f, .9f, 0f);
            controller.skinWidth = .08f;
            controller.stepOffset = .3f;
            controller.slopeLimit = 50f;
            Player = player.transform;

            var camObj = new GameObject("Third Person Camera");
            var cam = camObj.AddComponent<Camera>();
            cam.fieldOfView = 72f;
            cam.nearClipPlane = .05f;
            cam.farClipPlane = 1000f;
            cam.allowHDR = false;
            cam.allowMSAA = false;
            cam.depth = 0;
            camObj.tag = "MainCamera";
            player.AddComponent<BRPlayer>();
            player.AddComponent<BRCombatSystem>();
            var motor = player.AddComponent<PlayerMotor>();
            motor.Initialize(cam.transform);

            for (int i = 0; i < BotCount; i++)
            {
                Vector3 p = new Vector3(Random.Range(-360f, 360f), dustGroundHeight + 1f, Random.Range(-360f, 360f));
                if (Vector3.Distance(p, player.transform.position) < 95f) p += Vector3.forward * 150f;
                CreateBot(p, i);
            }

            var battleRoyaleObject = new GameObject("Battle Royale Match System");
            BattleRoyale = battleRoyaleObject.AddComponent<BattleRoyaleSystem>();
            CreateLoot();
            CreateHudHint();
            StartCoroutine(StartMatchWhenPlayersRegister());
        }

        private void CreateTerrain()
        {
            // Use the built-in lightweight procedural terrain; no external map assets are required.
            GameObject terrain = new GameObject("Battle Island - Procedural Terrain 5km");
            MeshFilter filter = terrain.AddComponent<MeshFilter>();
            MeshRenderer renderer = terrain.AddComponent<MeshRenderer>();
            MeshCollider collider = terrain.AddComponent<MeshCollider>();

            int side = TerrainResolution;
            Vector3[] vertices = new Vector3[side * side];
            Vector2[] uv = new Vector2[vertices.Length];
            int[] triangles = new int[(side - 1) * (side - 1) * 6];

            for (int z = 0; z < side; z++)
            for (int x = 0; x < side; x++)
            {
                float worldX = -WorldHalfSize + (x / (float)(side - 1)) * WorldHalfSize * 2f;
                float worldZ = -WorldHalfSize + (z / (float)(side - 1)) * WorldHalfSize * 2f;
                int index = z * side + x;
                vertices[index] = new Vector3(worldX, TerrainHeight(worldX, worldZ), worldZ);
                uv[index] = new Vector2(x / (float)(side - 1) * 16f, z / (float)(side - 1) * 16f);
            }

            int t = 0;
            for (int z = 0; z < side - 1; z++)
            for (int x = 0; x < side - 1; x++)
            {
                int i = z * side + x;
                triangles[t++] = i;
                triangles[t++] = i + side;
                triangles[t++] = i + 1;
                triangles[t++] = i + 1;
                triangles[t++] = i + side;
                triangles[t++] = i + side + 1;
            }

            Mesh mesh = new Mesh { name = "Procedural Island Terrain" };
            mesh.indexFormat = vertices.Length > 65535
                ? UnityEngine.Rendering.IndexFormat.UInt32
                : UnityEngine.Rendering.IndexFormat.UInt16;
            mesh.vertices = vertices;
            mesh.uv = uv;
            mesh.triangles = triangles;
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            filter.sharedMesh = mesh;
            collider.sharedMesh = mesh;
            renderer.sharedMaterial = MakeMat(new Color(.25f, .34f, .20f));
            terrain.isStatic = true;
        }

        private float TerrainHeight(float x, float z)
        {
            float broad = Mathf.PerlinNoise((x + 1400f) * .00115f, (z + 900f) * .00115f);
            float detail = Mathf.PerlinNoise((x - 310f) * .0042f, (z + 170f) * .0042f);
            float hills = (broad - .48f) * TerrainMaxHeight + (detail - .5f) * 5.5f;

            // Keep the central settlement and player start area gently playable.
            float townFlat = 1f - Mathf.SmoothStep(170f, 340f, new Vector2(x, z).magnitude);
            float spawnDistance = Vector2.Distance(new Vector2(x, z), new Vector2(-300f, -300f));
            float spawnFlat = 1f - Mathf.SmoothStep(45f, 100f, spawnDistance);
            float flatten = Mathf.Clamp01(Mathf.Max(townFlat, spawnFlat));
            return Mathf.Lerp(hills, 0f, flatten);
        }

        private void CreateLoot()
        {
            for (int i = 0; i < LootCount; i++)
            {
                Vector3 position;
                if (hasActiveMapBounds)
                {
                    float x = Random.Range(activeMapBounds.min.x + activeMapBounds.size.x * .12f, activeMapBounds.max.x - activeMapBounds.size.x * .12f);
                    float z = Random.Range(activeMapBounds.min.z + activeMapBounds.size.z * .12f, activeMapBounds.max.z - activeMapBounds.size.z * .12f);
                    Vector3 ground = FindMapGroundPoint(activeMapBounds, new Vector3(x, 0f, z));
                    position = ground + Vector3.up * .7f;
                }
                else
                {
                    position = new Vector3(Random.Range(-390f, 390f), dustGroundHeight + .7f, Random.Range(-390f, 390f));
                }
                GameObject pickup = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                pickup.name = "Loot Pickup " + (i + 1);
                pickup.transform.position = position;
                pickup.transform.localScale = Vector3.one * 1.1f;
                pickup.GetComponent<Collider>().isTrigger = true;
                BRLootPickup loot = pickup.AddComponent<BRLootPickup>();
                int kind = i % 3;
                loot.ItemType = kind == 0 ? BRItemType.Ammo : kind == 1 ? BRItemType.Medkit : BRItemType.Armor;
                loot.Amount = kind == 0 ? 30 : kind == 1 ? 1 : 25;
                pickup.GetComponent<Renderer>().material = MakeMat(kind == 0 ? new Color(1f, .75f, .12f) : kind == 1 ? new Color(.15f, .9f, .25f) : new Color(.15f, .65f, 1f));
            }
        }

        private System.Collections.IEnumerator StartMatchWhenPlayersRegister()
        {
            yield return null;
            yield return null;
            BattleRoyale.StartMatch();
        }

        private void BuildTown()
        {
            // First browser map: a compact, sand-colored Dust District arena.
            // The broad island remains as the surrounding world, while combat takes
            // place on this flat, readable 900 m x 900 m urban blockout.
            dustGroundHeight = TerrainHeight(0f, 0f);


            Color sandstone = new Color(.69f, .57f, .40f);
            Color darkStone = new Color(.42f, .37f, .30f);
            Color plaster = new Color(.78f, .68f, .51f);
            Color shadowStone = new Color(.31f, .30f, .28f);

            // Perimeter walls create a clear arena boundary without closing the lanes.
            CreateDustBlock("Dust District Outer West Wall", new Vector3(-438f, 0f, 0f), new Vector3(12f, 15f, 876f), darkStone);
            CreateDustBlock("Dust District Outer East Wall", new Vector3(438f, 0f, 0f), new Vector3(12f, 15f, 876f), darkStone);
            CreateDustBlock("Dust District Outer North Wall", new Vector3(0f, 0f, 438f), new Vector3(876f, 15f, 12f), darkStone);
            CreateDustBlock("Dust District Outer South Wall", new Vector3(0f, 0f, -438f), new Vector3(876f, 15f, 12f), darkStone);

            // A-site courtyard and surrounding low-rise sandstone buildings.
            CreateDustBlock("A Site - Main Building", new Vector3(-285f, 0f, -245f), new Vector3(125f, 24f, 92f), sandstone);
            CreateDustBlock("A Site - Back Building", new Vector3(-120f, 0f, -330f), new Vector3(92f, 18f, 76f), plaster);
            CreateDustBlock("A Site - Long Cover Wall", new Vector3(-235f, 0f, -125f), new Vector3(150f, 7f, 10f), darkStone);
            CreateDustBlock("A Site - Corner Cover", new Vector3(-365f, 0f, -155f), new Vector3(10f, 6f, 72f), shadowStone);

            // B-site courtyard, market block and a narrow approach lane.
            CreateDustBlock("B Site - Market Building", new Vector3(285f, 0f, 245f), new Vector3(125f, 22f, 100f), plaster);
            CreateDustBlock("B Site - Rear Building", new Vector3(115f, 0f, 335f), new Vector3(100f, 18f, 70f), sandstone);
            CreateDustBlock("B Site - Site Divider", new Vector3(240f, 0f, 105f), new Vector3(10f, 7f, 150f), darkStone);
            CreateDustBlock("B Site - Corner Cover", new Vector3(365f, 0f, 150f), new Vector3(10f, 6f, 76f), shadowStone);

            // Mid lane, central arch-like passage and opposing apartment blocks.
            CreateDustBlock("Mid - West Apartment", new Vector3(-270f, 0f, 135f), new Vector3(110f, 20f, 100f), plaster);
            CreateDustBlock("Mid - East Apartment", new Vector3(270f, 0f, -135f), new Vector3(110f, 20f, 100f), sandstone);
            CreateDustBlock("Mid - North Divider", new Vector3(0f, 0f, 285f), new Vector3(150f, 8f, 12f), darkStone);
            CreateDustBlock("Mid - South Divider", new Vector3(0f, 0f, -285f), new Vector3(150f, 8f, 12f), darkStone);
            CreateDustBlock("Mid - Central Cover", new Vector3(0f, 0f, 0f), new Vector3(54f, 5f, 18f), shadowStone);
            CreateDustBlock("Mid - West Lane Wall", new Vector3(-125f, 0f, 0f), new Vector3(12f, 9f, 180f), darkStone);
            CreateDustBlock("Mid - East Lane Wall", new Vector3(125f, 0f, 0f), new Vector3(12f, 9f, 180f), darkStone);

            // Short walls and door-side cover make the lanes playable for the current bots.
            CreateDustBlock("Dust Cover 01", new Vector3(-355f, 0f, 35f), new Vector3(48f, 5f, 10f), shadowStone);
            CreateDustBlock("Dust Cover 02", new Vector3(-185f, 0f, 285f), new Vector3(10f, 5f, 48f), darkStone);
            CreateDustBlock("Dust Cover 03", new Vector3(355f, 0f, -35f), new Vector3(48f, 5f, 10f), shadowStone);
            CreateDustBlock("Dust Cover 04", new Vector3(185f, 0f, -285f), new Vector3(10f, 5f, 48f), darkStone);
        }

        private void BuildCover()
        {
            Color crateColor = new Color(.43f, .29f, .16f);
            Color barrelColor = new Color(.32f, .34f, .31f);

            Vector3[] cratePositions =
            {
                new Vector3(-340f, 0f, -300f), new Vector3(-315f, 0f, -300f),
                new Vector3(-175f, 0f, -190f), new Vector3(-150f, 0f, -190f),
                new Vector3(330f, 0f, 300f), new Vector3(305f, 0f, 300f),
                new Vector3(175f, 0f, 190f), new Vector3(150f, 0f, 190f),
                new Vector3(-55f, 0f, 210f), new Vector3(55f, 0f, -210f),
                new Vector3(-360f, 0f, 230f), new Vector3(360f, 0f, -230f)
            };

            for (int i = 0; i < cratePositions.Length; i++)
            {
                float size = i % 3 == 0 ? 8f : 6f;
                CreateDustBlock("Dust Supply Crate " + (i + 1), cratePositions[i],
                    new Vector3(size, size, size), crateColor);
            }

            Vector3[] barrelPositions =
            {
                new Vector3(-300f, 0f, -175f), new Vector3(-285f, 0f, -175f),
                new Vector3(300f, 0f, 175f), new Vector3(285f, 0f, 175f),
                new Vector3(-70f, 0f, 75f), new Vector3(70f, 0f, -75f)
            };

            for (int i = 0; i < barrelPositions.Length; i++)
            {
                GameObject barrel = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
                barrel.name = "Dust District Barrel " + (i + 1);
                barrel.transform.position = new Vector3(barrelPositions[i].x, dustGroundHeight + 2.2f, barrelPositions[i].z);
                barrel.transform.localScale = new Vector3(2.2f, 2.2f, 2.2f);
                barrel.GetComponent<Renderer>().material = MakeMat(barrelColor);
                barrel.isStatic = true;
            }
        }

        private void CreateDustBlock(string objectName, Vector3 groundPosition, Vector3 size, Color color)
        {
            GameObject block = GameObject.CreatePrimitive(PrimitiveType.Cube);
            block.name = objectName;
            block.transform.position = new Vector3(groundPosition.x, dustGroundHeight + size.y * .5f, groundPosition.z);
            block.transform.localScale = size;
            block.GetComponent<Renderer>().material = MakeMat(color);
            block.isStatic = true;
        }

        private void CreateBot(Vector3 position, int index)
        {
            var bot = GameObject.CreatePrimitive(PrimitiveType.Capsule);
            bot.name = "Combatant Bot " + (index + 1);
            bot.transform.position = position;
            bot.GetComponent<Renderer>().material = MakeMat(new Color(.78f, .19f, .16f));
            bot.AddComponent<BRPlayer>();
            bot.AddComponent<BRCombatSystem>();
            bot.AddComponent<BotAgent>();
        }

        private void CreateHudHint()
        {
            var hud = new GameObject("HERO STRIKE HUD");
            hud.AddComponent<RuntimeHud>();
        }

        public static Material MakeMat(Color color)
        {
            if (MaterialCache.TryGetValue(color, out Material cached) && cached != null)
                return cached;

            bool urpActive = GraphicsSettings.currentRenderPipeline != null;
            Material template = null;

            if (urpActive)
            {
                if (runtimeLitTemplate == null)
                    runtimeLitTemplate = Resources.Load<Material>("HeroStrikeLit");

                template = runtimeLitTemplate;
            }

            Shader shader = template != null
                ? template.shader
                : Shader.Find(urpActive ? "Universal Render Pipeline/Lit" : "Standard");

            if (shader == null)
            {
                Debug.LogError(
                    "HERO STRIKE: required shader is missing. Active pipeline: " +
                    (urpActive ? "Scriptable Render Pipeline (expected URP)" : "Built-in") +
                    ". Verify the URP asset and the Resources/HeroStrikeLit.mat asset.");
                return null;
            }

            Material material = template != null ? new Material(template) : new Material(shader);
            material.name = "HERO STRIKE Runtime Material";
            material.color = color;
            MaterialCache[color] = material;
            return material;
        }
    }
}
