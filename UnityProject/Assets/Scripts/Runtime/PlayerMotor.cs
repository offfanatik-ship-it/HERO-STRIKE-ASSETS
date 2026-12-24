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
        private int joystickFingerId = -1;
        private int cameraFingerId = -1;
        private Vector2 joystickScreenPosition;

        public Vector2 JoystickScreenPosition => joystickScreenPosition;
        public bool IsJoystickActive => joystickFingerId >= 0;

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
            float buttonWidth = Mathf.Clamp(Screen.width * .19f, 112f, 170f);
            float buttonLeft = Screen.width - buttonWidth - 18f;
            const float buttonTouchHeight = 250f;
            Vector2 joystickCenter = new Vector2(Screen.width * .18f, Screen.height * .22f);
            float joystickRadius = Mathf.Clamp(Screen.height * .13f, 58f, 92f);
            joystickScreenPosition = joystickCenter;

            for (int i = 0; i < Input.touchCount; i++)
            {
                Touch touch = Input.GetTouch(i);

                if (touch.phase == TouchPhase.Began)
                {
                    // Left lower quadrant is reserved exclusively for movement.
                    if (joystickFingerId < 0 && touch.position.x < Screen.width * .44f &&
                        touch.position.y < Screen.height * .58f)
                    {
                        joystickFingerId = touch.fingerId;
                    }
                    // Right half is reserved for camera look, except the right-side action buttons.
                    else if (cameraFingerId < 0 && touch.position.x >= Screen.width * .44f &&
                             !(touch.position.x >= buttonLeft && touch.position.y <= buttonTouchHeight))
                    {
                        cameraFingerId = touch.fingerId;
                    }
                }

                if (touch.fingerId == joystickFingerId)
                {
                    if (touch.phase == TouchPhase.Ended || touch.phase == TouchPhase.Canceled)
                    {
                        joystickFingerId = -1;
                        moveTouch = Vector2.zero;
                        joystickScreenPosition = joystickCenter;
                    }
                    else
                    {
                        Vector2 offset = Vector2.ClampMagnitude(touch.position - joystickCenter, joystickRadius);
                        moveTouch = offset / joystickRadius;
                        joystickScreenPosition = joystickCenter + offset;
                    }
                }

                if (touch.fingerId == cameraFingerId)
                {
                    if (touch.phase == TouchPhase.Ended || touch.phase == TouchPhase.Canceled)
                        cameraFingerId = -1;
                    else if (touch.phase == TouchPhase.Moved)
                    {
                        yaw += touch.deltaPosition.x * .12f;
                        pitch = Mathf.Clamp(pitch - touch.deltaPosition.y * .10f, -15f, 65f);
                    }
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