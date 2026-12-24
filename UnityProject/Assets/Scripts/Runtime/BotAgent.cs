using UnityEngine;

namespace HeroStrike
{
    public sealed class BotAgent : MonoBehaviour
    {
        private BRPlayer brPlayer;
        private BRPlayer targetPlayer;
        private float nextAttack;
        private Transform target;
        private Renderer body;
        private bool eliminated;

        private const float MoveSpeed = 2.4f;
        private const float AttackRange = 13f;
        private const float AttackCooldown = 1.25f;

        private void Start()
        {
            body = GetComponent<Renderer>();
            brPlayer = GetComponent<BRPlayer>();
            RefreshTarget();
        }

        private void Update()
        {
            if (eliminated || (brPlayer != null && brPlayer.IsDead))
                return;

            BattleRoyaleSystem match = BattleRoyaleSystem.Instance;
            if (match == null || match.State != BattleRoyaleSystem.MatchState.Fighting)
                return;

            if (targetPlayer == null || targetPlayer.IsDead)
                RefreshTarget();

            if (target == null)
                return;

            Vector3 delta = target.position - transform.position;
            delta.y = 0f;
            float distance = delta.magnitude;
            if (distance < 0.01f) return;

            if (distance > AttackRange)
            {
                MoveAroundObstacles(delta.normalized);
            }
            else if (Time.time >= nextAttack && HasLineOfSight())
            {
                nextAttack = Time.time + AttackCooldown;
                targetPlayer.ReceiveDamage(Random.Range(4f, 8f));
            }
        }

        private void RefreshTarget()
        {
            targetPlayer = null;
            target = null;

            BattleRoyaleSystem match = BattleRoyaleSystem.Instance;
            if (match == null) return;

            float nearestDistance = float.MaxValue;
            foreach (BRPlayer candidate in match.Participants)
            {
                if (candidate == null || candidate == brPlayer || candidate.IsDead)
                    continue;

                float distance = (candidate.transform.position - transform.position).sqrMagnitude;
                if (distance >= nearestDistance) continue;

                nearestDistance = distance;
                targetPlayer = candidate;
            }

            if (targetPlayer != null)
                target = targetPlayer.transform;
        }

        private void MoveAroundObstacles(Vector3 desiredDirection)
        {
            Vector3 origin = transform.position + Vector3.up * 0.65f;
            Vector3 moveDirection = desiredDirection;

            if (Physics.SphereCast(origin, 0.4f, desiredDirection, out RaycastHit obstacle,
                    2.0f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore)
                && obstacle.collider != null
                && !obstacle.collider.transform.IsChildOf(transform))
            {
                Vector3 side = Vector3.Cross(Vector3.up, desiredDirection).normalized;
                bool leftBlocked = Physics.SphereCast(origin, 0.4f, side, out RaycastHit sideObstacle,
                    1.5f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
                moveDirection = leftBlocked ? -side : side;
            }

            transform.position += moveDirection * MoveSpeed * Time.deltaTime;
            if (moveDirection.sqrMagnitude > 0.01f)
                transform.rotation = Quaternion.LookRotation(moveDirection);
        }

        private bool HasLineOfSight()
        {
            Vector3 origin = transform.position + Vector3.up * 0.7f;
            Vector3 destination = target.position + Vector3.up * 0.8f;
            Vector3 direction = destination - origin;
            float rayDistance = direction.magnitude;
            if (rayDistance <= 0.01f) return true;

            if (!Physics.Raycast(origin, direction / rayDistance, out RaycastHit hit,
                    rayDistance + 0.1f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore))
                return true;

            return hit.collider != null
                && (hit.collider.transform == target || hit.collider.transform.IsChildOf(target));
        }

        public void OnEliminated()
        {
            if (eliminated) return;
            eliminated = true;
            RuntimeHud.AddElimination();
            Destroy(gameObject);
        }

        public void TakeDamage(float amount)
        {
            if (brPlayer == null || eliminated) return;
            brPlayer.TakeDamage(amount);
            if (brPlayer.IsDead) OnEliminated();
            else if (body != null)
                body.material.color = Color.Lerp(Color.red, new Color(.78f, .19f, .16f),
                    brPlayer.CurrentHealth / brPlayer.MaxHealth);
        }
    }
}