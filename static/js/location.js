(function () {
    "use strict";

    function escapeHtml(value) {
        return String(value == null ? "" : value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function buildGoogleMapsUrl(lat, lng) {
        return "https://www.google.com/maps?q=" + encodeURIComponent(lat + "," + lng);
    }

    function cacheKey(lat, lng) {
        return "rw_addr_" + Number(lat).toFixed(5) + "_" + Number(lng).toFixed(5);
    }

    function getCachedAddress(lat, lng) {
        try {
            return window.localStorage.getItem(cacheKey(lat, lng));
        } catch (err) {
            return null;
        }
    }

    function setCachedAddress(lat, lng, address) {
        try {
            window.localStorage.setItem(cacheKey(lat, lng), address);
        } catch (err) {
            /* Ignore storage errors */
        }
    }

    async function resolveAddress(lat, lng) {
        var cached = getCachedAddress(lat, lng);
        if (cached) {
            return { address: cached, fromCache: true };
        }

        var url =
            "https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=18&lat=" +
            encodeURIComponent(lat) +
            "&lon=" +
            encodeURIComponent(lng);

        try {
            var response = await fetch(url, {
                headers: { "Accept": "application/json" }
            });
            if (!response.ok) return { address: null, fromCache: false };

            var data = await response.json();
            var address = (data && data.display_name ? data.display_name : "").trim();
            if (address) {
                setCachedAddress(lat, lng, address);
                return { address: address, fromCache: false };
            }
        } catch (err) {
            /* Ignore offline / network failures */
        }

        return { address: null, fromCache: false };
    }

    async function hydrateAddressElements(onResolved) {
        var nodes = Array.prototype.slice.call(
            document.querySelectorAll(".js-address-lookup")
        );

        for (var i = 0; i < nodes.length; i++) {
            var el = nodes[i];
            if (el.dataset.hasAddress === "1") continue;

            var lat = parseFloat(el.dataset.lat);
            var lng = parseFloat(el.dataset.lng);
            if (!Number.isFinite(lat) || !Number.isFinite(lng)) continue;

            var result = await resolveAddress(lat, lng);
            if (result.address) {
                el.textContent = result.address;
                el.dataset.hasAddress = "1";
                if (typeof onResolved === "function") {
                    onResolved(el, result.address);
                }
            } else if (!el.textContent.trim() || el.textContent.indexOf("Loading") !== -1) {
                el.textContent = "Address unavailable (offline)";
            }

            if (!result.fromCache && i < nodes.length - 1) {
                await new Promise(function (resolve) {
                    window.setTimeout(resolve, 1100);
                });
            }
        }
    }

    window.RoadWatchLocation = {
        escapeHtml: escapeHtml,
        buildGoogleMapsUrl: buildGoogleMapsUrl,
        resolveAddress: resolveAddress,
        hydrateAddressElements: hydrateAddressElements
    };
})();
