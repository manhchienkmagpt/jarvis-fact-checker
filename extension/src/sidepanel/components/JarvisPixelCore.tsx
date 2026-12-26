import { useEffect, useRef } from "react";

interface JarvisPixelCoreProps {
  size?: number;
  state?: "standby" | "thinking" | "listening" | "offline";
  showTitle?: boolean;
}

export function JarvisPixelCore({
  size = 196,
  state = "standby",
  showTitle = true,
}: JarvisPixelCoreProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    // Crisp low-res pixel art grid scaled cleanly via CSS image-rendering: pixelated
    const grid = showTitle ? 96 : 36;
    canvas.width = grid;
    canvas.height = grid;
    const cx = grid / 2;
    const cy = grid / 2;

    let rafId = 0;
    let tick = 0;

    const plot = (x: number, y: number, color: string, w = 1, h = 1) => {
      ctx.fillStyle = color;
      ctx.fillRect(Math.round(x), Math.round(y), w, h);
    };

    const drawPixelArc = (
      radius: number,
      thickness: number,
      startDeg: number,
      endDeg: number,
      color: string,
      stepDeg = 2
    ) => {
      for (let a = startDeg; a <= endDeg; a += stepDeg) {
        const rad = (a * Math.PI) / 180;
        for (let r = radius; r < radius + thickness; r += 0.9) {
          plot(cx + Math.cos(rad) * r, cy + Math.sin(rad) * r, color);
        }
      }
    };

    const render = () => {
      tick += 1;
      const speed = state === "thinking" ? 2.4 : state === "listening" ? 1.8 : 0.55;
      // Quantize angle for authentic pixel-game stepped rotation
      const rotCW = Math.floor((tick * speed) / 3) * 3;
      const rotCCW = -Math.floor((tick * speed * 1.25) / 3) * 3;

      ctx.clearRect(0, 0, grid, grid);

      const primaryCyan = state === "offline" ? "#f43f5e" : "#4bf3ff";
      const midBlue = state === "offline" ? "#9f1239" : "#0ea5e9";
      const deepTeal = state === "offline" ? "#4c0519" : "#0c344d";
      const accentAmber = state === "listening" ? "#34d399" : "#f59e0b";

      const scale = grid / 96;

      // Subtle pixel blueprint grid & crosshairs on hero core
      if (showTitle) {
        ctx.fillStyle = "rgba(56, 232, 255, 0.08)";
        for (let i = 8; i < grid; i += 12) {
          ctx.fillRect(i, 0, 1, grid);
          ctx.fillRect(0, i, grid, 1);
        }
        // Subtle radial glow pixels
        const pulse = 0.12 + 0.06 * Math.sin(tick * 0.06);
        ctx.fillStyle = state === "offline" ? `rgba(244,63,94,${pulse})` : `rgba(14,165,233,${pulse})`;
        drawPixelArc(16 * scale, 18 * scale, 0, 360, ctx.fillStyle, 6);
      }

      // 1. Outer notched cyan HUD ring (clockwise)
      drawPixelArc(42 * scale, Math.max(1, 2.2 * scale), rotCW + 0, rotCW + 125, primaryCyan, 2);
      drawPixelArc(42 * scale, Math.max(1, 2.2 * scale), rotCW + 145, rotCW + 255, primaryCyan, 2);
      drawPixelArc(42 * scale, Math.max(1, 2.2 * scale), rotCW + 275, rotCW + 345, primaryCyan, 2);

      // Outer structural brackets
      drawPixelArc(45 * scale, Math.max(1, 1.5 * scale), rotCW + 20, rotCW + 58, "#9ef9ff", 3);
      drawPixelArc(45 * scale, Math.max(1, 1.5 * scale), rotCW + 200, rotCW + 238, "#9ef9ff", 3);

      // 2. Segmented electric-blue thick mid ring (counter-clockwise)
      for (let seg = 0; seg < 6; seg++) {
        const s = rotCCW + seg * 60;
        drawPixelArc(33 * scale, Math.max(1, 4.5 * scale), s + 6, s + 44, midBlue, 3);
      }

      // 3. Pixel tick ring
      for (let deg = 0; deg < 360; deg += 12) {
        const rad = ((deg + rotCW * 0.5) * Math.PI) / 180;
        const r1 = 38.5 * scale;
        const r2 = 40.5 * scale;
        plot(cx + Math.cos(rad) * r1, cy + Math.sin(rad) * r1, deepTeal);
        plot(cx + Math.cos(rad) * r2, cy + Math.sin(rad) * r2, "#22d3ee");
      }

      // 4. Iconic Iron-Man Amber calibration arc & dots (matching reference image!)
      drawPixelArc(27 * scale, Math.max(1, 1.8 * scale), rotCCW + 140, rotCCW + 245, accentAmber, 3);
      for (let d = 0; d < 5; d++) {
        const rad = ((rotCW + 250 + d * 12) * Math.PI) / 180;
        plot(cx + Math.cos(rad) * (29 * scale), cy + Math.sin(rad) * (29 * scale), "#fde047", Math.max(1, Math.round(1.5 * scale)), Math.max(1, Math.round(1.5 * scale)));
      }

      // 5. Inner bright cyan core ring
      drawPixelArc(22 * scale, Math.max(1, 2 * scale), 0, 358, "#7cf7ff", 3);
      drawPixelArc(17 * scale, Math.max(1, 1.2 * scale), rotCW, rotCW + 290, deepTeal, 4);

      // Reactive audio bars when listening
      if (state === "listening" && showTitle) {
        for (let b = -3; b <= 3; b++) {
          const h = 3 + Math.abs(Math.round(Math.sin(tick * 0.25 + b * 1.1) * 7));
          plot(cx + b * 4 - 1, cy + 12 - h / 2, accentAmber, 2, h);
        }
      }

      if (!showTitle) {
        // Mini glowing pixel center dot for header icon
        plot(cx - 2, cy - 2, primaryCyan, 4, 4);
        plot(cx - 1, cy - 1, "#ffffff", 2, 2);
      }

      rafId = window.requestAnimationFrame(render);
    };

    rafId = window.requestAnimationFrame(render);
    return () => window.cancelAnimationFrame(rafId);
  }, [state, showTitle]);

  return (
    <div
      className="relative inline-flex items-center justify-center select-none"
      style={{ width: size, height: size }}
    >
      <canvas
        ref={canvasRef}
        className="pixel-art h-full w-full"
        style={{ width: size, height: size }}
      />
      {showTitle && (
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span className="pixel-font pixel-glow-text rounded bg-[#050c14]/75 px-2 py-0.5 text-[15px] font-black tracking-[0.22em] text-[#e6fcff]">
            J.A.R.V.I.S.
          </span>
        </div>
      )}
    </div>
  );
}
