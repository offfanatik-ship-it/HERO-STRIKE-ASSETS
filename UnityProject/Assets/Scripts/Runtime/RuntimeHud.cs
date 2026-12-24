using UnityEngine;

namespace HeroStrike
{
    public sealed class RuntimeHud : MonoBehaviour
    {
        private static int eliminations;
        private GUIStyle title, info, button;
        private PlayerMotor cachedMotor;
        private BRCombatSystem cachedCombat;
        private Texture2D joystickBaseTexture;
        private Texture2D joystickKnobTexture;

        public static void AddElimination() { eliminations++; }

        private void Start()
        {
            CachePlayer();
        }

        private void CachePlayer()
        {
            if (cachedMotor != null) return;
            cachedMotor = FindFirstObjectByType<PlayerMotor>();
            if (cachedMotor != null)
                cachedCombat = cachedMotor.GetComponent<BRCombatSystem>();
        }


        private void CreateJoystickTextures()
        {
            if (joystickBaseTexture != null) return;
            joystickBaseTexture = CreateCircleTexture(new Color(.12f, .20f, .30f, .58f));
            joystickKnobTexture = CreateCircleTexture(new Color(.35f, .72f, 1f, .88f));
        }

        private Texture2D CreateCircleTexture(Color color)
        {
            const int size = 96;
            Texture2D texture = new Texture2D(size, size, TextureFormat.RGBA32, false);
            texture.wrapMode = TextureWrapMode.Clamp;
            Vector2 center = new Vector2((size - 1) * .5f, (size - 1) * .5f);
            float radius = size * .48f;
            for (int y = 0; y < size; y++)
            for (int x = 0; x < size; x++)
            {
                float distance = Vector2.Distance(new Vector2(x, y), center);
                Color pixel = color;
                pixel.a *= Mathf.Clamp01(radius - distance + 1f);
                texture.SetPixel(x, y, pixel);
            }
            texture.Apply();
            return texture;
        }

        private void OnGUI()
        {
            CachePlayer();
            CreateJoystickTextures();

            if (title == null)
            {
                title = new GUIStyle(GUI.skin.label) { fontSize = 22, fontStyle = FontStyle.Bold, normal = { textColor = Color.white } };
                info = new GUIStyle(GUI.skin.label) { fontSize = 16, normal = { textColor = Color.white } };
                button = new GUIStyle(GUI.skin.button) { fontSize = 17, fontStyle = FontStyle.Bold };
            }

            GUI.Label(new Rect(18, 12, 420, 32), "HERO STRIKE  |  BATTLE ROYALE", title);
            GUI.Label(new Rect(20, 48, 330, 25), "ELIMINATIONS: " + eliminations, info);

            BattleRoyaleSystem match = BattleRoyaleSystem.Instance;
            if (match != null)
            {
                int remaining = Mathf.CeilToInt(Mathf.Max(0f, match.MatchDuration - match.MatchElapsed));
                string timer = (remaining / 60).ToString("00") + ":" + (remaining % 60).ToString("00");
                GUI.Label(new Rect(20, 74, 360, 24),
                    "ALIVE: " + match.AlivePlayers + "    " + match.State.ToString().ToUpperInvariant() + "    " + timer, info);
            }

            if (cachedMotor == null) return;

            string ammoText = cachedCombat != null && cachedCombat.CurrentWeapon != null
                ? cachedCombat.CurrentAmmo + "/" + cachedCombat.CurrentWeapon.MagazineSize + " | " + cachedCombat.ReserveAmmo
                : "0";
            int armor = cachedCombat != null ? cachedCombat.Armor : 0;
            GUI.Label(new Rect(20, 100, 440, 26),
                "HP: " + Mathf.CeilToInt(cachedMotor.Health) + "    ARMOR: " + armor + "    AMMO: " + ammoText, info);

            // The joystick is drawn here; PlayerMotor independently tracks its touch.
            float stickRadius = Mathf.Clamp(Screen.height * .13f, 58f, 92f);
            Vector2 defaultStickCenter = new Vector2(Screen.width * .18f, Screen.height * .22f);
            Vector2 stickCenter = cachedMotor.IsJoystickActive
                ? cachedMotor.JoystickOriginScreenPosition
                : defaultStickCenter;
            Vector2 stickKnob = cachedMotor.IsJoystickActive
                ? cachedMotor.JoystickScreenPosition
                : defaultStickCenter;
            float baseSize = stickRadius * 2f;
            GUI.DrawTexture(new Rect(stickCenter.x - stickRadius,
                Screen.height - stickCenter.y - stickRadius, baseSize, baseSize), joystickBaseTexture);
            float knobSize = stickRadius * .92f;
            GUI.DrawTexture(new Rect(stickKnob.x - knobSize * .5f,
                Screen.height - stickKnob.y - knobSize * .5f, knobSize, knobSize), joystickKnobTexture);

            float w = Mathf.Clamp(Screen.width * .19f, 112f, 170f);
            float x = Screen.width - w - 18f;
            float h = 48f;
            float gap = 9f;
            cachedMotor.SetTouchFire(GUI.RepeatButton(new Rect(x, Screen.height - h - 16f, w, h), "FIRE", button));
            if (GUI.Button(new Rect(x, Screen.height - (h + gap) * 2f, w, h), "JUMP", button))
                cachedMotor.TouchJump();
            if (GUI.Button(new Rect(x, Screen.height - (h + gap) * 3f, w, h), "RELOAD", button))
                cachedMotor.TouchReload();
            if (GUI.Button(new Rect(x, Screen.height - (h + gap) * 4f, w, h), "HEAL", button))
                cachedMotor.TouchHeal();

            GUI.Label(new Rect(20, Screen.height - 34, 440, 24),
                "LEFT HALF: MOVE ONLY   |   RIGHT HALF: CAMERA LOOK", info);
        }
    }
}
