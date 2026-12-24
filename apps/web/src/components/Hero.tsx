import { Component, Suspense, lazy, useEffect, useRef, useState, type ErrorInfo, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import gsap from 'gsap';
import { fa } from '../content/fa';

// Lazy so three.js / R3F / drei land in a separate chunk (NFR-19).
const Hero3D = lazy(() => import('./Hero3D'));

export function detectWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas');
    const gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
    if (!gl) return false;
    // Release the probe context promptly so it does not count against the browser limit.
    const lose = (gl as WebGLRenderingContext).getExtension('WEBGL_lose_context');
    lose?.loseContext();
    return true;
  } catch {
    return false;
  }
}

/** Re-evaluated on mount and when the media query changes. */
export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
      : false,
  );
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    const onChange = () => setReduced(mq.matches);
    mq.addEventListener?.('change', onChange);
    return () => mq.removeEventListener?.('change', onChange);
  }, []);
  return reduced;
}

/** Poster fallback: used for no-WebGL, reduced motion, and any GLB/canvas error. */
function HeroPoster() {
  return (
    <img
      className="hero__poster"
      src="/hero/hero-poster.webp"
      alt={fa.hero.posterAlt}
      width={1920}
      height={1080}
      decoding="async"
      fetchPriority="high"
    />
  );
}

class HeroCanvasBoundary extends Component<{ children: ReactNode; onError: () => void }, { broken: boolean }> {
  state = { broken: false };
  static getDerivedStateFromError() {
    return { broken: true };
  }
  componentDidCatch(error: Error, info: ErrorInfo) {
    // Surface in the console for diagnosis; UI falls back to the poster.
    console.warn('Hero3D failed, using poster fallback', error.message, info.componentStack);
    this.props.onError();
  }
  render() {
    if (this.state.broken) return null;
    return this.props.children;
  }
}

export function Hero() {
  const reduced = useReducedMotion();
  const [webgl] = useState(detectWebGL);
  const [failed, setFailed] = useState(false);
  const [canvasReady, setCanvasReady] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const show3d = webgl && !reduced && !failed;

  // GSAP entrance: one orchestrated moment (headline -> subline -> CTA -> visual).
  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const mm = gsap.matchMedia();
    mm.add(
      {
        reduce: '(prefers-reduced-motion: reduce)',
        ok: '(prefers-reduced-motion: no-preference)',
      },
      (ctx) => {
        const { reduce } = ctx.conditions as { reduce: boolean; ok: boolean };
        const targets = root.querySelectorAll<HTMLElement>('[data-hero-anim]');
        if (reduce) {
          gsap.set(targets, { clearProps: 'all', autoAlpha: 1, y: 0 });
          return;
        }
        const tl = gsap.timeline({ defaults: { ease: 'power3.out' } });
        tl.fromTo(targets, { autoAlpha: 0, y: 26 }, { autoAlpha: 1, y: 0, duration: 0.85, stagger: 0.11 }).fromTo(
          root.querySelectorAll('[data-hero-visual]'),
          { autoAlpha: 0, scale: 0.97 },
          { autoAlpha: 1, scale: 1, duration: 1.1 },
          0.15,
        );
        return () => tl.kill();
      },
      root,
    );
    return () => mm.revert();
  }, []);

  return (
    <section className="hero" ref={rootRef} aria-labelledby="hero-heading">
      <div className="hero__copy">
        <p className="hero__kicker" data-hero-anim>
          <span className="hero__kicker-line" aria-hidden="true" />
          {fa.hero.kicker}
        </p>
        <h1 className="hero__headline" id="hero-heading" data-hero-anim>
          {fa.hero.headline}
        </h1>
        <p className="hero__subline" data-hero-anim>
          {fa.hero.subline}
        </p>
        <div className="hero__actions" data-hero-anim>
          <a className="btn btn--primary btn--lg" href="#movies">
            {fa.hero.ctaPrimary}
          </a>
          <Link className="btn btn--ghost btn--lg" to="/tickets">
            {fa.hero.ctaSecondary}
          </Link>
        </div>
        <dl className="hero__facts" data-hero-anim>
          {fa.hero.facts.map((f) => (
            <div className="hero__fact" key={f.v}>
              <dt>{f.v}</dt>
              <dd>{f.k}</dd>
            </div>
          ))}
        </dl>
      </div>

      <figure className="hero__visual" data-hero-visual>
        <div className="hero__stage">
          {show3d ? (
            <>
              {!canvasReady && !failed && (
                <img
                  className="hero__poster hero__poster--underlay"
                  src="/hero/hero-poster.webp"
                  alt=""
                  aria-hidden="true"
                  width={1920}
                  height={1080}
                  decoding="async"
                />
              )}
              <Suspense fallback={null}>
                <HeroCanvasBoundary onError={() => setFailed(true)}>
                  <Hero3D onReady={() => setCanvasReady(true)} onError={() => setFailed(true)} />
                </HeroCanvasBoundary>
              </Suspense>
            </>
          ) : (
            <HeroPoster />
          )}
        </div>
        <figcaption className="hero__caption">
          {show3d && <span className="hero__live-dot" aria-hidden="true" />}
          {fa.hero.figureCaption}
        </figcaption>
      </figure>
    </section>
  );
}
