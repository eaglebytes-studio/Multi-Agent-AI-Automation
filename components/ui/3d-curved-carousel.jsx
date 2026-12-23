'use client';

import * as React from 'react';

export function wrap(index, count) {
  return count > 0 ? ((index % count) + count) % count : 0;
}

export function offsetOf(index, position, count) {
  if (count <= 0) return 0;
  return wrap(index - position + count / 2, count) - count / 2;
}

export function restFor(position, velocity, max = 3) {
  return Math.round(position + Math.max(-max, Math.min(max, velocity * 0.18)));
}

export function springStep(position, velocity, target, dt, omega = 11) {
  const acceleration = (target - position) * omega * omega - velocity * 2 * omega;
  const nextVelocity = velocity + acceleration * dt;
  return [position + nextVelocity * dt, nextVelocity];
}

export function cardSize(width, height) {
  const cardWidth = Math.min(width < 640 ? width * 0.56 : width * 0.22, height * 0.34);
  return [Math.round(cardWidth), Math.round(cardWidth * 1.25)];
}

const VERTEX_SHADER =
  'attribute vec2 aPos;' +
  'uniform vec2 uRes;uniform vec2 uSize;uniform float uX;uniform float uBend;uniform float uVel;uniform float uIntro;uniform float uLift;' +
  'varying vec2 vUv;varying float vX;' +
  'void main(){' +
  'vec2 p=vec2(uX+(aPos.x-.5)*uSize.x,(aPos.y-.5)*uSize.y);' +
  'p.y-=(1.-uIntro)*uSize.y*.9;' +
  'vec2 n=p/(uRes*.5);' +
  'float x=clamp(n.x,-1.4,1.4);' +
  'n.y*=1.+uBend*x*x;' +
  'n.y+=uVel*.05*sin(aPos.x*3.14159)*(aPos.y-.5);' +
  'n.x*=1.-.06*uBend*x*x;n.y+=uLift;' +
  'vUv=aPos;vX=x;' +
  'gl_Position=vec4(n,0.,1.);}';

const FRAGMENT_SHADER =
  'precision highp float;' +
  'uniform sampler2D uTex;uniform vec2 uSize;uniform float uAspect;uniform float uVel;uniform float uIntro;uniform float uShift;uniform float uReady;' +
  'varying vec2 vUv;varying float vX;' +
  'float box(vec2 q,vec2 b,float r){vec2 d=abs(q)-b+r;return length(max(d,0.))+min(max(d.x,d.y),0.)-r;}' +
  'void main(){' +
  'float a=uSize.x/uSize.y;vec2 uv=vUv-.5;' +
  'if(uAspect>a)uv.x*=a/uAspect;else uv.y*=uAspect/a;' +
  'uv=uv/1.12+.5;uv.x+=uShift;' +
  'float ca=(.0012+.0045*vX*vX)*(1.+abs(uVel)*1.2);' +
  'vec3 c=vec3(texture2D(uTex,uv+vec2(ca,0.)).r,texture2D(uTex,uv).g,texture2D(uTex,uv-vec2(ca,0.)).b);' +
  'c=mix(vec3(.11,.11,.12),c,uReady);' +
  'c*=1.-.42*min(1.,vX*vX);' +
  'float d=box((vUv-.5)*uSize,uSize*.5,14.);' +
  'float rim=smoothstep(-5.,0.,d);' +
  'c+=rim*.10;' +
  'c+=.07*smoothstep(.55,1.,vUv.y)*(1.-abs(vX));' +
  'float al=(1.-smoothstep(-.75,.75,d))*uIntro;' +
  'gl_FragColor=vec4(c*al,al);}';

