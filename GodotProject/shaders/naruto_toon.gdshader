shader_type spatial;
render_mode cull_back, depth_draw_opaque;
uniform vec4 base_color : source_color = vec4(1.0);
uniform vec4 shadow_color : source_color = vec4(0.20, 0.22, 0.28, 1.0);
uniform float shade_threshold : hint_range(0.0, 1.0) = 0.48;
uniform float shade_softness : hint_range(0.001, 0.25) = 0.035;
void fragment() {
    vec3 n = normalize(NORMAL);
    vec3 l = normalize(-LIGHT_DIRECTION);
    float ndl = max(dot(n, l), 0.0);
    float band = smoothstep(shade_threshold - shade_softness, shade_threshold + shade_softness, ndl);
    ALBEDO = base_color.rgb * mix(shadow_color.rgb, vec3(1.0), band);
    ROUGHNESS = 0.88;
}