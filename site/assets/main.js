// Меню на телефоне и события для Google Tag Manager и Яндекс Метрики (клики WhatsApp, звонок, маршрут).
(function () {
  var burger = document.querySelector(".burger");
  var nav = document.getElementById("nav");
  if (burger && nav) {
    burger.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      burger.setAttribute("aria-expanded", open ? "true" : "false");
    });
    nav.addEventListener("click", function (ev) {
      if (ev.target.tagName === "A") nav.classList.remove("open");
    });
  }

  // Лента мастеров: стрелки
  var slider = document.getElementById("masters-slider");
  var sliderNav = document.querySelector(".slider-nav");
  if (slider && sliderNav) {
    var arrows = sliderNav.querySelectorAll("button");
    var sync = function () {
      arrows[0].disabled = slider.scrollLeft < 8;
      arrows[1].disabled = slider.scrollLeft + slider.clientWidth > slider.scrollWidth - 8;
    };
    sliderNav.hidden = false;
    sliderNav.addEventListener("click", function (ev) {
      var dir = ev.target.getAttribute("data-slide");
      if (dir) slider.scrollBy({ left: dir * slider.firstElementChild.offsetWidth * 3, behavior: "smooth" });
    });
    slider.addEventListener("scroll", sync, { passive: true });
    window.addEventListener("resize", sync);
    sync();
  }

  // Появление блоков при прокрутке. Без JS всё видно сразу; то, что уже на экране, не прячем.
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (items) {
      items.forEach(function (it) {
        if (it.isIntersecting) { it.target.classList.add("in"); io.unobserve(it.target); }
      });
    }, { rootMargin: "0px 0px -8% 0px" });
    document.querySelectorAll(".section-head, .slider, .tile, .spa-card, .mosaic, .reviews, .promo, .master, .card").forEach(function (el) {
      if (el.getBoundingClientRect().top > window.innerHeight) { el.classList.add("reveal"); io.observe(el); }
    });
  }

  window.dataLayer = window.dataLayer || [];
  document.addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest("[data-track]");
    if (!a) return;
    window.dataLayer.push({
      event: a.getAttribute("data-track"),
      cta_location: a.getAttribute("data-where") || "",
      cta_topic: a.getAttribute("data-topic") || "",
      page_path: location.pathname
    });
    // Цели Яндекс Метрики: whatsapp_click, phone_click, online_booking_click
    if (window.ym && window.YM_ID) window.ym(window.YM_ID, "reachGoal", a.getAttribute("data-track"));
  });
})();
