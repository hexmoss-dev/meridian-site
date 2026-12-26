(function () {
  var key = "meridian-theme";
  var root = document.documentElement;
  var mq = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

  function readMode() {
    try {
      var v = localStorage.getItem(key);
      if (v === "light" || v === "dark" || v === "auto") return v;
    } catch (_) {}
    return "auto";
  }

  function effectiveTheme(mode) {
    if (mode === "light" || mode === "dark") return mode;
    return mq && mq.matches ? "dark" : "light";
  }

  function syncMdbook(mode) {
    try {
      if (mode === "dark") {
        localStorage.setItem("mdbook-theme", "coal");
      } else if (mode === "light") {
        localStorage.setItem("mdbook-theme", "light");
      } else {
        localStorage.removeItem("mdbook-theme");
      }
    } catch (_) {}
  }

  function applyMode(mode) {
    if (mode === "light" || mode === "dark") {
      root.setAttribute("data-theme", mode);
    } else {
      root.removeAttribute("data-theme");
    }
    syncMdbook(mode);

    var btn = document.querySelector("[data-theme-toggle]");
    if (btn) {
      var names = (window.meridianI18n && window.meridianI18n.themeNames)
        ? window.meridianI18n.themeNames()
        : { auto: "Auto", light: "Light", dark: "Dark" };
      var next = { auto: "light", light: "dark", dark: "auto" }[mode];
      btn.setAttribute("aria-label", names[mode] + " / " + names[next]);
      btn.setAttribute("title", names[mode]);
      var label = btn.querySelector("[data-theme-label]");
      if (label) label.textContent = names[mode];
      btn.hidden = false;
    }
  }

  var initial = readMode();
  if (initial === "light" || initial === "dark") {
    root.setAttribute("data-theme", initial);
  }

  document.addEventListener("DOMContentLoaded", function () {
    var mode = readMode();
    applyMode(mode);

    var themeBtn = document.querySelector("[data-theme-toggle]");
    if (themeBtn) {
      themeBtn.addEventListener("click", function () {
        mode = { auto: "light", light: "dark", dark: "auto" }[mode];
        try {
          localStorage.setItem(key, mode);
        } catch (_) {}
        applyMode(mode);
      });
    }

    if (mq && mq.addEventListener) {
      mq.addEventListener("change", function () {
        if (mode === "auto") applyMode("auto");
      });
    }

    document.addEventListener("meridian:lang", function () {
      applyMode(mode);
    });

    var sidebarBtn = document.querySelector("[data-sidebar-toggle]");
    var scrim = document.querySelector("[data-sidebar-scrim]");
    var narrow = function () {
      return window.matchMedia("(max-width: 960px)").matches;
    };

    function closeMobileSidebar() {
      document.body.classList.remove("sidebar-open");
    }

    if (sidebarBtn) {
      sidebarBtn.addEventListener("click", function () {
        if (narrow()) {
          document.body.classList.toggle("sidebar-open");
        } else {
          document.body.classList.toggle("sidebar-collapsed");
        }
      });
    }

    if (scrim) {
      scrim.addEventListener("click", closeMobileSidebar);
    }

    document.querySelectorAll(".sidebar a").forEach(function (link) {
      link.addEventListener("click", closeMobileSidebar);
    });

    // Calm click-to-zoom lightbox for screenshots with keyboard and button navigation
    var zoomables = Array.prototype.slice.call(document.querySelectorAll("[data-zoom]"));
    if (zoomables.length) {
      var box = document.createElement("div");
      box.className = "lightbox";
      box.setAttribute("role", "dialog");
      box.setAttribute("aria-modal", "true");
      box.tabIndex = -1;
      box.innerHTML =
        '<button type="button" class="lightbox-nav lightbox-prev" aria-label="Previous image"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 3.5 5.5 8 10 12.5"/></svg></button>' +
        '<div class="lightbox-inner"><img alt=""><div class="lightbox-caption"></div></div>' +
        '<button type="button" class="lightbox-nav lightbox-next" aria-label="Next image"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 3.5 10.5 8 6 12.5"/></svg></button>';
      document.body.appendChild(box);

      var boxInner = box.querySelector(".lightbox-inner");
      var boxImg = box.querySelector("img");
      var boxCap = box.querySelector(".lightbox-caption");
      var prevBtn = box.querySelector(".lightbox-prev");
      var nextBtn = box.querySelector(".lightbox-next");
      var activeIdx = -1;
      var lastFocus = null;

      function syncLightboxLabels() {
        var lb = (window.meridianI18n && window.meridianI18n.lightboxLabels)
          ? window.meridianI18n.lightboxLabels()
          : { prev: "Previous image", next: "Next image" };
        prevBtn.setAttribute("aria-label", lb.prev);
        nextBtn.setAttribute("aria-label", lb.next);
      }
      syncLightboxLabels();
      document.addEventListener("meridian:lang", syncLightboxLabels);

      if (zoomables.length < 2) {
        prevBtn.hidden = true;
        nextBtn.hidden = true;
      }

      function captionFor(el, img) {
        var zoomKey = el.getAttribute("data-zoom-i18n");
        if (zoomKey && window.meridianI18n && window.meridianI18n.t) {
          return window.meridianI18n.t(zoomKey, el.getAttribute("data-zoom-caption") || "");
        }
        var fig = el.closest("figure");
        var capEl = fig && fig.querySelector("figcaption.shot-caption");
        if (capEl) {
          var strong = capEl.querySelector("strong");
          var span = capEl.querySelector("span");
          return strong && span
            ? strong.textContent.trim() + ": " + span.textContent.trim().replace(/\.$/, "")
            : capEl.textContent.trim();
        }
        return el.getAttribute("data-zoom-caption") || img.alt || "";
      }

      function showIndex(idx) {
        var wasOpen = box.classList.contains("is-open");
        if (!wasOpen) {
          lastFocus = document.activeElement;
        }
        activeIdx = (idx + zoomables.length) % zoomables.length;
        var el = zoomables[activeIdx];
        var isDark = effectiveTheme(mode) === "dark";
        var img = isDark && el.querySelector("img.shot-dark")
          ? el.querySelector("img.shot-dark")
          : el.querySelector("img:not(.shot-dark)") || el.querySelector("img");
        if (!img) return;
        boxImg.src = img.currentSrc || img.src;
        boxImg.alt = img.alt || "";
        boxCap.textContent = captionFor(el, img);
        box.classList.toggle("is-window", el.getAttribute("data-zoom") === "window");
        box.classList.add("is-open");
        if (!wasOpen) {
          box.focus();
        }
      }

      function closeBox() {
        box.classList.remove("is-open");
        activeIdx = -1;
        if (lastFocus && typeof lastFocus.focus === "function") {
          lastFocus.focus();
        }
        lastFocus = null;
      }

      zoomables.forEach(function (el, idx) {
        el.addEventListener("click", function () {
          showIndex(idx);
        });
      });

      prevBtn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (activeIdx !== -1) showIndex(activeIdx - 1);
      });
      nextBtn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (activeIdx !== -1) showIndex(activeIdx + 1);
      });
      boxInner.addEventListener("click", function (ev) {
        ev.stopPropagation();
      });

      box.addEventListener("click", closeBox);
      document.addEventListener("keydown", function (ev) {
        if (!box.classList.contains("is-open")) return;
        if (ev.key === "Escape") closeBox();
        else if (ev.key === "ArrowLeft" && zoomables.length > 1) showIndex(activeIdx - 1);
        else if (ev.key === "ArrowRight" && zoomables.length > 1) showIndex(activeIdx + 1);
      });
    }

    // Scroll-spy for "On this page" sidebar links
    var spyLinks = Array.prototype.slice.call(document.querySelectorAll('.sidebar-row-sub[href^="#"]'));
    if (spyLinks.length && "IntersectionObserver" in window) {
      var pairs = spyLinks
        .map(function (link) {
          var target = document.getElementById(link.getAttribute("href").slice(1));
          return target ? { link: link, target: target } : null;
        })
        .filter(Boolean);

      if (pairs.length) {
        var visible = new Set();

        function setActive(link) {
          pairs.forEach(function (p) {
            p.link.classList.toggle("is-active", p.link === link);
          });
        }

        function updateActive() {
          if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 24) {
            setActive(pairs[pairs.length - 1].link);
            return;
          }
          for (var i = 0; i < pairs.length; i++) {
            if (visible.has(pairs[i].target)) {
              setActive(pairs[i].link);
              return;
            }
          }
          var best = pairs[0];
          for (var j = 0; j < pairs.length; j++) {
            if (pairs[j].target.getBoundingClientRect().top <= 120) {
              best = pairs[j];
            }
          }
          setActive(best.link);
        }

        var obs = new IntersectionObserver(function (entries) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) visible.add(entry.target);
            else visible.delete(entry.target);
          });
          updateActive();
        }, { rootMargin: "-72px 0px -55% 0px", threshold: 0 });

        pairs.forEach(function (p) { obs.observe(p.target); });
        window.addEventListener("scroll", updateActive, { passive: true });
        updateActive();
      }
    }

    // Copy buttons on install code blocks
    var copyBlocks = document.querySelectorAll(".install-card pre");
    if (copyBlocks.length) {
      function getCopyLabels() {
        return (window.meridianI18n && window.meridianI18n.copyLabels)
          ? window.meridianI18n.copyLabels()
          : { copy: "Copy", copied: "Copied", failed: "Press Ctrl+C" };
      }

      function selectElementText(el) {
        if (!window.getSelection) return;
        var range = document.createRange();
        range.selectNodeContents(el);
        var sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
      }

      function copyText(text) {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          return navigator.clipboard.writeText(text);
        }
        return new Promise(function (resolve, reject) {
          var ta = document.createElement("textarea");
          ta.value = text;
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.select();
          try {
            if (document.execCommand("copy")) resolve();
            else reject(new Error("copy command unavailable"));
          } catch (e) {
            reject(e);
          } finally {
            document.body.removeChild(ta);
          }
        });
      }

      var copyButtons = [];
      copyBlocks.forEach(function (pre) {
        var code = pre.querySelector("code");
        if (!code) return;
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "copy-btn";
        btn.textContent = getCopyLabels().copy;
        var timer = null;
        btn.addEventListener("click", function () {
          copyText(code.textContent.trim()).then(function () {
            btn.textContent = getCopyLabels().copied;
            btn.classList.add("is-copied");
            clearTimeout(timer);
            timer = setTimeout(function () {
              btn.textContent = getCopyLabels().copy;
              btn.classList.remove("is-copied");
            }, 1600);
          }).catch(function () {
            selectElementText(code);
            btn.textContent = getCopyLabels().failed;
            btn.classList.remove("is-copied");
            clearTimeout(timer);
            timer = setTimeout(function () {
              btn.textContent = getCopyLabels().copy;
            }, 2400);
          });
        });
        pre.appendChild(btn);
        copyButtons.push(btn);
      });

      document.addEventListener("meridian:lang", function () {
        var labels = getCopyLabels();
        copyButtons.forEach(function (btn) {
          btn.textContent = btn.classList.contains("is-copied") ? labels.copied : labels.copy;
        });
      });
    }
  });
})();
