using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace HeroStrike
{
    public sealed class BattleRoyaleSystem : MonoBehaviour
    {
        public static BattleRoyaleSystem Instance { get; private set; }
        public enum MatchState { Waiting, Dropping, Fighting, Finished }

        [Header("MATCH SETTINGS")]
        public MatchState State = MatchState.Waiting;
        [Min(2)] public int MinimumPlayers = 2;
        [Min(60f)] public float MatchDuration = 900f;
        [Min(0f)] public float DropCountdown = 5f;

        [Header("PLAYERS")]
        public List<BRPlayer> Participants = new List<BRPlayer>();

        [Header("SAFE ZONE")]
        public Transform SafeZone;
        [Min(1f)] public float StartingRadius = 850f;
        [Min(1f)] public float FinalRadius = 15f;
        [Min(1f)] public float ShrinkDuration = 600f;
        [Min(0f)] public float DamagePerSecond = 5f;

        public float CurrentRadius => currentRadius;
        public float MatchElapsed => elapsedTime;
        public int AlivePlayers
        {
            get
            {
                Participants.RemoveAll(player => player == null);
                int count = 0;
                foreach (BRPlayer player in Participants)
                    if (!player.IsDead) count++;
                return count;
            }
        }

        private float elapsedTime;
        private float zoneElapsed;
        private float currentRadius;
        private float damageAccumulator;
        private LineRenderer zoneLine;
        private Coroutine dropRoutine;
        private Vector3 ZoneCenter => SafeZone != null ? SafeZone.position : transform.position;

        private void Awake()
        {
            if (Instance != null && Instance != this)
            {
                Destroy(gameObject);
                return;
            }

            Instance = this;
            currentRadius = StartingRadius;
            if (SafeZone == null)
            {
                GameObject ring = new GameObject("Safe Zone Boundary");
                ring.transform.SetParent(transform, false);
                SafeZone = ring.transform;
            }

            zoneLine = SafeZone.GetComponent<LineRenderer>();
            if (zoneLine == null) zoneLine = SafeZone.gameObject.AddComponent<LineRenderer>();
            zoneLine.useWorldSpace = true;
            zoneLine.loop = true;
            zoneLine.positionCount = 96;
            zoneLine.widthMultiplier = 1.5f;
            zoneLine.startColor = new Color(0.1f, 0.65f, 1f, 0.95f);
            zoneLine.endColor = zoneLine.startColor;
            Shader shader = Shader.Find("Sprites/Default");
            if (shader == null) shader = Shader.Find("Universal Render Pipeline/Unlit");
            if (shader != null) zoneLine.material = new Material(shader);
            UpdateZoneVisual();
        }

        private void OnDestroy()
        {
            if (Instance == this) Instance = null;
        }

        private void Update()
        {
            if (State != MatchState.Fighting) return;

            elapsedTime += Time.deltaTime;
            UpdateSafeZone();

            if (AlivePlayers <= 1 || elapsedTime >= MatchDuration)
                FinishMatch();
        }

        public void RegisterPlayer(BRPlayer player)
        {
            if (player != null && !Participants.Contains(player))
                Participants.Add(player);
        }

        public void UnregisterPlayer(BRPlayer player)
        {
            Participants.Remove(player);
        }

        public void StartMatch()
        {
            if (State != MatchState.Waiting) return;
            if (AlivePlayers < MinimumPlayers)
            {
                Debug.LogWarning("HERO STRIKE: not enough players to start the match.");
                return;
            }

            elapsedTime = 0f;
            State = MatchState.Dropping;
            Debug.Log("HERO STRIKE: battle royale drop phase started.");

            if (dropRoutine != null) StopCoroutine(dropRoutine);
            dropRoutine = StartCoroutine(DropCountdownRoutine());
        }

        private IEnumerator DropCountdownRoutine()
        {
            yield return new WaitForSeconds(DropCountdown);
            if (State == MatchState.Dropping) StartFighting();
            dropRoutine = null;
        }

        public void StartFighting()
        {
            if (State != MatchState.Dropping) return;
            State = MatchState.Fighting;
            StartShrinkingZone();
            Debug.Log("HERO STRIKE: battle royale combat phase started.");
        }

        public void FinishMatch()
        {
            if (State == MatchState.Finished) return;
            State = MatchState.Finished;

            BRPlayer winner = null;
            float bestHealth = -1f;
            foreach (BRPlayer player in Participants)
            {
                if (player == null || player.IsDead) continue;
                if (player.CurrentHealth > bestHealth)
                {
                    bestHealth = player.CurrentHealth;
                    winner = player;
                }
            }

            if (winner != null)
                Debug.Log("HERO STRIKE WINNER: " + winner.name);
            else
                Debug.Log("HERO STRIKE: match finished with no survivors.");
        }

        public void StartShrinkingZone()
        {
            zoneElapsed = 0f;
            damageAccumulator = 0f;
            currentRadius = StartingRadius;
            UpdateZoneVisual();
        }

        private void UpdateSafeZone()
        {
            zoneElapsed += Time.deltaTime;
            float progress = Mathf.Clamp01(zoneElapsed / Mathf.Max(1f, ShrinkDuration));
            currentRadius = Mathf.Lerp(StartingRadius, FinalRadius, progress);
            UpdateZoneVisual();

            // Continue applying storm damage after the circle reaches its final radius.
            damageAccumulator += Time.deltaTime;
            if (damageAccumulator >= 1f)
            {
                float tick = damageAccumulator;
                damageAccumulator = 0f;
                DamageOutsideZone(tick);
            }
        }

        private void UpdateZoneVisual()
        {
            if (zoneLine == null) return;
            int count = zoneLine.positionCount;
            Vector3 center = ZoneCenter;
            for (int i = 0; i < count; i++)
            {
                float angle = (i / (float)count) * Mathf.PI * 2f;
                zoneLine.SetPosition(i, center + new Vector3(Mathf.Cos(angle) * currentRadius, 0.15f, Mathf.Sin(angle) * currentRadius));
            }
        }

        private void DamageOutsideZone(float deltaTime)
        {
            Vector3 center = ZoneCenter;
            foreach (BRPlayer player in Participants)
            {
                if (player == null || player.IsDead) continue;
                Vector3 difference = player.transform.position - center;
                difference.y = 0f;
                if (difference.sqrMagnitude > currentRadius * currentRadius)
                    player.ReceiveDamage(DamagePerSecond * deltaTime);
            }
        }

        private void OnDrawGizmosSelected()
        {
            Gizmos.color = new Color(0.1f, 0.65f, 1f, 0.7f);
            Gizmos.DrawWireSphere(SafeZone != null ? SafeZone.position : transform.position, Application.isPlaying ? currentRadius : StartingRadius);
        }
    }
}