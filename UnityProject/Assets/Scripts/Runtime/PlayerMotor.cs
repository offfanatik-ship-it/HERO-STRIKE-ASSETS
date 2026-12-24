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
        private int fireFingerId = -1;
        private Vector2 joystickScreenPosition;
        private Vector2 joystickOriginPosition;

        public Vector2 JoystickScreenPosition => joystickScreenPosition;
        public Vector2 JoystickOriginScreenPosition => joystickOriginPosition;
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
            // Do not let touch-to-mouse emulation rotate the camera from the left joystick.
            if (Input.touchCount == 0)
            {
                float mx = Input.GetAxis("Mouse X");
                float my = Input.GetAxis("Mouse Y");
                yaw += mx * 2.4f;
                pitch = Mathf.Clamp(pitch - my * 2.0f, -15f, 65f);
            }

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
            // Rotate the character toward its actual travel direction. Camera yaw is
            // independent and changes only from right-side look input.
            if (direction.sqrMagnitude > .02f)
                transform.rotation = Quaternion.LookRotation(direction.normalized, Vector3.up);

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
            fireTouchHeld = false;
            float buttonWidth = Mathf.Clamp(Screen.width * .19f, 112f, 170f);
            float buttonLeft = Screen.width - buttonWidth - 18f;
            const float buttonTouchHeight = 250f;
            Vector2 defaultJoystickCenter = new Vector2(Screen.width * .18f, Screen.height * .22f);
            float joystickRadius = Mathf.Clamp(Screen.height * .13f, 58f, 92f);
            if (joystickFingerId < 0)
            {
                joystickOriginPosition = defaultJoystickCenter;
                joystickScreenPosition = defaultJoystickCenter;
            }

            for (int i = 0; i < Input.touchCount; i++)
            {
                Touch touch = Input.GetTouch(i);

                if (touch.phase == TouchPhase.Began)
                {
                    // The entire left half is movement-only. The touch point becomes
                    // the temporary joystick origin, so the right half never drives movement.
                    if (joystickFingerId < 0 && touch.position.x < Screen.width * .5f)
                    {
                        joystickFingerId = touch.fingerId;
                        joystickOriginPosition = touch.position;
                        joystickScreenPosition = touch.position;
                    }
                    // Right-side action buttons are handled as independent touch controls,
                    // so they can be pressed while the left joystick is held.
                    else if (touch.position.x >= buttonLeft && touch.position.x <= Screen.width - 18f &&
                             touch.position.y >= 16f && touch.position.y <= buttonTouchHeight)
                    {
                        float y = touch.position.y;
                        if (y <= 64f) fireFingerId = touch.fingerId;
                        else if (y >= 66f && y <= 114f) jumpTouch = true;
                        else if (y >= 123f && y <= 171f) TouchReload();
                        else if (y >= 180f && y <= 228f) TouchHeal();
                    }
                    // Remaining right-half touches control camera look.
                    else if (cameraFingerId < 0 && touch.position.x >= Screen.width * .5f)
                    {
                        cameraFingerId = touch.fingerId;
                    }
                }

                if (touch.fingerId == fireFingerId)
                {
                    if (touch.phase == TouchPhase.Ended || touch.phase == TouchPhase.Canceled)
                        fireFingerId = -1;
                    else
                        fireTouchHeld = true;
                }

                if (touch.fingerId == joystickFingerId)
                {
                    if (touch.phase == TouchPhase.Ended || touch.phase == TouchPhase.Canceled)
                    {
                        joystickFingerId = -1;
                        moveTouch = Vector2.zero;
                        joystickOriginPosition = defaultJoystickCenter;
                        joystickScreenPosition = defaultJoystickCenter;
                    }
                    else
                    {
                        Vector2 offset = Vector2.ClampMagnitude(touch.position - joystickOriginPosition, joystickRadius);
                        moveTouch = offset / joystickRadius;
                        joystickScreenPosition = joystickOriginPosition + offset;
                    }
                }

                if (touch.fingerId == cameraFingerId)
                {
                    if (touch.phase == TouchPhase.Ended || touch.phase == TouchPhase.Canceled)
                        cameraFingerId = -1;
                    else if (touch.phase == TouchPhase.Moved)
                    {
                        yaw += touch.deltaPosition.x * .12f; // Swipe right increases yaw and rotates the camera right.
                        pitch = Mathf.Clamp(pitch + touch.deltaPosition.y * .10f, -15f, 65f); // Swipe up/down follows the requested vertical camera direction.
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