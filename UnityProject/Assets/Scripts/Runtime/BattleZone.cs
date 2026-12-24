using UnityEngine;

namespace HeroStrike
{
    public sealed class BattleZone : MonoBehaviour
    {
        private Transform player;
        private float startTime;
        private float radius = 850f;
        private float damageTimer;

        public void Initialize(Transform target) { player = target; startTime = Time.time; }

        private void Update()
        {
            if (player == null) return;
            float progress = Mathf.Clamp01((Time.time - startTime) / 300f);
            radius = Mathf.Lerp(850f, 70f, progress);
            Vector3 flat = player.position; flat.y = 0;
            if (flat.magnitude > radius)
            {
                damageTimer += Time.deltaTime;
                if (damageTimer >= 1f)
                {
                    damageTimer = 0;
                    var motor = player.GetComponent<PlayerMotor>();
                    if (motor != null) motor.TakeDamage(5f);
                }
            }
        }

        private void OnDrawGizmos()
        {
            Gizmos.color = new Color(.1f, .65f, 1f, .75f);
            Gizmos.DrawWireSphere(Vector3.zero, radius);
        }
    }
}