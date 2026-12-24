Shader "GoldenPavilion/Water"
{
    Properties
    {
        _BaseColor ("Deep Color", Color) = (0.010, 0.025, 0.018, 1)
        _NormalMap ("Normal Map", 2D) = "bump" {}
        _NormalScale ("Normal Strength", Float) = 0.22
        _Tiling ("Tiling (per metre)", Float) = 0.12
        _Distort ("Reflection Distortion", Float) = 0.010
        _ReflTex ("Reflection", 2D) = "black" {}
        _FresnelPow ("Fresnel Power", Float) = 3.5
        _ReflMin ("Min Reflection", Range(0,1)) = 0.35
        _SpecPower ("Sun Spec Power", Float) = 600
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }
        Pass
        {
            Tags { "LightMode"="UniversalForward" }
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            TEXTURE2D(_NormalMap); SAMPLER(sampler_NormalMap);
            TEXTURE2D(_ReflTex); SAMPLER(sampler_ReflTex);
            CBUFFER_START(UnityPerMaterial)
                float4 _BaseColor;
                float4 _NormalMap_ST;
                float _NormalScale, _Tiling, _Distort, _FresnelPow, _ReflMin, _SpecPower;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; };
            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float4 screenPos  : TEXCOORD1;
                float fog         : TEXCOORD2;
            };

            Varyings vert (Attributes i)
            {
                Varyings o;
                o.positionWS = TransformObjectToWorld(i.positionOS.xyz);
                o.positionCS = TransformWorldToHClip(o.positionWS);
                o.screenPos = ComputeScreenPos(o.positionCS);
                o.fog = ComputeFogFactor(o.positionCS.z);
                return o;
            }

            half4 frag (Varyings i) : SV_Target
            {
                float2 uv = i.positionWS.xz * _Tiling;
                float t = _Time.y * 0.015;
                float3 n1 = UnpackNormalScale(SAMPLE_TEXTURE2D(_NormalMap, sampler_NormalMap, uv + float2(t, t * 0.7)), _NormalScale);
                float3 n2 = UnpackNormalScale(SAMPLE_TEXTURE2D(_NormalMap, sampler_NormalMap, uv * 2.7 - float2(t * 1.3, -t)), _NormalScale * 0.5);
                float2 nxy = n1.xy + n2.xy;
                float3 N = normalize(float3(nxy.x, 1.0, nxy.y));
                float3 Vd = GetWorldSpaceNormalizeViewDir(i.positionWS);

                float2 suv = i.screenPos.xy / i.screenPos.w + nxy * _Distort;
                half3 refl = SAMPLE_TEXTURE2D(_ReflTex, sampler_ReflTex, suv).rgb;

                float F = 0.02 + 0.98 * pow(1.0 - saturate(dot(N, Vd)), _FresnelPow);
                F = saturate(max(F, _ReflMin));
                Light L = GetMainLight();
                float3 H = normalize(L.direction + Vd);
                float spec = pow(saturate(dot(N, H)), _SpecPower) * 6.0;

                half3 col = lerp(_BaseColor.rgb, refl, F) + spec * L.color;
                col = MixFog(col, i.fog);
                return half4(col, 1);
            }
            ENDHLSL
        }
    }
}
