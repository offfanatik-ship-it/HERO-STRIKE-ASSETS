using UnityEngine;

namespace HeroStrike
{
    public sealed class MainMenuController : MonoBehaviour
    {
        private Camera menuCamera;
        private GameObject menuRoot;
        private GUIStyle titleStyle, subtitleStyle, buttonStyle, smallStyle;
        private Texture2D panelTexture, buttonTexture;
        private bool settingsOpen;
        private bool exitPromptOpen;
        private float savedVolume = 0.8f;

        private void Start()
        {
            savedVolume = PlayerPrefs.GetFloat("HeroStrike.Volume", 0.8f);
            BuildMenuBackdrop();
        }

        private void BuildMenuBackdrop()
        {
            menuRoot = new GameObject("HERO STRIKE Main Menu Backdrop");
            menuCamera = new GameObject("Main Menu Camera").AddComponent<Camera>();
            menuCamera.transform.SetParent(menuRoot.transform);
            menuCamera.transform.position = new Vector3(0f, 3.2f, -13f);
            menuCamera.transform.LookAt(new Vector3(0f, 2.2f, 0f));
            menuCamera.fieldOfView = 42f;
            menuCamera.clearFlags = CameraClearFlags.SolidColor;
            menuCamera.backgroundColor = new Color(.018f, .035f, .075f);
            menuCamera.depth = 10;
            menuCamera.tag = "MainCamera";

            RenderSettings.ambientLight = new Color(.22f, .28f, .42f);
            var key = new GameObject("Menu Blue Key Light").AddComponent<Light>();
            key.transform.SetParent(menuRoot.transform);
            key.type = LightType.Directional;
            key.intensity = 1.35f;
            key.color = new Color(.42f, .68f, 1f);
            key.transform.rotation = Quaternion.Euler(35f, -25f, 0f);

            var rim = new GameObject("Menu Violet Rim Light").AddComponent<Light>();
            rim.transform.SetParent(menuRoot.transform);
            rim.type = LightType.Point;
            rim.intensity = 65f;
            rim.range = 18f;
            rim.color = new Color(.28f, .12f, 1f);
            rim.transform.position = new Vector3(4f, 4f, 2f);

            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.name = "Menu Reflective Floor";
            floor.transform.SetParent(menuRoot.transform);
            floor.transform.position = new Vector3(0f, -.1f, 0f);
            floor.transform.localScale = new Vector3(2.5f, 1f, 2.5f);
            floor.GetComponent<Renderer>().material = GameBootstrap.MakeMat(new Color(.025f, .045f, .09f));

            var hero = GameObject.CreatePrimitive(PrimitiveType.Capsule);
            hero.name = "Menu Hero Silhouette";
            hero.transform.SetParent(menuRoot.transform);
            hero.transform.position = new Vector3(1.7f, 2.15f, 0f);
            hero.transform.localScale = new Vector3(1.05f, 2.15f, .82f);
            hero.GetComponent<Renderer>().material = GameBootstrap.MakeMat(new Color(.045f, .09f, .18f));

            var chest = GameObject.CreatePrimitive(PrimitiveType.Cube);
            chest.name = "Hero Chest Armor";
            chest.transform.SetParent(menuRoot.transform);
            chest.transform.position = new Vector3(1.7f, 2.25f, -.02f);
            chest.transform.localScale = new Vector3(1.12f, .72f, .72f);
            chest.GetComponent<Renderer>().material = GameBootstrap.MakeMat(new Color(.08f, .28f, .52f));
            Destroy(chest.GetComponent<Collider>());

            for (int i = 0; i < 7; i++)
            {
                var shard = GameObject.CreatePrimitive(PrimitiveType.Cube);
                shard.name = "Menu Neon Architecture";
                shard.transform.SetParent(menuRoot.transform);
                shard.transform.position = new Vector3(-6.5f + i * 2.15f, .3f + (i % 3) * .55f, 3.5f);
                shard.transform.localScale = new Vector3(.12f, 5f + (i % 3), .16f);
                shard.GetComponent<Renderer>().material = GameBootstrap.MakeMat(new Color(.035f, .16f, .34f));
                Destroy(shard.GetComponent<Collider>());
            }
        }

        private void EnsureStyles()
        {
            if (titleStyle != null) return;
            titleStyle = new GUIStyle(GUI.skin.label) {
                fontSize = Mathf.Clamp(Screen.width / 17, 28, 58),
                fontStyle = FontStyle.Bold,
                alignment = TextAnchor.MiddleLeft,
                normal = { textColor = Color.white }
            };
            subtitleStyle = new GUIStyle(GUI.skin.label) {
                fontSize = Mathf.Clamp(Screen.width / 48, 11, 18),
                fontStyle = FontStyle.Bold,
                alignment = TextAnchor.MiddleLeft,
                normal = { textColor = new Color(.25f, .75f, 1f) }
            };
            buttonStyle = new GUIStyle(GUI.skin.button) {
                fontSize = Mathf.Clamp(Screen.width / 28, 16, 25),
                fontStyle = FontStyle.Bold,
                alignment = TextAnchor.MiddleCenter,
                normal = { textColor = Color.white },
                hover = { textColor = new Color(.35f, .85f, 1f) },
                active = { textColor = Color.cyan }
            };
            smallStyle = new GUIStyle(GUI.skin.label) {
                fontSize = 14,
                alignment = TextAnchor.MiddleLeft,
                normal = { textColor = new Color(.65f, .76f, .9f) }
            };
        }

