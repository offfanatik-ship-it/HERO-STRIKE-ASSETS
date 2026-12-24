using UnityEngine;

namespace HeroStrike
{
    public sealed class BRPlayer : MonoBehaviour
    {
        [Header("HEALTH")]
        [Min(1f)] public float MaxHealth = 100f;
        [SerializeField] private float currentHealth = 100f;

        public float CurrentHealth => currentHealth;
        public bool IsDead { get; private set; }

        private BRCombatSystem combat;

        private void Awake()
        {
            currentHealth = MaxHealth;
            // Components may be added at runtime in either order. Resolve again on damage.
            combat = GetComponent<BRCombatSystem>();
        }

        private void Start()
        {
            if (BattleRoyaleSystem.Instance != null)
                BattleRoyaleSystem.Instance.RegisterPlayer(this);
        }

        public void TakeDamage(float damage)
        {
            if (IsDead || damage <= 0f) return;
            currentHealth = Mathf.Max(0f, currentHealth - damage);
            if (currentHealth <= 0f) Die();
        }

        public void ReceiveDamage(float amount)
        {
            if (IsDead || amount <= 0f) return;
            if (combat == null) combat = GetComponent<BRCombatSystem>();
            if (combat != null) combat.ReceiveDamage(amount);
            else TakeDamage(amount);
        }

        public void Heal(float amount)
        {
            if (IsDead || amount <= 0f) return;
            currentHealth = Mathf.Min(MaxHealth, currentHealth + amount);
        }

        private void Die()
        {
            if (IsDead) return;
            IsDead = true;
            Debug.Log(name + " ELIMINATED!");

            CharacterController characterController = GetComponent<CharacterController>();
            if (characterController != null) characterController.enabled = false;

            foreach (Collider col in GetComponentsInChildren<Collider>())
                col.enabled = false;

            BotAgent bot = GetComponent<BotAgent>();
            if (bot != null) bot.OnEliminated();
        }

        private void OnDestroy()
        {
            if (BattleRoyaleSystem.Instance != null)
                BattleRoyaleSystem.Instance.UnregisterPlayer(this);
        }
    }
}