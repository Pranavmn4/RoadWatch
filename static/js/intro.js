(function () {
    "use strict";

    /* All intro, hero and scroll timings (in milliseconds) */
    var TIMINGS = {
        sessionKey: "rw_intro_seen",

        /* Intro sequence */
        backdropFadeDelay: 40,
        roadDrawDelay: 60,
        roadDrawDuration: 940,
        centerLineFadeDelay: 900,

        scanStartDelay: 1000,
        scanDuration: 1700,
        pinFractions: [0.30, 0.56, 0.82],

        brandPhaseDelay: 2900,
        iconPopDelay: 3060,
        letterStartDelay: 3180,
        letterStagger: 45,
        taglineDelay: 3650,

        exitStartDelay: 4600,
        exitDuration: 900,

        /* Hero reveal delays (relative to curtain lift / repeat load) */
        hero: {
            navbar: 0,
            eyebrow: 120,
            headlineLine1: 220,
            headlineLine2: 340,
            description: 480,
            preview: 520,
            actions: 600,
            note: 700,
            roads: [800, 920, 1040],
            pins: [1250, 1400, 1550]
        },

        /* Scroll reveal */
        scrollThreshold: 0.15,
        scrollProcessStagger: 100
    };

    var COUNTER_LABELS = [
        "Scanning route\u2026",
        "1 issue found",
        "2 issues found",
        "3 issues found"
    ];

    var root = document.documentElement;
    var activeTimers = [];
    var scanRafId = null;
    var exitStarted = false;

    function schedule(fn, delay) {
        var id = window.setTimeout(fn, delay);
        activeTimers.push(id);
        return id;
    }

    function clearAllScheduled() {
        while (activeTimers.length) {
            window.clearTimeout(activeTimers.pop());
        }
        if (scanRafId !== null) {
            window.cancelAnimationFrame(scanRafId);
            scanRafId = null;
        }
    }

    function markSessionSeen() {
        try {
            window.sessionStorage.setItem(TIMINGS.sessionKey, "1");
        } catch (err) {
            /* Ignore storage errors in private mode or restricted contexts */
        }
    }

    function easeInOutCubic(t) {
        return t < 0.5
            ? 4 * t * t * t
            : 1 - Math.pow(-2 * t + 2, 3) / 2;
    }

    function unlockScroll() {
        document.body.classList.remove("rw-scroll-locked");
    }

    function revealWithDelay(el, delayMs) {
        if (!el) return;
        schedule(function () {
            el.classList.add("is-revealed");
        }, delayMs);
    }

    function playHeroReveal() {
        var h = TIMINGS.hero;

        revealWithDelay(document.querySelector(".navbar"), h.navbar);
        revealWithDelay(document.querySelector(".hero .eyebrow"), h.eyebrow);

        var heroLines = document.querySelectorAll(".hero-line-inner");
        revealWithDelay(heroLines[0], h.headlineLine1);
        revealWithDelay(heroLines[1], h.headlineLine2);

        revealWithDelay(document.querySelector(".hero-description"), h.description);
        revealWithDelay(document.querySelector(".preview"), h.preview);
        revealWithDelay(document.querySelector(".hero-actions"), h.actions);
        revealWithDelay(document.querySelector(".hero-note"), h.note);

        var roads = document.querySelectorAll(".map-road");
        roads.forEach(function (road, idx) {
            var delay = h.roads[idx] !== undefined ? h.roads[idx] : h.roads[h.roads.length - 1];
            revealWithDelay(road, delay);
        });

        var pins = document.querySelectorAll(".map-pin");
        pins.forEach(function (pin, idx) {
            var delay = h.pins[idx] !== undefined ? h.pins[idx] : h.pins[h.pins.length - 1];
            revealWithDelay(pin, delay);
        });
    }

    function initScrollReveals() {
        var targets = [
            document.querySelector(".intro-strip"),
            document.querySelector(".section-heading"),
            document.querySelector(".report-section"),
            document.querySelector(".about-section")
        ].filter(Boolean);

        var processItems = Array.prototype.slice.call(
            document.querySelectorAll(".process-item")
        );

        var allTargets = targets.concat(processItems);
        if (!allTargets.length) return;

        if (!("IntersectionObserver" in window)) {
            allTargets.forEach(function (el) {
                el.classList.add("is-revealed");
            });
            return;
        }

        var observer = new IntersectionObserver(
            function (entries) {
                entries.forEach(function (entry) {
                    if (!entry.isIntersecting) return;

                    var target = entry.target;
                    var processIndex = processItems.indexOf(target);
                    if (processIndex !== -1) {
                        target.style.transitionDelay =
                            (processIndex * TIMINGS.scrollProcessStagger) + "ms";
                    }

                    target.classList.add("is-revealed");
                    observer.unobserve(target);
                });
            },
            { threshold: TIMINGS.scrollThreshold }
        );

        allTargets.forEach(function (el) {
            observer.observe(el);
        });
    }

    function runExitSequence(overlay) {
        if (exitStarted) return;
        exitStarted = true;

        clearAllScheduled();
        markSessionSeen();
        unlockScroll();

        /* Hand off immediately to hero + scroll reveals as curtain lifts */
        playHeroReveal();
        initScrollReveals();

        if (!overlay || !overlay.parentNode) {
            root.classList.remove("js-intro");
            return;
        }

        var cleanedUp = false;
        function cleanupOverlay() {
            if (cleanedUp) return;
            cleanedUp = true;
            root.classList.remove("js-intro");
            if (overlay.parentNode) {
                overlay.parentNode.removeChild(overlay);
            }
        }

        if (typeof overlay.animate === "function") {
            var anim = overlay.animate(
                [
                    { clipPath: "inset(0 0 0 0)" },
                    { clipPath: "inset(0 0 100% 0)" }
                ],
                {
                    duration: TIMINGS.exitDuration,
                    easing: "cubic-bezier(0.76, 0, 0.24, 1)",
                    fill: "forwards"
                }
            );
            anim.onfinish = cleanupOverlay;
            window.setTimeout(cleanupOverlay, TIMINGS.exitDuration + 80);
        } else {
            overlay.classList.add("is-exiting");
            window.setTimeout(cleanupOverlay, TIMINGS.exitDuration + 80);
        }
    }

    function positionPinsAlongPath(roadPath, totalLength, pinGroups, rippleGroups) {
        TIMINGS.pinFractions.forEach(function (fraction, index) {
            var pt = roadPath.getPointAtLength(totalLength * fraction);
            var tx = "translate(" + pt.x.toFixed(2) + ", " + pt.y.toFixed(2) + ")";
            if (pinGroups[index]) {
                pinGroups[index].setAttribute("transform", tx);
            }
            if (rippleGroups[index]) {
                rippleGroups[index].setAttribute("transform", tx);
            }
        });
    }

    function startIntro() {
        var overlay = document.getElementById("rwIntro");
        if (!overlay) {
            playHeroReveal();
            initScrollReveals();
            return;
        }

        document.body.classList.add("rw-scroll-locked");

        var skipBtn = document.getElementById("rwSkipIntro");
        if (skipBtn) {
            skipBtn.addEventListener("click", function () {
                runExitSequence(overlay);
            });
        }

        var scene = document.getElementById("rwIntroScene");
        var backdrop = document.getElementById("rwMapBackdrop");
        var roadBorder = document.getElementById("rwRoadBorder");
        var roadFill = document.getElementById("rwRoadFill");
        var centerLine = document.getElementById("rwRoadCenter");
        var scanTrail = document.getElementById("rwScanTrail");
        var scanner = document.getElementById("rwScanner");
        var counter = document.getElementById("rwIntroCounter");
        var brandStage = document.getElementById("rwIntroBrand");
        var brandIcon = document.getElementById("rwIntroIcon");
        var chars = document.querySelectorAll(".rw-char");
        var tagline = document.getElementById("rwIntroTagline");

        var pinGroups = [
            document.getElementById("rwPin1"),
            document.getElementById("rwPin2"),
            document.getElementById("rwPin3")
        ];
        var rippleGroups = [
            document.getElementById("rwRippleGroup1"),
            document.getElementById("rwRippleGroup2"),
            document.getElementById("rwRippleGroup3")
        ];
        var rippleCircles = [
            document.getElementById("rwRipple1"),
            document.getElementById("rwRipple2"),
            document.getElementById("rwRipple3")
        ];

        var totalLength = roadFill.getTotalLength();

        /* Prepare stroke dash states */
        [roadBorder, roadFill, scanTrail].forEach(function (pathEl) {
            if (!pathEl) return;
            pathEl.style.strokeDasharray = String(totalLength);
            pathEl.style.strokeDashoffset = String(totalLength);
        });

        /* Position pins & ripples accurately along the S-curve */
        positionPinsAlongPath(roadFill, totalLength, pinGroups, rippleGroups);
        var startPt = roadFill.getPointAtLength(0);
        scanner.setAttribute(
            "transform",
            "translate(" + startPt.x.toFixed(2) + ", " + startPt.y.toFixed(2) + ")"
        );

        /* Stage 1 (0.0 - 1.0s): Map lines + road draw + center line */
        schedule(function () {
            if (backdrop) backdrop.classList.add("is-visible");
        }, TIMINGS.backdropFadeDelay);

        schedule(function () {
            [roadBorder, roadFill].forEach(function (pathEl) {
                if (!pathEl) return;
                if (typeof pathEl.animate === "function") {
                    pathEl.animate(
                        [
                            { strokeDashoffset: totalLength },
                            { strokeDashoffset: 0 }
                        ],
                        {
                            duration: TIMINGS.roadDrawDuration,
                            easing: "cubic-bezier(0.22, 1, 0.36, 1)",
                            fill: "forwards"
                        }
                    );
                } else {
                    pathEl.style.strokeDashoffset = "0";
                }
            });
        }, TIMINGS.roadDrawDelay);

        schedule(function () {
            if (centerLine) centerLine.classList.add("is-visible");
        }, TIMINGS.centerLineFadeDelay);

        /* Stage 2 (1.0 - 2.7s): Scanner dot, trail, pins, ripples & counter */
        schedule(function () {
            if (exitStarted) return;
            scanner.classList.add("is-active");
            if (counter) counter.textContent = COUNTER_LABELS[0];

            var dropped = [false, false, false];
            var scanStartTime = null;

            function step(timestamp) {
                if (exitStarted) return;
                if (scanStartTime === null) scanStartTime = timestamp;

                var raw = Math.min(1, (timestamp - scanStartTime) / TIMINGS.scanDuration);
                var eased = easeInOutCubic(raw);

                var pt = roadFill.getPointAtLength(eased * totalLength);
                scanner.setAttribute(
                    "transform",
                    "translate(" + pt.x.toFixed(2) + ", " + pt.y.toFixed(2) + ")"
                );
                scanTrail.style.strokeDashoffset = String(totalLength * (1 - eased));

                TIMINGS.pinFractions.forEach(function (fraction, idx) {
                    if (!dropped[idx] && eased >= fraction) {
                        dropped[idx] = true;
                        if (pinGroups[idx]) pinGroups[idx].classList.add("is-dropped");
                        if (rippleCircles[idx]) rippleCircles[idx].classList.add("is-active");
                        if (counter) counter.textContent = COUNTER_LABELS[idx + 1];
                    }
                });

                if (raw < 1) {
                    scanRafId = window.requestAnimationFrame(step);
                } else {
                    scanRafId = null;
                    scanner.classList.remove("is-active");
                }
            }

            scanRafId = window.requestAnimationFrame(step);
        }, TIMINGS.scanStartDelay);

        /* Stage 3 (2.9 - 3.9s): Fade/scale road scene, pop icon, stagger wordmark & tagline */
        schedule(function () {
            overlay.classList.add("is-brand-phase");
            if (scene) scene.classList.add("is-fading");
            if (brandStage) brandStage.classList.add("is-active");
        }, TIMINGS.brandPhaseDelay);

        schedule(function () {
            if (brandIcon) brandIcon.classList.add("is-visible");
        }, TIMINGS.iconPopDelay);

        chars.forEach(function (charEl, idx) {
            schedule(function () {
                charEl.classList.add("is-visible");
            }, TIMINGS.letterStartDelay + idx * TIMINGS.letterStagger);
        });

        schedule(function () {
            if (tagline) tagline.classList.add("is-visible");
        }, TIMINGS.taglineDelay);

        /* Stage 4 (4.6 - 5.5s): Curtain lift exit */
        schedule(function () {
            runExitSequence(overlay);
        }, TIMINGS.exitStartDelay);
    }

    function init() {
        /* Reduced motion: no overlay, no movement */
        if (root.classList.contains("js-reduced") || !root.classList.contains("js-anim")) {
            var overlayEl = document.getElementById("rwIntro");
            if (overlayEl && overlayEl.parentNode) {
                overlayEl.parentNode.removeChild(overlayEl);
            }
            return;
        }

        if (root.classList.contains("js-intro")) {
            startIntro();
        } else {
            var skippedOverlay = document.getElementById("rwIntro");
            if (skippedOverlay && skippedOverlay.parentNode) {
                skippedOverlay.parentNode.removeChild(skippedOverlay);
            }
            playHeroReveal();
            initScrollReveals();
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();