const COMPONENT_CSS = `
.clc-root{position:relative;width:100%;overflow:hidden;isolation:isolate;outline:none;user-select:none;-webkit-user-select:none;font-family:ui-sans-serif,system-ui,sans-serif}
.clc-root:focus-visible{box-shadow:inset 0 0 0 2px var(--clc-ink)}
.clc-glow{position:absolute;inset:-20%;background:radial-gradient(50% 40% at 50% 46%,rgba(255,240,220,.07),transparent 70%);pointer-events:none}
.clc-grain{position:absolute;inset:0;opacity:.07;mix-blend-mode:overlay;pointer-events:none;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}
.clc-canvas{position:absolute;inset:0;width:100%;height:100%;display:block;cursor:grab;touch-action:pan-y}
.clc-canvas:active{cursor:grabbing}
.clc-ctl{position:absolute;right:clamp(20px,4vw,48px);bottom:clamp(20px,4vw,40px);display:flex;align-items:center;gap:10px;color:var(--clc-ink);z-index:2}
.clc-btns{display:flex;gap:10px}
.clc-btn{width:46px;height:46px;border-radius:999px;display:grid;place-items:center;color:var(--clc-ink);cursor:pointer;background:linear-gradient(180deg,rgba(255,255,255,.14),rgba(255,255,255,.03));border:1px solid rgba(255,255,255,.14);box-shadow:inset 0 1px 0 rgba(255,255,255,.22),0 10px 30px -10px rgba(0,0,0,.7);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);transition:transform .35s cubic-bezier(.3,1.6,.5,1),background .3s ease,border-color .3s ease}
.clc-btn:hover{transform:translateY(-2px) scale(1.06);background:linear-gradient(180deg,rgba(255,255,255,.22),rgba(255,255,255,.06));border-color:rgba(255,255,255,.3)}
.clc-btn:active{transform:scale(.94)}
.clc-btn:focus-visible{outline:2px solid var(--clc-ink);outline-offset:3px}
.clc-btn svg{width:18px;height:18px}
.clc-fallback{position:absolute;left:50%;top:50%;width:min(62vw,360px);aspect-ratio:4/5;transform:translate(-50%,-50%);object-fit:cover;border-radius:14px;max-width:none}
.clc-sr{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(max-width:700px){.clc-ctl{right:20px;bottom:calc(86px + env(safe-area-inset-bottom,0px))}}
@media(prefers-reduced-motion:reduce){.clc-btn{transition:opacity .2s ease}}
`;

function createShader(gl, type, source) {
  const compiledShader = gl.createShader(type);
  if (!compiledShader) return null;
  gl.shaderSource(compiledShader, source);
  gl.compileShader(compiledShader);
  if (!gl.getShaderParameter(compiledShader, gl.COMPILE_STATUS)) {
    console.error('Curved project carousel shader failed:', gl.getShaderInfoLog(compiledShader));
    gl.deleteShader(compiledShader);
    return null;
  }
  return compiledShader;
}

function createGrid(segmentsX, segmentsY) {
  const vertices = [];
  for (let y = 0; y < segmentsY; y += 1) {
    for (let x = 0; x < segmentsX; x += 1) {
      const x0 = x / segmentsX;
      const x1 = (x + 1) / segmentsX;
      const y0 = y / segmentsY;
      const y1 = (y + 1) / segmentsY;
      vertices.push(x0, y0, x1, y0, x0, y1, x0, y1, x1, y0, x1, y1);
    }
  }
  return new Float32Array(vertices);
}

