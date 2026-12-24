using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace HeroStrike
{
    [System.Serializable]
    public class BRWeaponData
    {
        public string WeaponName;
        public float Damage;
        public float FireRate;
        public int MagazineSize;
        public int AmmoReserve;
        public float ReloadTime;
        public float Range;
        public bool Automatic;
        [HideInInspector] public int MagazineAmmo;

        public BRWeaponData(string name, float damage, float rate, int magazine, int reserve, float reload, float range, bool automatic)
        {
            WeaponName = name;
            Damage = damage;
            FireRate = rate;
            MagazineSize = magazine;
            AmmoReserve = reserve;
            ReloadTime = reload;
            Range = range;
            Automatic = automatic;
            MagazineAmmo = magazine;
        }
    }

    public sealed class BRCombatSystem : MonoBehaviour
    {
        public List<BRWeaponData> Weapons = new List<BRWeaponData>();
        public int Medkits = 2;
        public int Armor = 0;
        public int MaxArmor = 100;
        public int CurrentWeaponIndex = 0;

        public BRWeaponData CurrentWeapon
        {
            get
            {
                if (Weapons.Count == 0) return null;
                CurrentWeaponIndex = Mathf.Clamp(CurrentWeaponIndex, 0, Weapons.Count - 1);
                return Weapons[CurrentWeaponIndex];
            }
        }

        public int CurrentAmmo => CurrentWeapon != null ? CurrentWeapon.MagazineAmmo : 0;
        public int ReserveAmmo => CurrentWeapon != null ? CurrentWeapon.AmmoReserve : 0;

        private static readonly RaycastHit[] ShotHitBuffer = new RaycastHit[64];
        private BRPlayer health;
        private float nextShot;
        private bool reloading;
        private bool playerControlsEnabled;

        private void Awake()
        {
            health = GetComponent<BRPlayer>();
            playerControlsEnabled = GetComponent<PlayerMotor>() != null;
            if (Weapons.Count == 0)
            {
                Weapons.Add(new BRWeaponData("Assault Rifle", 25f, .12f, 30, 120, 2f, 450f, true));
                Weapons.Add(new BRWeaponData("SMG", 18f, .075f, 35, 140, 1.7f, 180f, true));
                Weapons.Add(new BRWeaponData("Shotgun", 12f, .8f, 8, 40, 2.5f, 45f, false));
            }
        }

        private void Update()
        {
            // Keyboard shortcuts are for the human player only. Bots use their own AI.
            // PlayerMotor is added after this component in the runtime bootstrap.
            // Recheck lazily so the human player's keyboard controls are not disabled
            // by component creation order; bots remain AI-only.
            if (!playerControlsEnabled)
                playerControlsEnabled = GetComponent<PlayerMotor>() != null;
            if (!playerControlsEnabled || (health != null && health.IsDead)) return;
            if (Input.GetKeyDown(KeyCode.Alpha1)) EquipWeapon(0);
            if (Input.GetKeyDown(KeyCode.Alpha2)) EquipWeapon(1);
            if (Input.GetKeyDown(KeyCode.Alpha3)) EquipWeapon(2);
            if (Input.GetKeyDown(KeyCode.H)) UseMedkit();
        }

        public void EquipWeapon(int index)
        {
            if (index < 0 || index >= Weapons.Count) return;
            CurrentWeaponIndex = index;
            reloading = false;
            Debug.Log("Equipped: " + CurrentWeapon.WeaponName);
        }

        public void TryFire(bool pressedThisFrame)
        {
            BRWeaponData weapon = CurrentWeapon;
            if (weapon == null || reloading || (health != null && health.IsDead)) return;
            if (!weapon.Automatic && !pressedThisFrame) return;
            if (Time.time < nextShot) return;
            if (weapon.MagazineAmmo <= 0) { Reload(); return; }

            nextShot = Time.time + Mathf.Max(.02f, weapon.FireRate);
            weapon.MagazineAmmo--;

            Camera cam = Camera.main;
            Transform aim = cam != null ? cam.transform : transform;
            // The third-person camera sits behind the player and its aim ray can cross
            // the player's own capsule. Ignore every collider belonging to this actor,
            // but keep the nearest world obstruction in front of the target.
            int hitCount = Physics.RaycastNonAlloc(
                new Ray(aim.position, aim.forward), ShotHitBuffer, weapon.Range);
            float nearestDistance = float.MaxValue;
            Collider nearestCollider = null;
            for (int i = 0; i < hitCount; i++)
            {
                RaycastHit hit = ShotHitBuffer[i];
                Transform hitTransform = hit.collider != null ? hit.collider.transform : null;
                if (hitTransform == null || hitTransform == transform || hitTransform.IsChildOf(transform))
                    continue;

                if (hit.distance < nearestDistance)
                {
                    nearestDistance = hit.distance;
                    nearestCollider = hit.collider;
                }
            }

            // Resolve only the first non-self collider, so walls block shots correctly.
            BRPlayer target = nearestCollider != null
                ? nearestCollider.GetComponentInParent<BRPlayer>()
                : null;
            if (target != null && target.gameObject != gameObject)
                target.ReceiveDamage(weapon.Damage);
        }

        public void Reload()
        {
            BRWeaponData weapon = CurrentWeapon;
            if (reloading || weapon == null || weapon.MagazineAmmo >= weapon.MagazineSize || weapon.AmmoReserve <= 0) return;
            StartCoroutine(ReloadRoutine(weapon));
        }

        private IEnumerator ReloadRoutine(BRWeaponData weapon)
        {
            reloading = true;
            yield return new WaitForSeconds(weapon.ReloadTime);
            if (health != null && health.IsDead) { reloading = false; yield break; }

            int amount = Mathf.Min(weapon.MagazineSize - weapon.MagazineAmmo, weapon.AmmoReserve);
            weapon.MagazineAmmo += amount;
            weapon.AmmoReserve -= amount;
            reloading = false;
        }

        public void UseMedkit()
        {
            if (Medkits <= 0 || health == null || health.IsDead || health.CurrentHealth >= health.MaxHealth) return;
            Medkits--;
            health.Heal(50f);
        }

        public void AddAmmo(int amount)
        {
            if (amount > 0 && CurrentWeapon != null) CurrentWeapon.AmmoReserve += amount;
        }

        public void AddMedkit(int amount)
        {
            if (amount > 0) Medkits = Mathf.Clamp(Medkits + amount, 0, 10);
        }

        public void AddArmor(int amount)
        {
            if (amount > 0) Armor = Mathf.Clamp(Armor + amount, 0, MaxArmor);
        }

        public void ReceiveDamage(float amount)
        {
            if (amount <= 0 || health == null || health.IsDead) return;
            float absorbed = Mathf.Min(Armor, amount * .5f);
            Armor -= Mathf.Min(Armor, Mathf.CeilToInt(absorbed));
            health.TakeDamage(amount - absorbed);
        }

        public void PickupWeapon(int index)
        {
            EquipWeapon(index);
        }
    }
}