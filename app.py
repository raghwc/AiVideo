import json
import streamlit as st

# Page config - must be first Streamlit command
st.set_page_config(page_title="AI Videos Toolkit", layout="wide")

# Import tool modules
from video_trimmer_ui import render_video_trimmer
from gloccy_ui import render_gloccy_ui

# Minimal CSS for theming
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500&display=swap');
    .stApp { background-color: #090c10; color: #e6edf3; font-family: 'Inter', sans-serif; }
    .block-container { padding-top: 0rem !important; max-width: 100% !important; padding-left: 1rem !important; padding-right: 1rem !important; }
    /* Force dark theme on all native components */
    .stSlider > div > div > div > div { background: #fbbf24 !important; }
    .stSlider > div > div > div > div[role="slider"] { background: #fbbf24 !important; box-shadow: 0 0 8px rgba(251,191,36,0.4) !important; border: 2px solid #0d1117 !important; }
    .stTextInput > div > div > input { background: #161b22 !important; border: 1px solid #30363d !important; border-radius: 16px !important; color: white !important; font-size: 12px !important; padding: 10px 14px !important; }
    .stTextInput > div > div > input:focus { border-color: #fbbf24 !important; box-shadow: 0 0 0 1px #fbbf24 !important; }
    .stColorPicker > div > div > input { width: 28px !important; height: 28px !important; border-radius: 6px !important; border: none !important; cursor: pointer !important; }
    .stCheckbox > label { color: #e6edf3 !important; font-size: 11px !important; }
    .stCheckbox > label > div { color: #e6edf3 !important; }
    div[data-testid="stExpander"] { background: #0d1117 !important; border: 1px solid #30363d !important; border-radius: 12px !important; }
    div[data-testid="stExpander"] summary { color: #e6edf3 !important; }
    div[data-testid="stExpander"] div[role="region"] { color: #e6edf3 !important; }
    .stButton > button { border-radius: 12px !important; font-weight: 600 !important; color: #e6edf3 !important; }
    .stButton > button[kind="primary"] { background: linear-gradient(135deg, #fbbf24, #f59e0b) !important; border: none !important; color: #090c10 !important; }
    .stButton > button[kind="secondary"] { background: #161b22 !important; border: 1px solid #30363d !important; color: #e6edf3 !important; }
    .stCodeBlock { background: #161b22 !important; border: 1px solid #30363d !important; border-radius: 16px !important; }
    .stCodeBlock code { color: #e6edf3 !important; background: transparent !important; }
    .stCodeBlock pre { color: #e6edf3 !important; background: transparent !important; }
    .st-emotion-cache-d05b81 { color: #ffffff !important; }
    .st-emotion-cache-nxw8e2 { color: #ffffff !important; }
    .stMarkdown code { color: #e6edf3 !important; background: rgba(48,54,61,0.5) !important; padding: 1px 4px !important; border-radius: 4px !important; }
    div[data-testid="stVerticalBlock"] > div[style*="border"] { border-color: #30363d !important; background: #161b22 !important; }
    .stSelectbox > div > div { background: #161b22 !important; border-color: #30363d !important; color: white !important; }
    .stNumberInput > div > div > input { background: #161b22 !important; border-color: #30363d !important; color: white !important; }
    /* Header fixed positioning */
    .fixed-header { position: sticky; top: 0; z-index: 100; background: #0d1117; border-bottom: 1px solid #30363d; padding: 0.75rem 1rem; margin: -1rem -1rem 0 -1rem; }
    /* Main content area - push below fixed header */
    .main-content { padding-top: 5.5rem !important; }
    /* Hide Streamlit default header */
    header[data-testid="stHeader"], .stAppHeader { display: none !important; }
    div[data-testid="stToolbar"] { display: none !important; }
    .block-container { padding-top: 0rem !important; }
    /* Viewport container spacing */
    .viewport-container { margin-top: 0.5rem; }
    /* Canvas for gold background */
    #gold-bg-canvas { width: 100%; height: 100%; display: block; }
    /* Override for viewport text color - highest specificity */
    .viewport-text { color: var(--viewport-text-color) !important; }
    .viewport-text.no-shadow { text-shadow: none !important; }
    /* Nav tabs */
    .nav-tabs { display: flex; gap: 0.5rem; margin-bottom: 0.5rem; }
    .nav-tab { padding: 0.5rem 1rem; border-radius: 8px; font-weight: 600; font-size: 13px; cursor: pointer; transition: all 0.15s; border: 1px solid #30363d; background: #161b22; color: #8b949e; }
    .nav-tab:hover { background: #21262d; color: #e6edf3; border-color: #484f58; }
    .nav-tab.active { background: linear-gradient(135deg, #fbbf24, #f59e0b); color: #090c10; border-color: transparent; }
    /* Navigation buttons - force dark theme */
    .stButton > button[key="nav_renderer"], .stButton > button[key="nav_trimmer"], .stButton > button[key="nav_gloccy"] { background: #161b22 !important; border: 1px solid #30363d !important; color: #e6edf3 !important; }
    .stButton > button[key="nav_renderer"]:hover, .stButton > button[key="nav_trimmer"]:hover, .stButton > button[key="nav_gloccy"]:hover { background: #21262d !important; border-color: #484f58 !important; }
    .stButton > button[key="nav_renderer"][kind="primary"], .stButton > button[key="nav_trimmer"][kind="primary"], .stButton > button[key="nav_gloccy"][kind="primary"] { background: linear-gradient(135deg, #fbbf24, #f59e0b) !important; border: none !important; color: #090c10 !important; }
</style>
""", unsafe_allow_html=True)


import html

# ===== HELPER FUNCTIONS =====
def wrap_text(text, max_width):
    words = text.strip().split()
    if not words: return ""
    lines = []
    current = words[0]
    for word in words[1:]:
        if len(current) + 1 + len(word) <= max_width:
            current += " " + word
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return "\n".join(lines)


def escape_html(text):
    """Escape text for safe HTML insertion."""
    return html.escape(text).replace('\n', '<br>')


def on_timeline_change():
    st.session_state.elapsed_time = st.session_state.timeline_scrubber
    st.session_state.is_playing = False


# ===== SCENE RENDERER =====
def render_scene_renderer():
    """Original Scene Title Card Renderer."""
    cfg = st.session_state.scene_config
    aspect_class = "16/9" if st.session_state.aspect_ratio == "16:9" else "9/16"
    progress = min(1.0, max(0.0, st.session_state.elapsed_time / 4.0))
    scale = 1.0 + 0.08 * progress if cfg["ken_burns_enabled"] else 1.0
    fade_in, fade_out = 0.5, 0.5
    
    # Opacity: full when editing (not playing), animated when playing
    if st.session_state.is_playing:
        if st.session_state.elapsed_time < fade_in: opacity = max(0, st.session_state.elapsed_time / fade_in)
        elif st.session_state.elapsed_time > 4.0 - fade_out: opacity = max(0, (4.0 - st.session_state.elapsed_time) / fade_out)
        else: opacity = 1.0
    else:
        opacity = 1.0  # Full visibility while editing
    
    wrapped_text = escape_html(wrap_text(cfg["text"], cfg["text_wrap_width"]))
    hex_color = cfg["color"].lstrip('#')
    r, g, b = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    
    # Text shadow color handling
    shadow_hex = cfg.get("text_shadow_color", "#000000").lstrip('#')
    sr, sg, sb = tuple(int(shadow_hex[i:i+2], 16) for i in (0, 2, 4))
    shadow_rgba = f"rgba({sr},{sg},{sb},0.92)"
    shadow_rgba2 = f"rgba({sr},{sg},{sb},0.95)"
    
    # Background image handling
    bg_image = cfg.get("bg_image", "")
    bg_image_style = f'background-image:url("assets/backgrounds/{bg_image}");background-size:cover;background-position:center;' if bg_image else ""

    left_col, right_col = st.columns([8, 4])

    with left_col:
        st.html(f"""
        <div class="viewport-container">
        <div style="background:#0d1117;border:1px solid #30363d;border-radius:24px;padding:1.5rem;box-shadow:0 25px 50px -12px rgba(0,0,0,0.25);">
            <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:1rem;margin-bottom:1rem;font-size:12px;color:#8b949e;">
                <div style="display:flex;align-items:center;gap:8px;">
                    <div style="width:8px;height:8px;border-radius:50%;background:#34d399;animation:pulse 2s infinite;"></div>
                    <span style="font-family:'JetBrains Mono',monospace;">{'1920 × 1080 px' if st.session_state.aspect_ratio=='16:9' else '1080 × 1920 px'}</span>
                    <span style="color:#484f58;">•</span>
                    <span style="font-family:'JetBrains Mono',monospace;">Scale: {int(100 * (720/1280 if st.session_state.aspect_ratio=='16:9' else 500/1080))}%</span>
                </div>
            </div>
            <div style="background:#06080b;border:1px solid rgba(48,54,61,0.9);border-radius:16px;padding:1rem;min-height:380px;position:relative;overflow:hidden;">
                <div style="width:100%;background:{cfg['color']};border-radius:12px;position:relative;overflow:hidden;aspect-ratio:{aspect_class};{bg_image_style}">
                    <!-- Background image (if selected) -->
                    {f'<img src="assets/backgrounds/{bg_image}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;z-index:0;" alt="Background">' if bg_image else ''}
                    <!-- Gold bullion canvas background -->
                    <canvas id="gold-bg-canvas" style="position:absolute;inset:0;width:100%;height:100%;filter:{'blur(12px)' if cfg['blur_background'] else 'none'};transform-origin:center;transform:scale({scale:.4f});transition:transform 0.1s linear;z-index:1;"></canvas>
                    <div style="position:absolute;inset:0;background:linear-gradient(to top,rgba(13,17,23,0.75),rgba(13,17,23,0.3),rgba(13,17,23,0.65));z-index:2;"></div>
                    <div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding:1rem;pointer-events:none;z-index:10;opacity:{opacity:.3f};">
                        <div style="background:rgba({r},{g},{b},{cfg['text_bg_opacity']});padding:0.45em 0.85em;border-radius:0.22em;">
                            <div class="viewport-text {'no-shadow' if not cfg['text_shadow'] else ''}" style="--viewport-text-color:{cfg['text_color']};font-weight:800;letter-spacing:0.02em;text-transform:uppercase;white-space:pre-wrap;line-height:1.22;text-align:center;font-size:{cfg['text_size']}px;text-shadow:{'0 3px 12px ' + shadow_rgba + ', 0 1px 3px ' + shadow_rgba2 if cfg['text_shadow'] else 'none'};">
{wrapped_text}
                            </div>
                        </div>
                    </div>
                    <div style="position:absolute;bottom:1.5rem;left:50%;transform:translateX(-50%);z-index:20;max-width:90%;padding:0.75rem 1rem;border-radius:9999px;background:rgba(0,0,0,0.75);border:1px solid rgba(255,255,255,0.1);backdrop-filter:blur(12px);font-size:12px;color:#e2e8f0;display:flex;align-items:center;gap:8px;box-shadow:0 10px 15px -3px rgba(0,0,0,0.1);">
                        <span style="color:#fbbf24;">🎙️</span>
                        <span style="font-style:italic;">"{cfg['voice_text']}"</span>
                    </div>
                </div>
            </div>
            <div style="margin-top:1.5rem;background:#161b22;border:1px solid #30363d;border-radius:16px;padding:1rem;">
                <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:0.75rem;font-size:12px;">
                    <div style="display:flex;align-items:center;gap:8px;">
                        <button style="width:36px;height:36px;border-radius:12px;background:#1f2937;border:none;color:white;display:flex;align-items:center;justify-content:center;cursor:pointer;" disabled>{'❚❚' if st.session_state.is_playing else '▶'}</button>
                        <span style="font-family:'JetBrains Mono',monospace;color:#8b949e;">{st.session_state.elapsed_time:.2f}s / 4.00s</span>
                    </div>
                    <div style="display:flex;flex-wrap:wrap;gap:6px;font-size:10px;">
                        <span style="padding:3px 8px;border-radius:9999px;background:rgba(48,54,61,0.9);color:#fbbf24;">Fade In: 0.5s</span>
                        <span style="padding:3px 8px;border-radius:9999px;background:rgba(48,54,61,0.9);color:#38bdf8;">Ken Burns: 1.0 → 1.08</span>
                        <span style="padding:3px 8px;border-radius:9999px;background:rgba(48,54,61,0.9);color:#fb7185;">Fade Out: 0.5s</span>
                    </div>
                </div>
            </div>
        </div>
        <style>@keyframes pulse {{0%,100%{{opacity:1}}50%{{opacity:0.5}}}}</style>
        </div>
        <script>
        (function() {{
            const canvas = document.getElementById('gold-bg-canvas');
            if (!canvas) return;
            const ctx = canvas.getContext('2d');
            const w = (canvas.width = 1280);
            const h = (canvas.height = 720);
            
            // Deep warm dark base
            const bgGrad = ctx.createRadialGradient(w * 0.5, h * 0.45, 60, w * 0.5, h * 0.5, w * 0.75);
            bgGrad.addColorStop(0, '#3d2a08');
            bgGrad.addColorStop(0.55, '#1d1405');
            bgGrad.addColorStop(1, '#090b0f');
            ctx.fillStyle = bgGrad;
            ctx.fillRect(0, 0, w, h);
            
            // Draw stacked 3D gold bars (bullion ingots)
            const bars = [
                {{ x: 240, y: 380, w: 340, h: 120, tilt: -0.08 }},
                {{ x: 560, y: 350, w: 380, h: 135, tilt: 0.05 }},
                {{ x: 390, y: 270, w: 350, h: 120, tilt: -0.02 }},
                {{ x: 750, y: 430, w: 320, h: 115, tilt: 0.11 }},
                {{ x: 140, y: 450, w: 300, h: 110, tilt: -0.14 }}
            ];
            
            bars.forEach((bar) => {{
                ctx.save();
                ctx.translate(bar.x + bar.w / 2, bar.y + bar.h / 2);
                ctx.rotate(bar.tilt);
                ctx.translate(-bar.w / 2, -bar.h / 2);
                
                // Bar shadow
                ctx.fillStyle = 'rgba(0, 0, 0, 0.55)';
                ctx.beginPath();
                ctx.roundRect(10, 18, bar.w, bar.h, 14);
                ctx.fill();
                
                // Main gold gradient face
                const goldGrad = ctx.createLinearGradient(0, 0, bar.w, bar.h);
                goldGrad.addColorStop(0, '#fff099');
                goldGrad.addColorStop(0.25, '#ffd700');
                goldGrad.addColorStop(0.6, '#d49b1a');
                goldGrad.addColorStop(1, '#8a5d08');
                
                ctx.fillStyle = goldGrad;
                ctx.beginPath();
                ctx.roundRect(0, 0, bar.w, bar.h, 12);
                ctx.fill();
                
                // Inner bevel top face
                const innerGrad = ctx.createLinearGradient(0, 0, 0, bar.h * 0.7);
                innerGrad.addColorStop(0, '#ffe866');
                innerGrad.addColorStop(1, '#c78c14');
                ctx.fillStyle = innerGrad;
                ctx.beginPath();
                ctx.roundRect(16, 14, bar.w - 32, bar.h - 32, 8);
                ctx.fill();
                
                // Engraved stamp text on bullion bar
                ctx.fillStyle = 'rgba(115, 74, 4, 0.65)';
                ctx.font = 'bold 20px Inter, sans-serif';
                ctx.textAlign = 'center';
                ctx.fillText('FINE GOLD 999.9', bar.w / 2, bar.h / 2 + 6);
                
                ctx.restore();
            }});
            
            // Draw gleaming gold coins & bokeh sparkles
            const coins = [
                {{ x: 310, y: 520, r: 52 }},
                {{ x: 375, y: 535, r: 48 }},
                {{ x: 860, y: 310, r: 44 }},
                {{ x: 920, y: 520, r: 56 }},
                {{ x: 640, y: 515, r: 50 }}
            ];
            
            coins.forEach((c) => {{
                const coinGrad = ctx.createRadialGradient(c.x - c.r * 0.3, c.y - c.r * 0.3, 5, c.x, c.y, c.r);
                coinGrad.addColorStop(0, '#fff6b3');
                coinGrad.addColorStop(0.5, '#f5c418');
                coinGrad.addColorStop(1, '#9c6908');
                ctx.fillStyle = coinGrad;
                ctx.beginPath();
                ctx.arc(c.x, c.y, c.r, 0, Math.PI * 2);
                ctx.fill();
                
                ctx.strokeStyle = 'rgba(255, 245, 180, 0.6)';
                ctx.lineWidth = 3;
                ctx.beginPath();
                ctx.arc(c.x, c.y, c.r - 8, 0, Math.PI * 2);
                ctx.stroke();
            }});
            
            // Warm golden light bokeh particles
            for (let i = 0; i < 38; i++) {{
                const px = (Math.sin(i * 73.1) * 0.5 + 0.5) * w;
                const py = (Math.cos(i * 41.7) * 0.5 + 0.5) * h;
                const pr = 4 + (i % 18);
                const bokeh = ctx.createRadialGradient(px, py, 0, px, py, pr);
                bokeh.addColorStop(0, 'rgba(255, 225, 110, 0.65)');
                bokeh.addColorStop(1, 'rgba(255, 215, 0, 0)');
                ctx.fillStyle = bokeh;
                ctx.beginPath();
                ctx.arc(px, py, pr, 0, Math.PI * 2);
                ctx.fill();
            }}
        }})();
        </script>
        """, unsafe_allow_javascript=True)
        
        # Timeline scrubber
        st.session_state.timeline_scrubber = st.session_state.elapsed_time
        st.slider(
            "Timeline",
            0.0,
            4.0,
            st.session_state.timeline_scrubber,
            0.01,
            key="timeline_scrubber",
            on_change=on_timeline_change,
            label_visibility="collapsed",
        )
        
        # Play/Pause
        if st.button("❚❚ Pause" if st.session_state.is_playing else "▶ Play", key="play_pause", use_container_width=True):
            st.session_state.is_playing = not st.session_state.is_playing
            if st.session_state.elapsed_time >= 4.0:
                st.session_state.elapsed_time = 0.0
            st.rerun()
        
        # Explanation cards using native Streamlit
        st.markdown("###")
        e1, e2, e3 = st.columns(3)
        with e1:
            with st.container(border=True):
                st.markdown("**1. Line Wrapping (28 chars)**")
                st.caption('`"GOLD & COMMODITY PRICES TODAY"` is 29 chars, so `text_wrap_width: 28` breaks `"TODAY"` onto line 2.')
        with e2:
            with st.container(border=True):
                st.markdown("**2. Backdrop & Contrast**")
                st.caption('Base color `#0d1117` at `0.6` opacity plus `text_shadow` keeps `#ffd700` gold text crisp over blurred bullion.')
        with e3:
            with st.container(border=True):
                st.markdown("**3. Ken Burns Motion**")
                st.caption('Background smoothly scales from `1.00×` to `1.08×` while blurred, adding depth without distracting from the title.')

    with right_col:
        # Control Panel
        st.markdown("**Transform Inspector**")
        st.markdown("---")
        
        # Text input
        st.markdown(f"**text**  \n<span style='font-family:monospace;color:#6e7681;font-size:11px;'>{len(cfg['text'])} chars</span>", unsafe_allow_html=True)
        new_text = st.text_input("text_input", value=cfg["text"], key="input_text", label_visibility="collapsed")
        if new_text != cfg["text"]:
            st.session_state.scene_config["text"] = new_text
            st.rerun()
        
        # text_size
        st.markdown(f"**text_size**  \n<span style='font-family:monospace;color:#fbbf24;font-size:11px;'>{cfg['text_size']}px</span>", unsafe_allow_html=True)
        new_size = st.slider("text_size_slider", 28, 96, cfg["text_size"], key="input_text_size", label_visibility="collapsed")
        if new_size != cfg["text_size"]:
            st.session_state.scene_config["text_size"] = new_size
            st.rerun()
        
        # text_wrap_width
        st.markdown(f"**text_wrap_width**  \n<span style='font-family:monospace;color:#fbbf24;font-size:11px;'>{cfg['text_wrap_width']} chars</span>", unsafe_allow_html=True)
        new_wrap = st.slider("text_wrap_width_slider", 12, 45, cfg["text_wrap_width"], key="input_wrap_width", label_visibility="collapsed")
        if new_wrap != cfg["text_wrap_width"]:
            st.session_state.scene_config["text_wrap_width"] = new_wrap
            st.rerun()
        
        # text_bg_opacity
        st.markdown(f"**text_bg_opacity**  \n<span style='font-family:monospace;color:#fbbf24;font-size:11px;'>{cfg['text_bg_opacity']:.2f}</span>", unsafe_allow_html=True)
        new_opacity = st.slider("text_bg_opacity_slider", 0.0, 1.0, cfg["text_bg_opacity"], 0.05, key="input_bg_opacity", label_visibility="collapsed")
        if new_opacity != cfg["text_bg_opacity"]:
            st.session_state.scene_config["text_bg_opacity"] = new_opacity
            st.rerun()
        
        # Toggles
        c1, c2 = st.columns(2)
        with c1:
            new_blur = st.checkbox("blur_background", value=cfg["blur_background"], key="input_blur")
            if new_blur != cfg["blur_background"]:
                st.session_state.scene_config["blur_background"] = new_blur
                st.rerun()
            new_shadow = st.checkbox("text_shadow", value=cfg["text_shadow"], key="input_shadow")
            if new_shadow != cfg["text_shadow"]:
                st.session_state.scene_config["text_shadow"] = new_shadow
                st.rerun()
        with c2:
            new_ken = st.checkbox("ken_burns.enabled (1.0→1.08)", value=cfg["ken_burns_enabled"], key="input_ken_burns")
            if new_ken != cfg["ken_burns_enabled"]:
                st.session_state.scene_config["ken_burns_enabled"] = new_ken
                st.rerun()
        
        # Text shadow color picker (only show if shadow enabled)
        if cfg["text_shadow"]:
            st.caption(f"Current text_shadow_color: `{cfg['text_shadow_color']}`")
            def on_shadow_color_change():
                st.session_state.scene_config["text_shadow_color"] = st.session_state.input_shadow_color
            st.color_picker("text_shadow_color", key="input_shadow_color", on_change=on_shadow_color_change)
        
        # Color pickers
        cc1, cc2 = st.columns(2)
        with cc1:
            st.caption(f"Current text_color: `{st.session_state.scene_config['text_color']}`")
            def on_text_color_change():
                print(f"[TERMINAL DEBUG] text_color changed to: {st.session_state.input_text_color}")
                st.session_state.scene_config["text_color"] = st.session_state.input_text_color
            st.color_picker("text_color", key="input_text_color", on_change=on_text_color_change)
        with cc2:
            st.caption(f"Current bg color: `{st.session_state.scene_config['color']}`")
            def on_bg_color_change():
                print(f"[TERMINAL DEBUG] bg color changed to: {st.session_state.input_base_color}")
                st.session_state.scene_config["color"] = st.session_state.input_base_color
            st.color_picker("color (bg)", key="input_base_color", on_change=on_bg_color_change)
        
        # Background image selector
        st.markdown("---")
        st.markdown("**Background Image**")
        from pathlib import Path
        bg_dir = Path("assets/backgrounds")
        if bg_dir.exists():
            bg_images = [""] + sorted([str(p.relative_to(bg_dir)) for p in bg_dir.rglob("*.png")] + [str(p.relative_to(bg_dir)) for p in bg_dir.rglob("*.jpg")] + [str(p.relative_to(bg_dir)) for p in bg_dir.rglob("*.jpeg")])
            current_bg = cfg.get("bg_image", "")
            if current_bg and current_bg not in bg_images:
                bg_images = [current_bg] + bg_images
            selected_bg = st.selectbox(
                "Background Image",
                options=bg_images,
                format_func=lambda x: x if x else "None (Canvas Only)",
                index=bg_images.index(current_bg) if current_bg in bg_images else 0,
                key="bg_image_select"
            )
            if selected_bg != cfg.get("bg_image", ""):
                st.session_state.scene_config["bg_image"] = selected_bg
                st.rerun()
        else:
            st.caption("No assets/backgrounds folder found")
        
        # Reset
        if st.button("Reset to Original", key="reset_defaults", use_container_width=True):
            st.session_state.scene_config = renderer_defaults["scene_config"].copy()
            st.session_state.aspect_ratio = "16:9"
            st.session_state.elapsed_time = 0.0
            st.session_state.is_playing = True
            st.rerun()
        
        # Live JSON Output
        st.markdown("**Active Scene JSON**")
        active_config = {
            "color": cfg["color"],
            "text": cfg["text"],
            "voice_text": cfg["voice_text"],
            "transform": {
                "text_position": "center",
                "text_size": cfg["text_size"],
                "text_color": cfg["text_color"],
                "text_shadow_color": cfg.get("text_shadow_color", "#000000"),
                "fade_in": 0.5, "fade_out": 0.5,
                "ken_burns": {"enabled": cfg["ken_burns_enabled"], "zoom_start": 1.0, "zoom_end": 1.08},
                "blur_background": cfg["blur_background"], "fit": "cover",
                "text_wrap_width": cfg["text_wrap_width"],
                "text_shadow": cfg["text_shadow"],
                "text_bg_opacity": cfg["text_bg_opacity"]
            },
            "image": f"assets/backgrounds/{cfg['bg_image']}" if cfg.get("bg_image") else "assets/backgrounds/indian-gold-price-today/scene-01-1.png"
        }
        json_str = json.dumps(active_config, indent=2)
        c_j1, c_j2 = st.columns([10, 1])
        with c_j1:
            st.code(json_str, language="json")
        with c_j2:
            if st.button("📋", key="copy_json", use_container_width=True, help="Copy JSON"):
                st.toast("JSON copied!")

    # Voiceover & Guides
    with right_col:
        with st.expander("Voiceover & Guides", expanded=False):
            st.session_state.speak_voiceover = st.checkbox("Speak Voiceover (Web Speech API)", value=st.session_state.speak_voiceover)
            st.session_state.show_guides = st.checkbox("Show Safe Guides", value=st.session_state.show_guides)

    # Auto-advance
    if st.session_state.is_playing and st.session_state.elapsed_time < 4.0:
        import time
        time.sleep(0.1)
        st.session_state.elapsed_time = min(4.0, st.session_state.elapsed_time + 0.1)
        if st.session_state.elapsed_time >= 4.0:
            st.session_state.is_playing = False
        st.rerun()


# ===== SESSION STATE INIT =====
renderer_defaults = {
    "scene_config": {
        "color": "#0d1117",
        "text": "GOLD & COMMODITY PRICES TODAY",
        "voice_text": "Today's gold and commodity prices in India.",
        "text_size": 56,
        "text_wrap_width": 28,
        "text_bg_opacity": 0.6,
        "blur_background": True,
        "text_shadow": True,
        "text_shadow_color": "#000000",
        "ken_burns_enabled": True,
        "text_color": "#ffd700",
        "bg_image": "",
    },
    "aspect_ratio": "16:9",
    "elapsed_time": 0.0,
    "is_playing": False,
    "show_guides": False,
    "speak_voiceover": False,
}

for k, v in renderer_defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# Init color picker keys
if "input_text_color" not in st.session_state:
    st.session_state.input_text_color = st.session_state.scene_config["text_color"]
if "input_base_color" not in st.session_state:
    st.session_state.input_base_color = st.session_state.scene_config["color"]
if "input_shadow_color" not in st.session_state:
    st.session_state.input_shadow_color = st.session_state.scene_config.get("text_shadow_color", "#000000")

# Navigation state
if "active_tool" not in st.session_state:
    st.session_state.active_tool = "renderer"


# ===== NAVIGATION HEADER =====
st.markdown('<div class="fixed-header">', unsafe_allow_html=True)
col_nav1, col_nav2 = st.columns([4, 1])

with col_nav1:
    st.markdown(f"""
    <div class="nav-tabs">
        <span class="nav-tab {'active' if st.session_state.active_tool == 'renderer' else ''}">🎬 Scene Renderer</span>
        <span class="nav-tab {'active' if st.session_state.active_tool == 'trimmer' else ''}">✂ Video Trimmer</span>
        <span class="nav-tab {'active' if st.session_state.active_tool == 'gloccy' else ''}">✨ Download &amp; Gloccy</span>
    </div>
    """, unsafe_allow_html=True)

# Navigation buttons
nav_col1, nav_col2, nav_col3, nav_col4 = st.columns([2, 2, 2, 4])
with nav_col1:
    if st.button("🎬 Scene Renderer", key="nav_renderer", use_container_width=True, 
                 type="primary" if st.session_state.active_tool == "renderer" else "secondary"):
        st.session_state.active_tool = "renderer"
        st.rerun()
with nav_col2:
    if st.button("✂ Video Trimmer", key="nav_trimmer", use_container_width=True,
                 type="primary" if st.session_state.active_tool == "trimmer" else "secondary"):
        st.session_state.active_tool = "trimmer"
        st.rerun()
with nav_col3:
    if st.button("✨ Download & Gloccy", key="nav_gloccy", use_container_width=True,
                 type="primary" if st.session_state.active_tool == "gloccy" else "secondary"):
        st.session_state.active_tool = "gloccy"
        st.rerun()

st.markdown('</div>', unsafe_allow_html=True)

# ===== MAIN CONTENT BASED ON ACTIVE TOOL =====
st.markdown('<div class="main-content">', unsafe_allow_html=True)

if st.session_state.active_tool == "renderer":
    render_scene_renderer()
elif st.session_state.active_tool == "trimmer":
    render_video_trimmer()
else:
    render_gloccy_ui()

st.markdown('</div>', unsafe_allow_html=True)