        private void OnGUI()
        {
            EnsureStyles();
            float w = Screen.width;
            float h = Screen.height;
            float scale = Mathf.Clamp(w / 430f, .78f, 1.35f);

            GUI.color = new Color(.015f, .035f, .08f, .78f);
            GUI.DrawTexture(new Rect(0, 0, w * .56f, h), Texture2D.whiteTexture);
            GUI.color = Color.white;

            float left = w * .075f;
            GUI.Label(new Rect(left, h * .12f, w * .7f, 64f * scale), "HERO STRIKE", titleStyle);
            GUI.Label(new Rect(left + 3f, h * .12f + 58f * scale, w * .65f, 28f * scale),
                "TACTICAL COMBAT  •  SURVIVE THE ARENA", subtitleStyle);

            if (settingsOpen)
            {
                DrawSettings(left, h, scale);
                return;
            }

            if (exitPromptOpen)
            {
                float messageY = h * .48f;
                GUI.Label(new Rect(left, messageY - 55f * scale, w * .78f, 70f * scale),
                    "ЧТОБЫ ВЫЙТИ, ЗАКРОЙТЕ ВКЛАДКУ БРАУЗЕРА", subtitleStyle);
                DrawButton(new Rect(left, messageY + 25f * scale, Mathf.Min(w * .55f, 330f * scale), 52f * scale),
                    "ПОНЯТНО", () => exitPromptOpen = false);
                return;
            }

            float bw = Mathf.Min(w * .55f, 330f * scale);
            float bh = Mathf.Clamp(h * .14f, 44f, 58f * scale);
            float gap = 13f * scale;
            float x = left;
            float y = Mathf.Min(h * .43f, h - (bh * 3f + gap * 2f) - 18f);
            DrawButton(new Rect(x, y, bw, bh), "ИГРАТЬ", () => {
                if (menuRoot != null) Destroy(menuRoot);
                if (menuCamera != null) Destroy(menuCamera.gameObject);
                enabled = false;
                GameBootstrap.Instance.StartGame();
            });
            DrawButton(new Rect(x, y + bh + gap, bw, bh), "НАСТРОЙКИ", () => settingsOpen = true);
#if UNITY_WEBGL && !UNITY_EDITOR
            DrawButton(new Rect(x, y + (bh + gap) * 2f, bw, bh), "ВЫХОД", () => exitPromptOpen = true);
#else
            DrawButton(new Rect(x, y + (bh + gap) * 2f, bw, bh), "ВЫХОД", () => Application.Quit());
#endif

#if UNITY_WEBGL && !UNITY_EDITOR
            GUI.Label(new Rect(left, h - 42f, w * .7f, 24f), "WEB BROWSER TEST  •  HERO STRIKE", smallStyle);
#else
            GUI.Label(new Rect(left, h - 42f, w * .7f, 24f), "ANDROID EDITION  •  HERO STRIKE 5V5", smallStyle);
#endif
        }

        private void DrawSettings(float left, float height, float scale)
        {
            float bw = Mathf.Min(Screen.width * .55f, 330f * scale);
            float y = height * .48f;
            GUI.Label(new Rect(left, y - 70f * scale, bw, 52f * scale), "НАСТРОЙКИ", titleStyle);
            GUI.Label(new Rect(left, y, bw, 28f), "ГРОМКОСТЬ", subtitleStyle);
            savedVolume = GUI.HorizontalSlider(new Rect(left, y + 42f * scale, bw, 28f), savedVolume, 0f, 1f);
            PlayerPrefs.SetFloat("HeroStrike.Volume", savedVolume);
            GUI.Label(new Rect(left, y + 72f * scale, bw, 28f), Mathf.RoundToInt(savedVolume * 100f) + "%", smallStyle);
            DrawButton(new Rect(left, y + 125f * scale, bw, 58f * scale), "НАЗАД", () => settingsOpen = false);
        }

        private void DrawButton(Rect rect, string label, System.Action action)
        {
            GUI.color = new Color(.035f, .13f, .24f, .94f);
            GUI.DrawTexture(rect, Texture2D.whiteTexture);
            GUI.color = Color.white;
            if (GUI.Button(rect, label, buttonStyle)) action();
        }

        private void OnDestroy()
        {
            if (menuRoot != null) Destroy(menuRoot);
        }
    }
}
