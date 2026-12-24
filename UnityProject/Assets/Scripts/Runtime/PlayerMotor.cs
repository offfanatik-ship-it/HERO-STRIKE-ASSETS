using UnityEngine;

namespace HeroStrike
{
    [RequireComponent(typeof(CharacterController))]
    public sealed class PlayerMotor : MonoBehaviour
    {
        private CharacterController controller;
        private Transform cameraRoot;
        private float yaw, pitch = 12f, verticalVelocity;
        private BRPlayer brPlayer;
        private BRCombatSystem combat;
        private Vector2 moveTouch;
        private bool fireTouchHeld;
        private bool fireTouchWasHeld;
        private bool jumpTouch;

        public float Health => brPlayer != null ? brPlayer.CurrentHealth : 100f;
        public int Ammo => combat != null ? combat.CurrentAmmo : 0;

        public void Initialize(Transform cameraTransform)
        {
            controller = GetComponent<CharacterController>();
            brPlayer = GetComponent<BRPlayer>();
            combat = GetComponent<BRCombatSystem>();
            cameraRoot = cameraTransform;
            yaw = transform.eulerAngles.y;
            cameraRoot.position = transform.position + new Vector3(0, 2.4f, -5.2f);
            cameraRoot.LookAt(transform.position + Vector3.up * 1.45f);
        }

        private void Update()
        {
            if (controller == null || cameraRoot == null || (brPlayer != null && brPlayer.IsDead)) return;
            ReadTouch();
            float mx = Input.GetAxis("Mouse X");
            float my = Input.GetAxis("Mouse Y");
            yaw += mx * 2.4f;
            pitch = Mathf.Clamp(pitch - my * 2.0f, -15f, 65f);

            Vector2 move = new Vector2(Input.GetAxisRaw("Horizontal"), Input.GetAxisRaw("Vertical"));
            if (moveTouch.sqrMagnitude > .01f) move = moveTouch;
            move = Vector2.ClampMagnitude(move, 1f);
            Vector3 direction = Quaternion.Euler(0, yaw, 0) * new Vector3(move.x, 0, move.y);
            float speed = Input.GetKey(KeyCode.LeftShift) ? 8.5f : 5.5f;

            if (controller.isGrounded) verticalVelocity = -1.5f;
            else verticalVelocity -= 22f * Time.deltaTime;
            if ((Input.GetKeyDown(KeyCode.Space) || jumpTouch) && controller.isGrounded) verticalVelocity = 8.2f;
            jumpTouch = false;
            controller.Move((direction * speed + Vector3.up * verticalVelocity) * Time.deltaTime);
            if (direction.sqrMagnitude > .02f) transform.rotation = Quaternion.Euler(0, yaw, 0);

            Vector3 look = Quaternion.Euler(pitch, yaw, 0) * new Vector3(0, 0, -5.2f);
            cameraRoot.position = transform.position + Vector3.up * 2.25f + look;
            cameraRoot.LookAt(transform.position + Vector3.up * 1.45f);

            bool firePressedThisFrame = fireTouchHeld && !fireTouchWasHeld;
            if (combat != null && (Input.GetMouseButton(0) || fireTouchHeld))
                combat.TryFire(Input.GetMouseButtonDown(0) || firePressedThisFrame);
            fireTouchWasHeld = fireTouchHeld;

            if (Input.GetKeyDown(KeyCode.R) && combat != null) combat.Reload();
        }

        private void ReadTouch()
        {
            moveTouch = Vector2.zero;
            float hudButtonWidth = Mathf.Clamp(Screen.width * .19f, 112f, 170f);
            float hudButtonLeft = Screen.width - hudButtonWidth - 28f;
            const float hudButtonTouchHeight = 250f;

            for (int i = 0; i < Input.touchCount; i++)
            {
                Touch t = Input.GetTouch(i);

                // Do not interpret touches on the right-side HUD buttons as camera drags.
                bool overHudButtons = t.position.x >= hudButtonLeft && t.position.y <= hudButtonTouchHeight;
                if (overHudButtons) continue;

                if (t.position.x < Screen.width * .42f)
                {
                    Vector2 center = new Vector2(Screen.width * .20f, Screen.height * .22f);
                    moveTouch = Vector2.ClampMagnitude((t.position - center) / (Screen.height * .14f), 1f);
                }
                else if (t.phase == TouchPhase.Moved)
                {
                    yaw += t.deltaPosition.x * .12f;
                    pitch = Mathf.Clamp(pitch - t.deltaPosition.y * .10f, -15f, 65f);
                }
            }
        }

        public void SetTouchFire(bool held)
        {
            fireTouchHeld = held;
        }

        public void TouchJump() { jumpTouch = true; }

        public void TouchReload()
        {
            if (combat != null && (brPlayer == null || !brPlayer.IsDead))
                combat.Reload();
        }

        public void TouchHeal()
        {
            if (combat != null && (brPlayer == null || !brPlayer.IsDead))
                combat.UseMedkit();
        }

        public void TakeDamage(float amount)
        {
            if (brPlayer != null) brPlayer.TakeDamage(amount);
        }
    }
}