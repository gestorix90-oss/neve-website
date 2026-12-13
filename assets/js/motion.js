/* SoldiChiari — motion.js (enhancement progressivo, ~2 KB)
   Regola: se JS è spento o reduced-motion è attivo, la pagina è
   identica a oggi. Nessuna dipendenza, nessun layout bloccato. */
(function(){
  'use strict';
  var root = document.documentElement;
  var rm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (rm || !('IntersectionObserver' in window)) { root.classList.add('no-motion'); return; }
  root.classList.add('js-motion');

  /* --- reveal on scroll: solo sotto la pieve --- */
  var SEL = 'main > section, .blog-grid .blog-card, .tools-grid .tool-card, .section-header, article > section';
  var hidden = [];
  document.querySelectorAll(SEL).forEach(function(el, i){
    var r = el.getBoundingClientRect();
    if (r.top < window.innerHeight * 0.95) return;      // già in vista: LCP intoccabile
    el.classList.add('reveal');
    el.style.setProperty('--d', ((i % 6) * 55) + 'ms'); // sfalsamento leggero
    hidden.push(el);
  });
  if (hidden.length){
    var io = new IntersectionObserver(function(entries){
      entries.forEach(function(e){
        if (e.isIntersecting){ e.target.classList.add('is-in'); io.unobserve(e.target); }
      });
    }, { threshold: 0.08, rootMargin: '0px 0px -24px 0px' });
    hidden.forEach(function(el){ io.observe(el); });
  }

  /* --- header compattato dopo 24px di scroll --- */
  var header = document.querySelector('header, nav.site-header, .navbar, nav');
  if (header){
    var tick = false;
    window.addEventListener('scroll', function(){
      if (tick) return; tick = true;
      requestAnimationFrame(function(){
        header.classList.toggle('sc-scrolled', window.scrollY > 24);
        tick = false;
      });
    }, { passive: true });
  }
})();
