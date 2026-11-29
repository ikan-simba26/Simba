/**
 * A slow three.js scene behind the logo while SIMBA opens, and behind the
 * first-time welcome (2026-11-29, Raham's request for a more modern look).
 *
 * Calm by design: SIMBA is for people a busy screen overwhelms, so it moves at
 * walking pace, holds two colours from the theme, never flashes and takes no
 * presses. It is drawn only where there is nothing to read yet (the splash) or
 * behind a single question (the welcome) — never on a task screen. Under
 * reduced motion, or with no WebGL, it is simply not drawn.
 */

import { useReducedMotion } from "framer-motion";
import { useEffect, useRef } from "react";
import {
  AdditiveBlending, BufferAttribute, BufferGeometry, Color, Group, IcosahedronGeometry,
  LineBasicMaterial, LineSegments, NormalBlending, PerspectiveCamera, Points, PointsMaterial, Scene,
  WebGLRenderer, WireframeGeometry,
} from "three";

/** The theme's accent, read once, so the scene follows light and dark. */
function themeColour(name: string, fallback: string): Color {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  try {
    return new Color(value || fallback);
  } catch {
    return new Color(fallback);
  }
}

/** Points on a sphere's shell, a little scattered, so it reads as a cloud. */
function shell(count: number, radius: number): Float32Array {
  const out = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    // Fibonacci sphere: even, with no poles bunched up.
    const y = 1 - (i / (count - 1)) * 2;
    const r = Math.sqrt(1 - y * y);
    const theta = i * 2.399963229728653;
    const jitter = radius * (0.92 + Math.random() * 0.16);
    out[i * 3] = Math.cos(theta) * r * jitter;
    out[i * 3 + 1] = y * jitter;
    out[i * 3 + 2] = Math.sin(theta) * r * jitter;
  }
  return out;
}

export function Scene3D({ intensity = 1, testId = "scene-3d" }:
                        { intensity?: number; testId?: string }) {
  const host = useRef<HTMLDivElement>(null);
  const reduce = useReducedMotion() ?? false;

  useEffect(() => {
    const el = host.current;
    if (!el || reduce) return;

    let renderer: WebGLRenderer;
    try {
      renderer = new WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
    } catch {
      return; // No WebGL: the plain canvas behind it is the whole screen.
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
    renderer.setClearColor(0x000000, 0);
    el.appendChild(renderer.domElement);

    const scene = new Scene();
    const camera = new PerspectiveCamera(45, 1, 0.1, 100);
    camera.position.set(0, 0, 9);

    const accent = themeColour("--accent", "#1f5a43");
    // On a light canvas light dots vanish, and adding light to light shows
    // nothing: there the dots are the accent itself, drawn normally.
    const dark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    const soft = dark ? accent.clone().lerp(new Color("#ffffff"), 0.35) : accent.clone();

    const group = new Group();
    scene.add(group);

    const cloud = new BufferGeometry();
    cloud.setAttribute("position", new BufferAttribute(shell(900, 3.2), 3));
    const dots = new Points(cloud, new PointsMaterial({
      color: soft, size: dark ? 0.045 : 0.055, transparent: true,
      opacity: (dark ? 0.55 : 0.45) * intensity, depthWrite: false,
      blending: dark ? AdditiveBlending : NormalBlending,
    }));
    group.add(dots);

    const coreGeo = new WireframeGeometry(new IcosahedronGeometry(1.9, 1));
    const core = new LineSegments(coreGeo, new LineBasicMaterial({
      color: accent, transparent: true, opacity: 0.22 * intensity,
    }));
    group.add(core);

    const size = () => {
      const { clientWidth: w, clientHeight: h } = el;
      if (!w || !h) return;
      renderer.setSize(w, h, false);
      renderer.domElement.style.width = "100%";
      renderer.domElement.style.height = "100%";
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    };
    size();
    const watch = new ResizeObserver(size);
    watch.observe(el);

    let frame = 0;
    let last = performance.now();
    const tick = (now: number) => {
      frame = requestAnimationFrame(tick);
      if (document.hidden) { last = now; return; }
      const dt = Math.min((now - last) / 1000, 0.1);
      last = now;
      // Walking pace: a full turn takes about three minutes.
      group.rotation.y += dt * 0.035;
      core.rotation.x -= dt * 0.02;
      const breathe = 1 + Math.sin(now / 2600) * 0.025;
      dots.scale.setScalar(breathe);
      renderer.render(scene, camera);
    };
    frame = requestAnimationFrame(tick);

    return () => {
      cancelAnimationFrame(frame);
      watch.disconnect();
      cloud.dispose();
      coreGeo.dispose();
      (dots.material as PointsMaterial).dispose();
      (core.material as LineBasicMaterial).dispose();
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, [reduce, intensity]);

  return <div ref={host} aria-hidden="true" data-testid={testId}
              className="pointer-events-none absolute inset-0" />;
}
