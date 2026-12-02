// Shared map helpers for the stop/scenario maps, built on MapLibre GL with
// OpenFreeMap vector tiles (free, no API key, OpenStreetMap data).
import * as maplibregl from '../vendor/maplibre-gl/maplibre-gl.mjs';

export { maplibregl };

export const STYLE_URL = 'https://tiles.openfreemap.org/styles/liberty';

// MapLibre zoom levels are one lower than Leaflet's for the same scale
// (512px vs 256px tiles), so these are the old Leaflet values minus one.
export const ZOOM = {
    overview: 11,
    stop: 15,
    single: 17,
};

const DEFAULT_CENTER = [4.32, 52.05];  // [lng, lat], Den Haag
// Not the old Leaflet 'mapView' key: its zoom levels would be off by one.
const VIEW_KEY = 'openebs.mapView';

function loadView() {
    try {
        var view = JSON.parse(window.localStorage.getItem(VIEW_KEY) || 'null');
        if (view && isFinite(view.lng) && isFinite(view.lat) && isFinite(view.zoom)) {
            return view;
        }
    } catch (err) {
        // Storage unavailable or corrupt: fall back to the default view.
    }
    return null;
}

function saveView(map) {
    var center = map.getCenter();
    try {
        window.localStorage.setItem(VIEW_KEY, JSON.stringify({lng: center.lng, lat: center.lat, zoom: map.getZoom()}));
    } catch (err) {
        // Ignore: remembering the view is a convenience only.
    }
}

// The OpenFreeMap styles prefer English names ("The Hague"); use Dutch or
// the local name instead.
function useDutchLabels(map) {
    map.getStyle().layers.forEach(function (layer) {
        if (layer.type !== 'symbol') {
            return;
        }
        var field = map.getLayoutProperty(layer.id, 'text-field');
        if (field && JSON.stringify(field).indexOf('name_en') !== -1) {
            map.setLayoutProperty(layer.id, 'text-field', ['coalesce', ['get', 'name:nl'], ['get', 'name']]);
        }
    });
}

/**
 * Create a map in `container`. With `restoreView`, the last viewed position is
 * restored and remembered; `map.restoredView` tells whether that happened.
 */
export function createMap(container, options) {
    options = options || {};
    var saved = options.restoreView ? loadView() : null;
    var map = new maplibregl.Map({
        container: container,
        style: STYLE_URL,
        center: saved ? [saved.lng, saved.lat] : (options.center || DEFAULT_CENTER),
        zoom: saved ? saved.zoom : (options.zoom || ZOOM.overview),
        attributionControl: {compact: true},
    });
    map.addControl(new maplibregl.NavigationControl({showCompass: false}), 'top-left');
    map.on('style.load', function () {
        useDutchLabels(map);
    });
    if (options.restoreView) {
        map.on('moveend', function () {
            saveView(map);
        });
    }
    map.restoredView = !!saved;
    return map;
}

/** Resolves once the map style is loaded and sources/layers can be added. */
export function whenLoaded(map) {
    return new Promise(function (resolve) {
        if (map.loaded()) {
            resolve(map);
        } else {
            map.once('load', function () {
                resolve(map);
            });
        }
    });
}

export function fetchJSON(url) {
    return fetch(url, {credentials: 'same-origin', headers: {'Accept': 'application/json'}}).then(function (response) {
        if (!response.ok) {
            throw new Error(url + ': HTTP ' + response.status);
        }
        return response.json();
    });
}

/**
 * Add a GeoJSON FeatureCollection of stops as a circle layer. Each feature may
 * carry `fillColor` and `strokeColor` properties. `onClick(feature, lngLat)`
 * receives the original feature (MapLibre's own copy flattens properties).
 */
export function addStopLayer(map, id, collection, options) {
    options = options || {};
    collection.features.forEach(function (feature, index) {
        feature.id = index;
    });
    map.addSource(id, {type: 'geojson', data: collection});
    map.addLayer({
        id: id,
        type: 'circle',
        source: id,
        paint: {
            'circle-radius': options.radius || 9,
            'circle-color': ['coalesce', ['get', 'fillColor'], '#3388ff'],
            'circle-opacity': 0.8,
            'circle-stroke-color': ['coalesce', ['get', 'strokeColor'], '#000'],
            'circle-stroke-width': 2,
        },
    });
    map.on('mouseenter', id, function () {
        map.getCanvas().style.cursor = 'pointer';
    });
    map.on('mouseleave', id, function () {
        map.getCanvas().style.cursor = '';
    });
    if (options.onClick) {
        map.on('click', id, function (e) {
            var feature = collection.features[e.features[0].id];
            options.onClick(feature, feature.geometry.coordinates);
        });
    }
    return map.getSource(id);
}

export function openPopup(map, lngLat, html) {
    return new maplibregl.Popup({maxWidth: '360px', offset: 12}).setLngLat(lngLat).setHTML(html).addTo(map);
}

/** Zoom to a PostGIS extent [xmin, ymin, xmax, ymax]; a single point gets a close zoom. */
export function zoomToExtent(map, extent) {
    if (!extent) {
        return;
    }
    if (extent[0] === extent[2] && extent[1] === extent[3]) {
        map.jumpTo({center: [extent[0], extent[1]], zoom: ZOOM.single});
    } else {
        map.fitBounds([[extent[0], extent[1]], [extent[2], extent[3]]], {padding: 40, maxZoom: ZOOM.single, animate: false});
    }
}

/** Extent [xmin, ymin, xmax, ymax] of the point features in a FeatureCollection, or null. */
export function collectionExtent(collection) {
    var extent = null;
    collection.features.forEach(function (feature) {
        var c = feature.geometry && feature.geometry.coordinates;
        if (!c) {
            return;
        }
        if (extent === null) {
            extent = [c[0], c[1], c[0], c[1]];
        } else {
            extent = [Math.min(extent[0], c[0]), Math.min(extent[1], c[1]), Math.max(extent[2], c[0]), Math.max(extent[3], c[1])];
        }
    });
    return extent;
}

/** [fill, stroke] colours per operator. */
export function colorsForDataownercode(dataownercode) {
    switch (dataownercode) {
        case 'HTM':
            return ['#FF0000', '#000'];
        case 'VTN':
            return ['#FFF', '#E40E26'];
        case 'ARR':
            return ['#42AEB6', '#000'];
        case 'EBS':
            return ['#16C1F3', '#6CBD45'];
        case 'CXX':
            return ['#005758', '#C3F321'];
        case 'GVB':
            return ['#2569B3', '#FFF'];
        case 'RET':
            return ['#00477F', '#FF0000'];
        case 'QBUZZ':
            return ['#FF7C00', '#000'];
        case 'KEOLIS':
            return ['#FF9700', '#000066'];
        case 'SYNTUS':
            return ['#FF9700', '#000066'];
        case 'ZTM':
            return ['#0096FF', '#000'];
        case 'WPD':
            return ['#FF4D00', '#000'];
        case 'DOEKSEN':
            return ['#0096FF', '#000'];
        case 'TESO':
            return ['#9FC5E8', '#000'];
        default:
            return ['#FFFF00', '#000'];
    }
}

/** Size a full-page map to fill the window below its own top edge. */
export function fillWindow(element) {
    function resize() {
        var top = element.getBoundingClientRect().top + window.scrollY;
        element.style.height = Math.max(300, window.innerHeight - top) + 'px';
    }
    resize();
    window.addEventListener('resize', resize);
}
