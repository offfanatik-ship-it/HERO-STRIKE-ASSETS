using UnityEngine;
namespace HeroStrike
{
    public enum BRItemType { Weapon, Ammo, Medkit, Armor }
    public sealed class BRLootPickup : MonoBehaviour
    {
        public BRItemType ItemType; public int Amount=30; public int WeaponIndex;
        private void OnTriggerEnter(Collider other)
        {
            BRCombatSystem inventory=other.GetComponentInParent<BRCombatSystem>();
            if(inventory==null)return;
            switch(ItemType) {
                case BRItemType.Weapon: inventory.PickupWeapon(WeaponIndex); break;
                case BRItemType.Ammo: inventory.AddAmmo(Amount); break;
                case BRItemType.Medkit: inventory.AddMedkit(Amount); break;
                case BRItemType.Armor: inventory.AddArmor(Amount); break;
            }
            Destroy(gameObject);
        }
    }
}