/* Wspólny skrypt serii kart: skala karty do okna, odtwarzanie animacji, liczniki, ikony.
   Licznik: element z data-count="282" (opcje: data-dec="1" miejsca po przecinku, data-start i data-dur w ms,
   data-over="1.3" = licznik przestrzeliwuje do 130% wartości i wraca).
   Ikony: <i data-mark></i> wstawia znak serii, <i data-arrow></i> strzałkę. */
(() => {
  const card = document.getElementById("card");

  // Znak serii: pikselowy agent AI (głowa robota z anteną), od 19.12.2026 zamiast czterech kwadratów (D-2026-12-19-57)
  const MARK =
    '<svg class="mark" viewBox="0 -0.5 9 9" shape-rendering="crispEdges"><rect x="4" y="0" width="1" height="2"/><rect x="0" y="4" width="1" height="2"/><rect x="8" y="4" width="1" height="2"/><path fill-rule="evenodd" d="M1 2h7v6H1zM2 3h2v2H2zM5 3h2v2H5zM3 6h3v1H3z"/></svg>';
  const ARROW =
    '<svg class="arrow" viewBox="0 0 24 24"><path d="M4 12h15M13 6l6 6-6 6"/></svg>';
  document.querySelectorAll("[data-mark]").forEach((e) => {
    e.outerHTML = MARK;
  });
  document.querySelectorAll("[data-arrow]").forEach((e) => {
    e.outerHTML = ARROW;
  });

  const fmt = (v, el) => {
    const [a, b] = v.toFixed(+(el.dataset.dec || 0)).split(".");
    return a.replace(/\B(?=(\d{3})+$)/g, "\u00a0") + (b ? "," + b : "");
  };
  const ease = (t) => 1 - Math.pow(1 - t, 3);
  const items = () => [...document.querySelectorAll("[data-count]")];
  items().forEach((e) => {
    e.textContent = fmt(+e.dataset.count, e);
  });

  let run = 0;
  function counters() {
    const id = ++run,
      t0 = performance.now();
    const list = items().map((e) => ({
      e,
      to: +e.dataset.count,
      start: +(e.dataset.start || 500),
      dur: +(e.dataset.dur || 1600),
      over: +(e.dataset.over || 0),
    }));
    list.forEach((c) => {
      c.e.style.display = "inline-block";
      c.e.style.minWidth = "";
      c.e.textContent = fmt(c.to, c.e);
      c.e.style.minWidth = c.e.offsetWidth + "px";
    });
    (function frame(now) {
      if (id !== run) return;
      let busy = false;
      for (const c of list) {
        const p = Math.max(0, Math.min(1, (now - t0 - c.start) / c.dur));
        const v = !c.over
          ? c.to * ease(p)
          : p < 0.7
            ? c.to * c.over * ease(p / 0.7)
            : c.to * (c.over - (c.over - 1) * ease((p - 0.7) / 0.3));
        c.e.textContent = fmt(v, c.e);
        if (p < 1) busy = true;
      }
      if (busy) requestAnimationFrame(frame);
    })(t0);
  }

  function fit() {
    document.documentElement.style.setProperty(
      "--s",
      Math.min(innerWidth / 1080, innerHeight / 1920),
    );
  }
  function play() {
    card.classList.remove("go");
    void card.offsetWidth;
    card.classList.add("go");
    counters();
    card.dispatchEvent(new Event("play")); // sygnał dla kamery karty
  }
  addEventListener("resize", fit);
  fit();
  card.addEventListener("click", play);
  addEventListener("keydown", (e) => {
    if (e.key === "r" || e.key === "R") play();
  });
  // Start po wczytaniu czcionek, najpóźniej po 1,2 s. Adres z ?static pomija animację.
  if (!new URLSearchParams(location.search).has("static"))
    Promise.race([
      document.fonts ? document.fonts.ready : Promise.resolve(),
      new Promise((r) => setTimeout(r, 1200)),
    ]).then(play);
})();
