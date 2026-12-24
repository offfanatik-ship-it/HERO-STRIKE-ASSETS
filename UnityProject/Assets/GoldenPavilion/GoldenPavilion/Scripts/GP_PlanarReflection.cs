using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace GoldenPavilion
{
    /// <summary>Renders a mirrored camera into a texture used by the water shader.</summary>
    [ExecuteAlways]
    public class GP_PlanarReflection : MonoBehaviour
    {
        public Material waterMaterial;
        public float planeHeight = 0f;
        public float clipOffset = 0.03f;
        [Range(0.25f, 1f)] public float resolutionScale = 1f;

        Camera reflCam;
        RenderTexture rt;
        static bool rendering;
        static readonly int ReflTexId = Shader.PropertyToID("_ReflTex");

        void OnEnable() { RenderPipelineManager.beginCameraRendering += OnBeginCamera; }

        void OnDisable()
        {
            RenderPipelineManager.beginCameraRendering -= OnBeginCamera;
            if (reflCam) DestroyImmediate(reflCam.gameObject);
            if (rt) { rt.Release(); DestroyImmediate(rt); }
        }

        void Ensure(Camera src)
        {
            int w = Mathf.Max(64, (int)(src.pixelWidth * resolutionScale));
            int h = Mathf.Max(64, (int)(src.pixelHeight * resolutionScale));
            if (rt == null || rt.width != w || rt.height != h)
            {
                if (rt) { rt.Release(); DestroyImmediate(rt); }
                rt = new RenderTexture(w, h, 24, RenderTextureFormat.DefaultHDR) { name = "GP_Reflection", useMipMap = false };
                rt.hideFlags = HideFlags.HideAndDontSave;
            }
            if (reflCam == null)
            {
                var go = new GameObject("GP_ReflectionCamera") { hideFlags = HideFlags.HideAndDontSave };
                reflCam = go.AddComponent<Camera>();
                var data = go.AddComponent<UniversalAdditionalCameraData>();
                data.renderPostProcessing = false;
                data.renderShadows = true;
                data.requiresColorOption = CameraOverrideOption.Off;
                data.requiresDepthOption = CameraOverrideOption.Off;
                reflCam.enabled = false;
            }
        }

        void OnBeginCamera(ScriptableRenderContext ctx, Camera cam)
        {
            if (rendering || cam == reflCam || cam.cameraType == CameraType.Reflection || cam.cameraType == CameraType.Preview)
                return;
            Ensure(cam);

            Vector4 plane = new Vector4(0, 1, 0, -planeHeight);
            Matrix4x4 R = ReflectionMatrix(plane);

            reflCam.CopyFrom(cam);
            reflCam.cameraType = CameraType.Reflection;
            reflCam.targetTexture = rt;
            reflCam.cullingMask = cam.cullingMask & ~(1 << 4);
            reflCam.worldToCameraMatrix = cam.worldToCameraMatrix * R;
            Vector3 p = R.MultiplyPoint(cam.transform.position);
            reflCam.transform.position = p;
            Vector4 cp = CameraSpacePlane(reflCam, new Vector3(0, planeHeight, 0), Vector3.up);
            reflCam.projectionMatrix = cam.CalculateObliqueMatrix(cp);

            rendering = true;
            GL.invertCulling = true;
#pragma warning disable 0618
            UniversalRenderPipeline.RenderSingleCamera(ctx, reflCam);
#pragma warning restore 0618
            GL.invertCulling = false;
            rendering = false;

            if (waterMaterial) waterMaterial.SetTexture(ReflTexId, rt);
        }

        Vector4 CameraSpacePlane(Camera c, Vector3 pos, Vector3 normal)
        {
            Vector3 offsetPos = pos + normal * clipOffset;
            Matrix4x4 m = c.worldToCameraMatrix;
            Vector3 cpos = m.MultiplyPoint(offsetPos);
            Vector3 cnormal = m.MultiplyVector(normal).normalized;
            return new Vector4(cnormal.x, cnormal.y, cnormal.z, -Vector3.Dot(cpos, cnormal));
        }

        static Matrix4x4 ReflectionMatrix(Vector4 p)
        {
            Matrix4x4 m = Matrix4x4.identity;
            m.m00 = 1 - 2 * p.x * p.x; m.m01 = -2 * p.x * p.y; m.m02 = -2 * p.x * p.z; m.m03 = -2 * p.w * p.x;
            m.m10 = -2 * p.y * p.x; m.m11 = 1 - 2 * p.y * p.y; m.m12 = -2 * p.y * p.z; m.m13 = -2 * p.w * p.y;
            m.m20 = -2 * p.z * p.x; m.m21 = -2 * p.z * p.y; m.m22 = 1 - 2 * p.z * p.z; m.m23 = -2 * p.w * p.z;
            m.m30 = 0; m.m31 = 0; m.m32 = 0; m.m33 = 1;
            return m;
        }
    }
}
