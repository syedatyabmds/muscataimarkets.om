// Init AOS scroll animations
AOS.init({ duration: 800, once: true, easing: 'ease-out-cubic' });

const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/* Animated hero background (Vanta WAVES over three.js).
   Skipped entirely under prefers-reduced-motion, and if either CDN script or
   WebGL is missing — in every one of those cases the .aurora gradient behind
   it is already the finished background, so there is nothing to fall back to. */
(() => {
  const el = document.querySelector('#hero-waves');
  if (!el || reduceMotion || !window.VANTA || !window.VANTA.WAVES) return;
  try {
    window.__heroWaves = window.VANTA.WAVES({
      el,
      mouseControls: true,
      touchControls: false,   // don't swallow vertical scroll on phones
      gyroControls: false,
      minHeight: 200,
      minWidth: 200,
      scale: 1,
      scaleMobile: 1,
      // Deliberately dark: the hero sits on top of this, so the waves read as
      // texture rather than competing with the bronze accents and body copy.
      // Vanta's lighting brightens the base colour a lot, so this is set far
      // darker than the teal it should end up looking like.
      color: 0x0b3a46,
      shininess: 30,
      waveHeight: 18,
      waveSpeed: 0.7,
      zoom: 0.82
    });
    // Only now dim .aurora and switch the scrim on — without a live canvas
    // those two are tuned against nothing and the hero renders flat and dark.
    el.classList.add('is-on');
  } catch (err) {
    el.remove();              // leave the CSS gradient as the background
  }
})();

/* Fixed page-wide background: the connected-node topology, via VANTA.NET.
   NET rather than VANTA.TOPOLOGY — TOPOLOGY is a p5.js effect, which would add
   ~1 MB (LGPL) on top of the three.js already loaded here, and it renders as
   an almost invisible flow-field texture at these colours. NET draws the
   node-and-edge network the brief was after and reuses three.js.
   Same guards as the hero: skipped under reduced motion or if Vanta didn't
   load, leaving the opaque body::before gradient as the background. */
(() => {
  const el = document.querySelector('#site-topology');
  if (!el || reduceMotion || !window.VANTA || !window.VANTA.NET) return;
  try {
    window.__siteTopology = window.VANTA.NET({
      el,
      mouseControls: false,   // it is behind the whole page; don't trap input
      touchControls: false,
      gyroControls: false,
      minHeight: 200,
      minWidth: 200,
      scale: 1,
      scaleMobile: 1,
      color: 0xba8f69,        // --bronze nodes; body::before adds the teal wash
      backgroundColor: 0x0c1f28,
      points: 9,
      maxDistance: 21,
      spacing: 18,
      showDots: true
    });
    // Thins body::before to its translucent variant so the animation shows.
    document.body.classList.add('topology-on');
  } catch (err) {
    el.remove();
  }
})();

/* 3D tilt + glare on the content cards (vanilla-tilt, MIT, vendored locally).
   Pointer-driven only — skipped under reduced motion and on coarse-pointer
   devices, where there is no hover and the transform just costs battery. */
(() => {
  const cards = document.querySelectorAll('.tilt-card');
  if (!cards.length || reduceMotion || !window.VanillaTilt) return;
  if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) return;
  window.VanillaTilt.init(cards, {
    max: 11,                // deeper tilt; card contents translateZ off the surface
    perspective: 900,
    speed: 600,
    scale: 1.03,
    glare: true,
    'max-glare': 0.22,
    gyroscope: false
  });
})();

// Animate stat numbers on view
const animateNum = (el) => {
  const text = el.textContent.trim();
  const match = text.match(/([\d.]+)/);
  if (!match) return;
  const end = parseFloat(match[1]);
  const prefix = text.slice(0, match.index);
  const suffix = text.slice(match.index + match[0].length);
  let start = 0;
  const duration = 1400;
  const t0 = performance.now();
  const step = (now) => {
    const p = Math.min((now - t0) / duration, 1);
    const eased = 1 - Math.pow(1 - p, 3);
    const val = (start + (end - start) * eased);
    const display = end >= 10 ? Math.round(val) : val.toFixed(1);
    el.textContent = prefix + display + suffix;
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
};

const observer = new IntersectionObserver((entries) => {
  entries.forEach((entry) => {
    if (entry.isIntersecting) {
      animateNum(entry.target);
      observer.unobserve(entry.target);
    }
  });
}, { threshold: 0.4 });

document.querySelectorAll('.stat-num').forEach((el) => observer.observe(el));

// Smooth header background on scroll
const header = document.querySelector('header');
window.addEventListener('scroll', () => {
  if (window.scrollY > 30) header.classList.add('bg-black/70');
  else header.classList.remove('bg-black/70');
});

// Mobile menu toggle
const menuBtn = document.querySelector('.menu-btn');
const navLinks = document.querySelector('header nav');
if (menuBtn && navLinks) {
  menuBtn.addEventListener('click', () => {
    navLinks.classList.toggle('mobile-open');
  });
  // Close menu when a link is clicked
  navLinks.querySelectorAll('a').forEach(link => {
    link.addEventListener('click', () => navLinks.classList.remove('mobile-open'));
  });
}
