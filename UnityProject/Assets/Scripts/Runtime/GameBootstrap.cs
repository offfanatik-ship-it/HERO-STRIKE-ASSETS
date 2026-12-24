using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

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
        private Terrain activeTerrain;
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
            BuildWorld();
        }

        private void BuildWorld()
        {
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
            player.transform.position = new Vector3(-300f, TerrainHeight(-300f, -300f) + 1.1f, -300f);
            player.GetComponent<Renderer>().material = MakeMat(new Color(.10f, .55f, .92f));
            Destroy(player.GetComponent<CapsuleCollider>());
            var controller = player.AddComponent<CharacterController>();
            controller.height = 1.8f;
            controller.radius = .38f;
            controller.center = new Vector3(0f, .9f, 0f);
            Player = player.transform;

            var camObj = new GameObject("Third Person Camera");
            var cam = camObj.AddComponent<Camera>();
            cam.fieldOfView = 72f;
            cam.nearClipPlane = .05f;
            camObj.tag = "MainCamera";
            player.AddComponent<BRPlayer>();
            player.AddComponent<BRCombatSystem>();
            var motor = player.AddComponent<PlayerMotor>();
            motor.Initialize(cam.transform);

            for (int i = 0; i < BotCount; i++)
            {
                Vector3 p = new Vector3(Random.Range(-1900f, 1900f), 0f, Random.Range(-1900f, 1900f));
                if (Vector3.Distance(p, player.transform.position) < 100f) p += Vector3.forward * 180f;
                p.y = TerrainHeight(p.x, p.z) + 1f;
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
            // Prefer the editable TerrainData generated from ambientCG Terrain001.
            TerrainData sourceTerrain = Resources.Load<TerrainData>("Terrain001/Terrain001_Data");
            if (sourceTerrain != null)
            {
                GameObject terrainObject = Terrain.CreateTerrainGameObject(sourceTerrain);
                terrainObject.name = "Battle Island - Terrain001 5km Editable Terrain";
                terrainObject.transform.position = new Vector3(-WorldHalfSize, 0f, -WorldHalfSize);
                activeTerrain = terrainObject.GetComponent<Terrain>();
                activeTerrain.heightmapPixelError = 20f;
                activeTerrain.basemapDistance = 1500f;
                activeTerrain.drawInstanced = true;
                Material terrainMaterial = Resources.Load<Material>("Terrain001/Terrain001_Material");
                if (terrainMaterial != null)
                    activeTerrain.materialTemplate = terrainMaterial;
                terrainObject.isStatic = true;
                Debug.Log("HERO STRIKE: loaded editable Terrain001 5km x 5km Unity Terrain.");
                return;
            }

            Debug.LogWarning("HERO STRIKE: Terrain001 TerrainData is missing; using the lightweight procedural fallback terrain.");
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
            if (activeTerrain != null)
                return activeTerrain.SampleHeight(new Vector3(x, 0f, z));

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
                Vector3 position = new Vector3(Random.Range(-2200f, 2200f), 0f, Random.Range(-2200f, 2200f));
                position.y = TerrainHeight(position.x, position.z) + .7f;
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
            for (int x = -3; x <= 3; x++)
            for (int z = -3; z <= 3; z++)
            {
                if (Random.value < .28f) continue;
                Vector3 p = new Vector3(x * 42f + Random.Range(-8f, 8f), 0f, z * 42f + Random.Range(-8f, 8f));
                float height = Random.Range(8f, 16f);
                var building = GameObject.CreatePrimitive(PrimitiveType.Cube);
                building.name = "Town Building";
                building.transform.position = new Vector3(p.x, TerrainHeight(p.x, p.z) + height * .5f, p.z);
                building.transform.localScale = new Vector3(Random.Range(12f, 22f), height, Random.Range(12f, 22f));
                building.GetComponent<Renderer>().material = MakeMat(new Color(.36f, .38f, .42f));
                building.isStatic = true;
            }
        }

        private void BuildCover()
        {
            for (int i = 0; i < TreeCount; i++)
            {
                Vector3 p = new Vector3(Random.Range(-2350f, 2350f), 0f, Random.Range(-2350f, 2350f));
                if (Vector3.Distance(p, Vector3.zero) < 100f) continue;
                float ground = TerrainHeight(p.x, p.z);
                var tree = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
                tree.name = "Forest Tree Trunk";
                tree.transform.position = p + Vector3.up * (ground + 2.4f);
                tree.transform.localScale = new Vector3(.65f, 2.4f, .65f);
                tree.GetComponent<Renderer>().material = MakeMat(new Color(.22f, .13f, .08f));
                tree.isStatic = true;

                var crown = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                crown.name = "Tree Crown";
                crown.transform.position = p + Vector3.up * (ground + 5.4f);
                crown.transform.localScale = Vector3.one * 5.5f;
                crown.GetComponent<Renderer>().material = MakeMat(new Color(.10f, .28f, .12f));
                Destroy(crown.GetComponent<Collider>());
                crown.isStatic = true;
            }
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
