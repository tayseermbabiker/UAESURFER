// Emirate guide pages (body.guide): section menu highlight, things-to-do filter, itinerary day tabs.
// All content stays in the HTML; this only shows/hides it, so search engines see everything.
(function () {
  // Things to do: show 6 until "Show all", filter by tag
  var grid = document.getElementById('g-things');
  var more = document.getElementById('g-things-more');
  if (grid) {
    var cards = Array.prototype.slice.call(grid.querySelectorAll('.g-card'));
    var expanded = false;
    var current = 'all';
    var LIMIT = 6;
    function render() {
      var shown = 0;
      cards.forEach(function (c) {
        var tags = (c.getAttribute('data-tags') || '').split(' ');
        var match = current === 'all' || tags.indexOf(current) !== -1;
        var show = match && (current !== 'all' || expanded || shown < LIMIT);
        c.hidden = !show;
        if (show) shown++;
      });
      if (more) more.hidden = current !== 'all' || expanded || cards.length <= LIMIT;
    }
    document.querySelectorAll('.g-filter').forEach(function (btn) {
      btn.addEventListener('click', function () {
        document.querySelectorAll('.g-filter').forEach(function (b) { b.classList.remove('active'); });
        btn.classList.add('active');
        current = btn.getAttribute('data-filter');
        render();
      });
    });
    if (more) more.addEventListener('click', function () { expanded = true; render(); });
    render();
  }

  // Itinerary day tabs (without JS every day shows)
  var tabs = Array.prototype.slice.call(document.querySelectorAll('.g-day'));
  if (tabs.length) {
    document.documentElement.classList.add('g-js');
    function select(tab) {
      tabs.forEach(function (t) {
        var on = t === tab;
        t.classList.toggle('active', on);
        t.setAttribute('aria-selected', on ? 'true' : 'false');
        var panel = document.getElementById(t.getAttribute('aria-controls'));
        if (panel) panel.hidden = !on;
      });
    }
    tabs.forEach(function (t) { t.addEventListener('click', function () { select(t); }); });
    select(tabs[0]);
  }

  // Section menu: highlight the section in view
  var links = Array.prototype.slice.call(document.querySelectorAll('.g-jump a'));
  if (links.length && 'IntersectionObserver' in window) {
    var byId = {};
    links.forEach(function (a) { byId[a.getAttribute('href').slice(1)] = a; });
    var obs = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        var id = e.target.id === 'itinerary-section' ? 'itinerary' : e.target.id;
        if (!byId[id]) return;
        links.forEach(function (a) { a.classList.remove('active'); });
        byId[id].classList.add('active');
        var a = byId[id], bar = a.parentElement; // keep the active item visible on phones without moving the page
        bar.scrollLeft = a.offsetLeft - bar.clientWidth / 2 + a.clientWidth / 2;
      });
    }, { rootMargin: '-45% 0px -50% 0px' });
    document.querySelectorAll('.g-section[id]').forEach(function (s) { obs.observe(s); });
  }

  // Hiding cards/days above changes the page height, so re-apply a #link from another page
  // (e.g. the homepage trip bar sends people to #itinerary).
  if (location.hash.length > 1) {
    var target = document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (target) window.requestAnimationFrame(function () { target.scrollIntoView(); });
  }
})();