export default function CurvedLensCarousel({
  slides,
  label = 'Selected projects',
  bend = 0.55,
  background = '#0e0e10',
  ink = '#f3ede4',
  height = '76svh',
  className = '',
  onChange,
  scrollDriven = false
}) {
  const count = slides.length;
  const rootRef = React.useRef(null);
  const canvasRef = React.useRef(null);
  const onChangeRef = React.useRef(null);
  const goRef = React.useRef(() => {});
  const [index, setIndex] = React.useState(0);
  const [noWebGL, setNoWebGL] = React.useState(false);
  onChangeRef.current = onChange;

  React.useEffect(() => {
    const root = rootRef.current;
    const canvas = canvasRef.current;
    if (!root || !canvas || count === 0) return undefined;

    let disposed = false;
    let raf = 0;
    const moveWithoutWebGL = (direction) => {
      setIndex((current) => {
        const next = wrap(current + direction, count);
        onChangeRef.current?.(next);
        return next;
      });
    };
    goRef.current = moveWithoutWebGL;

    const gl = canvas.getContext('webgl', {
      premultipliedAlpha: true,
      antialias: true,
      alpha: true
    });
    if (!gl) {
      console.warn('WebGL is unavailable; showing a static project preview.');
      setNoWebGL(true);
      return () => {
        disposed = true;
      };
    }

    const vertexShader = createShader(gl, gl.VERTEX_SHADER, VERTEX_SHADER);
    const fragmentShader = createShader(gl, gl.FRAGMENT_SHADER, FRAGMENT_SHADER);
    const program = gl.createProgram();
    if (!vertexShader || !fragmentShader || !program) {
      if (vertexShader) gl.deleteShader(vertexShader);
      if (fragmentShader) gl.deleteShader(fragmentShader);
      if (program) gl.deleteProgram(program);
      console.error('Curved project carousel could not initialize WebGL; showing a static preview.');
      setNoWebGL(true);
      return () => {
        disposed = true;
      };
    }

    gl.attachShader(program, vertexShader);
    gl.attachShader(program, fragmentShader);
    gl.linkProgram(program);
    gl.deleteShader(vertexShader);
    gl.deleteShader(fragmentShader);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      console.error('Curved project carousel program failed:', gl.getProgramInfoLog(program));
      gl.deleteProgram(program);
      setNoWebGL(true);
      return () => {
        disposed = true;
      };
    }

    gl.useProgram(program);
    const mesh = createGrid(36, 12);
    const buffer = gl.createBuffer();
    if (!buffer) {
      gl.deleteProgram(program);
      console.error('Curved project carousel could not create its WebGL buffer.');
      setNoWebGL(true);
      return () => {
        disposed = true;
      };
    }
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, mesh, gl.STATIC_DRAW);
    const positionLocation = gl.getAttribLocation(program, 'aPos');
    gl.enableVertexAttribArray(positionLocation);
    gl.vertexAttribPointer(positionLocation, 2, gl.FLOAT, false, 0, 0);

    const uniforms = {};
    for (const name of ['uRes', 'uSize', 'uX', 'uBend', 'uVel', 'uIntro', 'uTex', 'uAspect', 'uShift', 'uReady', 'uLift']) {
      uniforms[name] = gl.getUniformLocation(program, name);
    }
    gl.uniform1i(uniforms.uTex, 0);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);

    const textures = slides.map((slide) => {
      const texture = gl.createTexture();
      if (!texture) {
        console.error('Curved project carousel could not create an image texture.');
        return { texture: null, aspect: 0.8, ready: false };
      }
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([28, 28, 30, 255]));
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);

      const entry = { texture, aspect: 0.8, ready: false };
      const image = new Image();
      image.crossOrigin = 'anonymous';
      image.decoding = 'async';
      image.onload = () => {
        if (disposed) return;
        gl.bindTexture(gl.TEXTURE_2D, texture);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image);
        entry.aspect = image.naturalWidth / image.naturalHeight;
        entry.ready = true;
        kick();
      };
      image.onerror = () => console.error(`Curved project carousel image failed to load: ${slide.image}`);
      image.src = slide.image;
      return entry;
    });

    let width = 1;
    let heightPx = 1;
    let dpr = 1;
    let cardWidth = 1;
    let cardHeight = 1;
    let gap = 1;
    let position = 0;
    let velocity = 0;
    let target = 0;
    let intro = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 1 : 0;
    let introStart = -1;
    let dragging = false;
    let dragX = 0;
    let dragY = 0;
    let dragPosition = 0;
    let lastX = 0;
    let lastTime = 0;
    let flick = 0;
    let lastFrame = 0;
    let visible = true;
    let currentIndex = 0;
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

    const resize = (nextWidth, nextHeight) => {
      width = Math.max(1, nextWidth);
      heightPx = Math.max(1, nextHeight);
      dpr = Math.min(2, window.devicePixelRatio || 1);
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(heightPx * dpr);
      [cardWidth, cardHeight] = cardSize(width, heightPx);
      gap = cardWidth * 0.14;
      gl.viewport(0, 0, canvas.width, canvas.height);
      kick();
    };

    const draw = () => {
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniform2f(uniforms.uRes, width, heightPx);
      gl.uniform2f(uniforms.uSize, cardWidth, cardHeight);
      gl.uniform1f(uniforms.uBend, bend);
      gl.uniform1f(uniforms.uVel, reducedMotion.matches ? 0 : Math.max(-1, Math.min(1, velocity * 0.12)));
      gl.uniform1f(uniforms.uLift, width < 640 ? 0.3 : 0.15);
      const step = cardWidth + gap;
      for (let slideIndex = 0; slideIndex < count; slideIndex += 1) {
        const distance = offsetOf(slideIndex, position, count);
        const x = distance * step;
        if (Math.abs(x) > width * 0.5 + step * 1.5) continue;
        const progress = Math.max(0, Math.min(1, (intro - Math.abs(distance) * 0.12) / 0.6));
        const ease = 1 - Math.pow(1 - progress, 3);
        if (!textures[slideIndex].texture) continue;
        gl.bindTexture(gl.TEXTURE_2D, textures[slideIndex].texture);
        gl.uniform1f(uniforms.uX, x);
        gl.uniform1f(uniforms.uIntro, ease);
        gl.uniform1f(uniforms.uAspect, textures[slideIndex].aspect);
        gl.uniform1f(uniforms.uReady, textures[slideIndex].ready ? 1 : 0);
        gl.uniform1f(uniforms.uShift, Math.max(-0.05, Math.min(0.05, -distance * 0.035)));
        gl.drawArrays(gl.TRIANGLES, 0, mesh.length / 2);
      }
    };

    const frame = (now) => {
      raf = 0;
      const dt = lastFrame ? Math.min(0.05, (now - lastFrame) / 1000) : 1 / 60;
      lastFrame = now;
      if (intro < 1) {
        if (introStart < 0) introStart = now;
        intro = Math.min(1, (now - introStart) / 900);
      }
      if (!dragging) {
        if (reducedMotion.matches) {
          position = target;
          velocity = 0;
        } else {
          [position, velocity] = springStep(position, velocity, target, dt);
        }
      }
      const nextIndex = wrap(Math.round(position), count);
      if (nextIndex !== currentIndex) {
        currentIndex = nextIndex;
        setIndex(nextIndex);
        onChangeRef.current?.(nextIndex);
      }
      draw();
      const settled = !dragging && Math.abs(target - position) < 0.0005 && Math.abs(velocity) < 0.001 && intro >= 1;
      if (settled) {
        position = target;
        draw();
        lastFrame = 0;
      } else if (visible) {
        raf = requestAnimationFrame(frame);
      }
    };

    function kick() {
      if (!raf && visible && !disposed) raf = requestAnimationFrame(frame);
    }

    goRef.current = (direction) => {
      target = Math.round(target) + direction;
      kick();
    };

    const projectAt = (clientX, clientY) => {
      const rect = canvas.getBoundingClientRect();
      const x = clientX - rect.left;
      const y = clientY - rect.top;
      const step = cardWidth + gap;
      const slideIndex = wrap(Math.round(position + (x - width / 2) / step), count);
      const distance = offsetOf(slideIndex, position, count);
      const centerXOffset = distance * step;
      const clipX = centerXOffset / (width / 2);
      const centerX = width / 2 + centerXOffset * (1 - 0.06 * bend * clipX * clipX);
      const centerY = heightPx / 2 - (width < 640 ? 0.3 : 0.15) * heightPx / 2;
      const cardHeightAtX = cardHeight * (1 + bend * clipX * clipX);
      if (Math.abs(x - centerX) > cardWidth / 2 || Math.abs(y - centerY) > cardHeightAtX / 2) return -1;
      return slideIndex;
    };

    const onPointerDown = (event) => {
      if (event.button !== 0) return;
      dragging = true;
      dragX = lastX = event.clientX;
      dragY = event.clientY;
      lastTime = event.timeStamp;
      dragPosition = position;
      flick = 0;
      canvas.setPointerCapture(event.pointerId);
      kick();
    };
    const onPointerMove = (event) => {
      if (!dragging) {
        canvas.style.cursor = projectAt(event.clientX, event.clientY) >= 0 ? 'pointer' : 'grab';
        return;
      }
      const step = cardWidth + gap;
      position = dragPosition - (event.clientX - dragX) / step;
      const dt = Math.max(1, event.timeStamp - lastTime) / 1000;
      flick = flick * 0.6 + (-(event.clientX - lastX) / step / dt) * 0.4;
      velocity = flick;
      lastX = event.clientX;
      lastTime = event.timeStamp;
      kick();
    };
    const onPointerUp = () => {
      if (!dragging) return;
      dragging = false;
      target = restFor(position, flick);
      velocity = flick;
      kick();
    };
    const onClick = (event) => {
      if (event.type !== 'pointerup' || Math.hypot(event.clientX - dragX, event.clientY - dragY) > 8) return;
      const slideIndex = projectAt(event.clientX, event.clientY);
      if (slideIndex < 0) return;
      const href = slides[slideIndex]?.href;
      if (href) window.location.assign(href);
    };
    const onKeyDown = (event) => {
      if (event.key === 'Enter') {
        const href = slides[wrap(Math.round(position), count)]?.href;
        if (href) window.location.assign(href);
        event.preventDefault();
        return;
      }
      if (event.key === 'ArrowRight') goRef.current(1);
      else if (event.key === 'ArrowLeft') goRef.current(-1);
      else return;
      event.preventDefault();
    };
    const onScroll = () => {
      const section = root.parentElement;
      if (!scrollDriven || !section) return;
      const scrollDistance = Math.max(0, section.offsetHeight - window.innerHeight);
      const progress = scrollDistance
        ? Math.max(0, Math.min(1, -section.getBoundingClientRect().top / scrollDistance))
        : 0;
      const nextTarget = progress * (count - 1);
      if (Math.abs(nextTarget - target) < 0.001) return;
      target = nextTarget;
      kick();
    };
    const onMotionChange = () => kick();

    canvas.addEventListener('pointerdown', onPointerDown);
    canvas.addEventListener('pointermove', onPointerMove);
    canvas.addEventListener('pointerup', onPointerUp);
    canvas.addEventListener('pointercancel', onPointerUp);
    canvas.addEventListener('pointerup', onClick);
    root.addEventListener('keydown', onKeyDown);
    if (scrollDriven) {
      window.addEventListener('scroll', onScroll, { passive: true });
      window.addEventListener('resize', onScroll);
      onScroll();
    }
    reducedMotion.addEventListener('change', onMotionChange);

    const resizeObserver = new ResizeObserver((entries) => {
      const rect = entries[0].contentRect;
      resize(rect.width, rect.height);
    });
    resizeObserver.observe(root);
    const intersectionObserver = new IntersectionObserver((entries) => {
      visible = entries[0].isIntersecting;
      if (visible) kick();
    });
    intersectionObserver.observe(root);

    return () => {
      disposed = true;
      goRef.current = moveWithoutWebGL;
      cancelAnimationFrame(raf);
      resizeObserver.disconnect();
      intersectionObserver.disconnect();
      canvas.removeEventListener('pointerdown', onPointerDown);
      canvas.removeEventListener('pointermove', onPointerMove);
      canvas.removeEventListener('pointerup', onPointerUp);
      canvas.removeEventListener('pointercancel', onPointerUp);
      canvas.removeEventListener('pointerup', onClick);
      root.removeEventListener('keydown', onKeyDown);
      if (scrollDriven) {
        window.removeEventListener('scroll', onScroll);
        window.removeEventListener('resize', onScroll);
      }
      reducedMotion.removeEventListener('change', onMotionChange);
      textures.forEach(({ texture }) => {
        if (texture) gl.deleteTexture(texture);
      });
      gl.deleteBuffer(buffer);
      gl.deleteProgram(program);
    };
  }, [bend, count, scrollDriven, slides]);

  const slide = slides[index] || slides[0];
  if (!slide) return null;

  const style = {
    height,
    background,
    '--clc-ink': ink
  };

  return (
    <div
      ref={rootRef}
      className={`clc-root ${className}`.trim()}
      style={style}
      tabIndex={0}
      role="region"
      aria-roledescription="carousel"
      aria-label={label}
    >
      <style>{COMPONENT_CSS}</style>
      <div className="clc-glow" aria-hidden="true" />
      <canvas ref={canvasRef} className="clc-canvas" aria-hidden="true" />
      {noWebGL ? <img className="clc-fallback" src={slide.image} alt={slide.alt || slide.title} /> : null}
      <div className="clc-grain" aria-hidden="true" />
      <span className="clc-sr" aria-live="polite">{slide.title}: {slide.caption}</span>
      <div className="clc-ctl">
        <div className="clc-btns">
          <button type="button" className="clc-btn" aria-label="Previous project" onClick={() => goRef.current(-1)}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
              <path d="M15 5l-7 7 7 7" />
            </svg>
          </button>
          <button type="button" className="clc-btn" aria-label="Next project" onClick={() => goRef.current(1)}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
              <path d="M9 5l7 7-7 7" />
            </svg>
          </button>
        </div>
      </div>
    </div>
  );
}
