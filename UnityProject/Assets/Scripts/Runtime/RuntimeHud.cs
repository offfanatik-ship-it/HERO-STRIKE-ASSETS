using UnityEngine;

namespace HeroStrike
{
    public sealed class RuntimeHud : MonoBehaviour
    {
        private static int eliminations;
        private GUIStyle title, info, button;
        private PlayerMotor cachedMotor;
        private BRCombatSystem cachedCombat;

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

        private void OnGUI()
        {
            CachePlayer();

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
                "LEFT: MOVE   |   RIGHT: LOOK   |   KEYBOARD: R / H / 1-3", info);
        }
    }
}
