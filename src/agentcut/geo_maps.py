"""Universal Global Precision Cartography Engine for AgentCut v4.0.0.

Supports ANY country on Earth:
- 42 bundled high-accuracy regional & global countries (all major Arab/MENA,
  Mediterranean, Europe, Americas, Asia-Pacific, Africa) with multi-polygon
  islands (Sicily, Sardinia, Crete, Great Britain, Japan Honshu/Hokkaido/Kyushu)
- External GeoJSON file loader (`geojson_file`) supporting Natural Earth
  `ne_110m_admin_0_countries.geojson` / `ne_50m_admin_0_countries.geojson`
  for all 195 countries on Earth with automatic ISO-3 / ISO-2 / Arabic / English lookup
- Built-in `WORLD_CITIES` gazetteer (resolve pins by city name in Arabic or English)
- True Web Mercator projection (`project_mercator`), ocean depth gradient,
  lat/lon graticule, coastline relief shadow, diagonal hatching, compass rose,
  dynamic `km` scale bar, Bezier flow beacons, and live coordinate HUD.
"""
from __future__ import annotations

import html as _html
import json
import math
import pathlib


def _esc(text: str) -> str:
    return _html.escape(str(text), quote=False)


def _attr(text: str) -> str:
    return _html.escape(str(text), quote=True)


# 42 bundled GeoJSON countries (lon, lat) — multi-polygon supported.
BUILTIN_GEOJSON: dict[str, dict] = {
    "LBY": {
        "name": "ليبيا", "en": "Libya", "iso2": "LY",
        "polygons": [[
            [11.56, 33.17], [12.08, 32.92], [12.48, 32.82], [13.19, 32.90],
            [13.72, 32.78], [14.26, 32.65], [14.56, 32.49], [15.10, 32.38],
            [15.22, 32.10], [15.36, 31.65], [15.72, 31.34], [16.59, 31.20],
            [17.35, 31.12], [18.18, 30.82], [18.88, 30.42], [19.56, 30.38],
            [20.06, 31.10], [20.07, 32.12], [20.52, 32.52], [21.18, 32.78],
            [21.85, 32.92], [22.64, 32.77], [23.18, 32.56], [23.42, 32.24],
            [23.98, 32.08], [24.62, 31.92], [25.15, 31.66], [25.00, 31.15],
            [24.82, 30.25], [25.00, 29.15], [25.00, 25.00], [25.00, 22.00],
            [25.00, 20.00], [24.00, 20.00], [24.00, 19.50], [21.80, 20.55],
            [19.40, 21.75], [16.80, 22.92], [15.00, 23.00], [14.20, 22.68],
            [13.20, 23.10], [11.98, 23.52], [11.35, 24.45], [10.45, 24.92],
            [9.95, 25.75], [9.90, 26.85], [9.42, 28.10], [9.50, 30.15],
            [9.98, 30.92], [10.68, 31.95], [11.20, 32.55], [11.56, 33.17],
        ]],
    },
    "TUN": {
        "name": "تونس", "en": "Tunisia", "iso2": "TN",
        "polygons": [[
            [8.64, 36.94], [9.45, 37.28], [10.22, 37.24], [10.32, 36.85],
            [11.05, 37.07], [11.12, 36.70], [10.62, 36.40], [10.55, 35.82],
            [11.05, 35.50], [11.02, 34.82], [10.75, 34.72], [10.08, 34.05],
            [10.12, 33.85], [10.95, 33.82], [11.56, 33.17], [11.20, 32.55],
            [10.68, 31.95], [9.98, 30.92], [9.50, 30.15], [8.85, 31.60],
            [8.15, 32.95], [7.54, 33.88], [8.18, 34.68], [8.36, 35.58], [8.64, 36.94],
        ]],
    },
    "EGY": {
        "name": "مصر", "en": "Egypt", "iso2": "EG",
        "polygons": [[[25.15, 31.66], [26.20, 31.52], [27.25, 31.36], [28.45, 31.08], [29.40, 30.92], [29.92, 31.22], [30.38, 31.46], [30.95, 31.58], [31.48, 31.54], [31.88, 31.46], [32.32, 31.26], [33.12, 31.12], [33.82, 31.18], [34.22, 31.32], [34.58, 30.45], [34.90, 29.50], [34.56, 28.52], [34.26, 27.74], [33.80, 28.25], [33.15, 29.12], [32.56, 29.96], [32.42, 29.45], [32.78, 28.62], [33.35, 27.95], [33.92, 27.18], [34.35, 26.25], [34.82, 25.45], [35.48, 24.15], [36.12, 23.15], [36.88, 22.00], [31.50, 22.00], [25.00, 22.00], [25.00, 25.00], [25.00, 29.15], [24.82, 30.25], [25.00, 31.15], [25.15, 31.66]]]
    },
    "DZA": {
        "name": "الجزائر", "en": "Algeria", "iso2": "DZ",
        "polygons": [[
            [-2.20, 35.10], [-0.65, 35.75], [1.30, 36.55], [3.05, 36.78],
            [5.08, 36.75], [6.45, 37.05], [7.78, 36.92], [8.64, 36.94],
            [8.36, 35.58], [8.18, 34.68], [7.54, 33.88], [8.15, 32.95],
            [8.85, 31.60], [9.50, 30.15], [9.42, 28.10], [9.90, 26.85],
            [9.95, 25.75], [10.45, 24.92], [11.35, 24.45], [11.98, 23.52],
            [9.80, 21.80], [5.80, 19.45], [3.20, 19.00], [-1.00, 21.80],
            [-4.80, 25.00], [-8.65, 27.65], [-6.80, 29.60], [-3.20, 31.60],
            [-1.70, 33.40], [-2.20, 35.10],
        ]],
    },
    "MAR": {
        "name": "المغرب", "en": "Morocco", "iso2": "MA",
        "polygons": [[
            [-5.80, 35.80], [-3.00, 35.20], [-2.20, 35.10], [-1.70, 33.40],
            [-3.20, 31.60], [-6.80, 29.60], [-8.65, 27.65], [-13.20, 27.65],
            [-11.60, 28.20], [-9.65, 30.40], [-9.25, 32.30], [-7.60, 33.60],
            [-6.40, 34.80], [-5.80, 35.80],
        ]],
    },
    "SDN": {
        "name": "السودان", "en": "Sudan", "iso2": "SD",
        "polygons": [[
            [25.00, 22.00], [36.88, 22.00], [37.20, 18.00], [35.00, 15.00],
            [34.20, 11.50], [29.00, 9.80], [24.00, 10.50], [22.50, 14.50],
            [24.00, 19.50], [24.00, 20.00], [25.00, 20.00], [25.00, 22.00],
        ]],
    },
    "TCD": {
        "name": "تشاد", "en": "Chad", "iso2": "TD",
        "polygons": [[
            [15.00, 23.00], [16.80, 22.92], [19.40, 21.75], [21.80, 20.55],
            [24.00, 19.50], [22.50, 14.50], [21.50, 10.50], [15.50, 8.20],
            [14.20, 12.80], [14.00, 19.50], [15.00, 23.00],
        ]],
    },
    "NER": {
        "name": "النيجر", "en": "Niger", "iso2": "NE",
        "polygons": [[
            [8.00, 19.50], [9.80, 21.80], [11.98, 23.52], [13.20, 23.10],
            [14.20, 22.68], [15.00, 23.00], [14.00, 19.50], [14.20, 13.50],
            [7.50, 13.20], [2.40, 12.00], [0.50, 14.80], [4.20, 16.50], [8.00, 19.50],
        ]],
    },
    "SAU": {
        "name": "السعودية", "en": "Saudi Arabia", "iso2": "SA",
        "polygons": [[
            [34.90, 29.35], [37.00, 30.80], [39.15, 32.15], [42.00, 31.10],
            [46.50, 29.10], [48.50, 28.50], [50.20, 26.20], [51.30, 24.40],
            [55.20, 22.00], [52.00, 19.00], [47.00, 17.50], [43.00, 16.40],
            [41.40, 18.20], [39.15, 21.50], [37.20, 24.60], [35.40, 27.60], [34.90, 29.35],
        ]],
    },
    "ARE": {
        "name": "الإمارات", "en": "UAE", "iso2": "AE",
        "polygons": [[
            [51.60, 24.00], [54.40, 24.50], [56.25, 25.90], [56.35, 24.90],
            [55.80, 24.00], [55.20, 22.65], [51.60, 22.90], [51.60, 24.00],
        ]],
    },
    "QAT": {
        "name": "قطر", "en": "Qatar", "iso2": "QA",
        "polygons": [[[50.75, 24.55], [51.20, 26.15], [51.60, 25.30], [51.35, 24.50], [50.75, 24.55]]],
    },
    "KWT": {
        "name": "الكويت", "en": "Kuwait", "iso2": "KW",
        "polygons": [[[46.55, 29.10], [47.95, 30.08], [48.42, 29.35], [48.40, 28.55], [46.55, 29.10]]],
    },
    "OMN": {
        "name": "عُمان", "en": "Oman", "iso2": "OM",
        "polygons": [[
            [55.80, 24.00], [59.80, 22.50], [58.80, 20.20], [54.00, 17.00],
            [53.10, 16.65], [52.00, 19.00], [55.20, 22.00], [55.80, 24.00],
        ]],
    },
    "YEM": {
        "name": "اليمن", "en": "Yemen", "iso2": "YE",
        "polygons": [[
            [43.00, 16.40], [47.00, 17.50], [52.00, 19.00], [53.10, 16.65],
            [51.20, 15.10], [48.00, 14.00], [45.00, 12.80], [43.30, 12.65],
            [42.80, 15.20], [43.00, 16.40],
        ]],
    },
    "IRQ": {
        "name": "العراق", "en": "Iraq", "iso2": "IQ",
        "polygons": [[
            [38.80, 33.40], [41.20, 36.80], [42.40, 37.30], [44.80, 37.10],
            [46.20, 34.40], [47.80, 31.00], [48.50, 29.90], [46.50, 29.10],
            [42.00, 31.10], [39.15, 32.15], [38.80, 33.40],
        ]],
    },
    "SYR": {
        "name": "سوريا", "en": "Syria", "iso2": "SY",
        "polygons": [[
            [35.70, 35.90], [38.00, 36.85], [42.35, 37.10], [41.20, 35.10],
            [38.80, 33.40], [36.80, 32.40], [35.80, 33.20], [35.90, 34.70], [35.70, 35.90],
        ]],
    },
    "JOR": {
        "name": "الأردن", "en": "Jordan", "iso2": "JO",
        "polygons": [[
            [35.60, 32.70], [36.80, 32.40], [38.80, 33.40], [39.15, 32.15],
            [37.00, 30.80], [35.00, 29.50], [35.50, 31.50], [35.60, 32.70],
        ]],
    },
    "LBN": {
        "name": "لبنان", "en": "Lebanon", "iso2": "LB",
        "polygons": [[[35.10, 33.10], [35.60, 33.90], [36.00, 34.65], [36.50, 34.20], [35.80, 33.20], [35.10, 33.10]]],
    },
    "PSE": {
        "name": "فلسطين", "en": "Palestine", "iso2": "PS",
        "polygons": [[[34.22, 31.32], [35.10, 33.10], [35.60, 32.70], [35.40, 31.20], [34.90, 29.50], [34.22, 31.32]]],
    },
    "TUR": {
        "name": "تركيا", "en": "Turkey", "iso2": "TR",
        "polygons": [[[26.35, 41.72], [27.95, 41.95], [29.05, 41.22], [30.65, 41.18], [32.35, 41.78], [33.85, 42.02], [35.15, 42.05], [36.35, 41.32], [38.45, 40.95], [40.25, 41.05], [41.55, 41.52], [43.45, 41.12], [44.78, 39.72], [44.28, 38.25], [44.65, 37.18], [42.35, 37.12], [40.15, 37.05], [37.95, 36.82], [36.62, 36.78], [36.12, 35.92], [35.65, 36.58], [34.62, 36.78], [33.35, 36.12], [31.95, 36.55], [30.72, 36.88], [29.12, 36.62], [27.45, 37.05], [26.85, 38.42], [26.15, 39.55], [26.42, 40.55], [26.35, 41.72]]]
    },
    "IRN": {
        "name": "إيران", "en": "Iran", "iso2": "IR",
        "polygons": [[
            [44.60, 39.75], [48.50, 38.40], [50.20, 36.90], [54.00, 37.10],
            [60.80, 36.60], [61.50, 29.80], [61.40, 25.20], [56.50, 26.80],
            [52.50, 27.60], [49.00, 30.00], [46.20, 34.40], [44.60, 39.75],
        ]],
    },
    "ITA": {
        "name": "إيطاليا", "en": "Italy", "iso2": "IT",
        "polygons": [
            [
                [7.60, 43.80], [8.95, 44.42], [9.85, 44.08], [10.30, 43.55],
                [11.20, 42.40], [12.45, 41.72], [13.95, 40.92], [15.05, 40.25],
                [15.85, 39.40], [15.65, 38.12], [16.12, 37.92], [16.72, 38.68],
                [17.15, 39.05], [16.58, 39.75], [17.25, 40.42], [18.48, 40.12],
                [18.12, 40.65], [16.85, 41.15], [16.15, 41.88], [14.70, 42.10],
                [13.52, 43.62], [12.35, 44.45], [12.38, 45.45], [13.78, 45.65],
                [12.20, 46.65], [10.45, 46.50], [8.40, 46.15], [7.00, 45.45], [7.60, 43.80],
            ],
            [[12.45, 37.82], [13.38, 38.18], [14.55, 38.08], [15.64, 38.26], [15.32, 37.50], [15.10, 36.68], [14.12, 37.05], [13.10, 37.48], [12.45, 37.82]],
            [[8.20, 40.95], [9.28, 41.24], [9.82, 40.55], [9.68, 39.22], [8.85, 38.90], [8.38, 39.42], [8.42, 40.25], [8.20, 40.95]],
        ],
    },
    "MLT": {
        "name": "مالطا", "en": "Malta", "iso2": "MT",
        "polygons": [[[14.18, 35.98], [14.56, 35.92], [14.54, 35.80], [14.22, 35.84], [14.18, 35.98]]],
    },
    "GRC": {
        "name": "اليونان", "en": "Greece", "iso2": "GR",
        "polygons": [
            [[20.02, 39.72], [21.10, 40.85], [22.90, 41.25], [24.80, 41.22], [26.25, 40.95], [25.60, 40.60], [23.80, 40.25], [22.95, 39.95], [23.35, 39.15], [24.02, 37.98], [23.10, 37.45], [22.42, 36.45], [21.65, 36.85], [21.25, 37.95], [20.75, 38.85], [20.02, 39.72]],
            [[23.52, 35.52], [24.55, 35.42], [25.75, 35.35], [26.32, 35.24], [25.85, 35.02], [24.75, 34.95], [23.58, 35.22], [23.52, 35.52]],
        ],
    },
    "FRA": {
        "name": "فرنسا", "en": "France", "iso2": "FR",
        "polygons": [
            [[-4.75, 48.40], [-1.60, 49.65], [2.50, 51.05], [5.90, 49.50], [8.20, 49.00], [7.55, 47.60], [6.80, 45.80], [7.50, 43.80], [5.10, 43.25], [3.15, 42.45], [-1.75, 43.35], [-1.20, 46.20], [-4.75, 48.40]],
            [[8.60, 42.90], [9.55, 42.95], [9.40, 41.40], [8.65, 41.70], [8.60, 42.90]],
        ],
    },
    "DEU": {
        "name": "ألمانيا", "en": "Germany", "iso2": "DE",
        "polygons": [[[6.00, 51.00], [7.20, 53.50], [8.60, 54.90], [11.20, 54.35], [14.30, 53.90], [14.95, 51.10], [12.15, 50.25], [13.80, 48.60], [12.90, 47.50], [9.60, 47.55], [7.55, 47.60], [8.20, 49.00], [6.00, 51.00]]],
    },
    "GBR": {
        "name": "المملكة المتحدة", "en": "United Kingdom", "iso2": "GB",
        "polygons": [
            [[-5.60, 50.10], [-3.10, 51.40], [-4.90, 51.90], [-3.20, 53.40], [-4.90, 55.20], [-6.20, 57.50], [-3.10, 58.65], [-1.80, 57.60], [-2.10, 55.80], [0.10, 53.60], [1.75, 52.50], [1.35, 51.10], [-2.00, 50.60], [-5.60, 50.10]],
            [[-8.10, 54.50], [-6.00, 55.25], [-5.45, 54.40], [-6.60, 54.05], [-8.10, 54.50]],
        ],
    },
    "ESP": {
        "name": "إسبانيا", "en": "Spain", "iso2": "ES",
        "polygons": [[[-9.25, 42.90], [-7.50, 43.75], [-1.75, 43.35], [3.15, 42.45], [0.80, 40.70], [-0.45, 38.30], [-2.10, 36.75], [-5.60, 36.00], [-7.40, 37.20], [-7.10, 39.50], [-6.50, 41.80], [-8.80, 41.90], [-9.25, 42.90]]],
    },
    "UKR": {
        "name": "أوكرانيا", "en": "Ukraine", "iso2": "UA",
        "polygons": [[[22.20, 48.40], [23.80, 51.50], [28.00, 51.50], [32.50, 52.30], [36.50, 50.30], [40.20, 49.20], [38.20, 47.10], [35.50, 45.20], [32.50, 45.30], [30.60, 46.40], [28.50, 45.40], [26.00, 48.10], [22.20, 48.40]]],
    },
    "RUS": {
        "name": "روسيا", "en": "Russia", "iso2": "RU",
        "polygons": [[[28.00, 60.00], [33.00, 69.00], [50.00, 69.50], [72.00, 72.50], [105.00, 76.50], [140.00, 72.00], [176.00, 66.00], [160.00, 55.00], [140.00, 53.00], [132.00, 43.00], [118.00, 49.80], [88.00, 49.50], [65.00, 54.00], [50.00, 51.00], [47.00, 45.50], [40.00, 43.50], [37.00, 45.20], [38.00, 48.00], [32.50, 52.30], [28.00, 56.00], [28.00, 60.00]]],
    },
    "USA": {
        "name": "الولايات المتحدة", "en": "United States", "iso2": "US",
        "polygons": [
            [[-124.70, 48.40], [-122.50, 49.00], [-95.15, 49.00], [-89.00, 48.00], [-83.00, 45.80], [-76.00, 44.00], [-71.00, 45.00], [-67.00, 47.20], [-67.00, 44.80], [-70.00, 41.80], [-74.00, 40.50], [-75.50, 35.20], [-81.00, 31.00], [-80.20, 25.20], [-82.50, 27.80], [-84.00, 30.00], [-89.50, 29.20], [-97.20, 26.00], [-99.50, 27.50], [-103.00, 29.00], [-106.50, 31.80], [-111.00, 31.30], [-117.10, 32.55], [-120.60, 34.60], [-122.50, 37.80], [-124.40, 40.40], [-124.70, 48.40]],
            [[-166.00, 60.00], [-162.00, 70.00], [-141.00, 69.60], [-141.00, 60.20], [-152.00, 59.50], [-162.00, 55.20], [-166.00, 60.00]],
        ],
    },
    "CAN": {
        "name": "كندا", "en": "Canada", "iso2": "CA",
        "polygons": [[[-141.00, 69.60], [-124.00, 70.00], [-95.00, 72.00], [-65.00, 66.00], [-55.60, 52.00], [-60.00, 46.00], [-67.00, 47.20], [-75.00, 45.00], [-83.00, 45.80], [-95.15, 49.00], [-122.50, 49.00], [-130.00, 54.50], [-141.00, 60.20], [-141.00, 69.60]]],
    },
    "MEX": {
        "name": "المكسيك", "en": "Mexico", "iso2": "MX",
        "polygons": [[[-117.10, 32.55], [-111.00, 31.30], [-106.50, 31.80], [-99.50, 27.50], [-97.20, 26.00], [-97.50, 21.50], [-95.50, 18.50], [-90.50, 19.80], [-87.00, 21.40], [-88.30, 18.50], [-92.20, 14.60], [-98.50, 16.50], [-105.50, 20.50], [-109.50, 25.80], [-114.80, 31.50], [-117.10, 32.55]]],
    },
    "BRA": {
        "name": "البرازيل", "en": "Brazil", "iso2": "BR",
        "polygons": [[[-70.00, 1.50], [-60.50, 5.20], [-51.50, 4.00], [-48.50, -0.50], [-41.00, -2.80], [-34.80, -7.20], [-38.50, -13.00], [-40.00, -21.00], [-48.50, -26.00], [-53.40, -33.70], [-57.60, -30.20], [-54.50, -25.50], [-58.00, -20.00], [-65.00, -11.50], [-73.80, -7.50], [-70.00, 1.50]]],
    },
    "ARG": {
        "name": "الأرجنتين", "en": "Argentina", "iso2": "AR",
        "polygons": [[[-66.50, -22.00], [-57.80, -25.50], [-53.80, -26.20], [-58.20, -34.60], [-56.80, -38.00], [-63.50, -41.00], [-65.50, -45.50], [-68.50, -52.50], [-67.50, -55.00], [-72.00, -51.50], [-71.50, -41.00], [-69.50, -32.00], [-67.00, -26.00], [-66.50, -22.00]]],
    },
    "CHN": {
        "name": "الصين", "en": "China", "iso2": "CN",
        "polygons": [[[73.60, 39.50], [76.50, 41.20], [80.20, 44.80], [83.50, 47.20], [87.50, 49.15], [91.20, 46.80], [96.00, 44.50], [105.50, 42.20], [111.80, 44.80], [116.20, 45.20], [119.50, 49.80], [122.40, 53.40], [127.50, 50.20], [134.80, 48.30], [131.20, 43.20], [126.80, 41.50], [124.00, 40.00], [121.60, 38.90], [119.20, 39.80], [118.20, 38.20], [122.50, 37.40], [119.80, 35.10], [121.90, 31.20], [121.20, 28.40], [119.60, 25.50], [116.50, 23.10], [113.20, 22.20], [108.20, 21.50], [103.20, 22.50], [100.00, 21.50], [97.60, 24.80], [97.50, 28.00], [92.00, 27.60], [88.00, 27.80], [81.50, 30.20], [78.80, 33.20], [75.20, 36.80], [73.60, 39.50]]]
    },
    "JPN": {
        "name": "اليابان", "en": "Japan", "iso2": "JP",
        "polygons": [
            [[130.90, 34.00], [133.50, 35.50], [136.50, 36.80], [139.00, 38.00], [140.50, 41.30], [141.90, 39.60], [140.80, 36.00], [139.80, 35.20], [137.00, 34.60], [135.20, 34.50], [133.00, 34.30], [130.90, 34.00]],
            [[140.00, 41.50], [141.70, 45.50], [145.60, 43.40], [143.20, 42.00], [140.00, 41.50]],
            [[129.80, 33.40], [131.60, 33.60], [131.50, 31.20], [130.20, 31.30], [129.80, 33.40]],
        ],
    },
    "KOR": {
        "name": "كوريا الجنوبية", "en": "South Korea", "iso2": "KR",
        "polygons": [[[126.20, 37.80], [128.40, 38.60], [129.40, 36.00], [129.00, 35.10], [126.50, 34.50], [126.10, 36.50], [126.20, 37.80]]],
    },
    "IND": {
        "name": "الهند", "en": "India", "iso2": "IN",
        "polygons": [[[68.20, 23.80], [70.50, 27.50], [74.50, 32.50], [77.50, 35.20], [79.50, 30.80], [84.50, 27.50], [88.50, 27.80], [96.50, 28.00], [93.00, 22.80], [88.50, 21.80], [85.00, 19.50], [80.20, 13.00], [77.50, 8.10], [75.00, 12.80], [72.80, 19.00], [70.00, 21.20], [68.20, 23.80]]],
    },
    "AUS": {
        "name": "أستراليا", "en": "Australia", "iso2": "AU",
        "polygons": [[[113.50, -22.00], [122.00, -17.50], [131.00, -12.00], [136.80, -12.50], [142.50, -10.80], [146.50, -18.50], [153.50, -28.00], [150.00, -37.50], [141.00, -38.00], [135.50, -34.50], [129.00, -31.80], [115.00, -34.20], [113.50, -22.00]]],
    },
    "ZAF": {
        "name": "جنوب أفريقيا", "en": "South Africa", "iso2": "ZA",
        "polygons": [[[16.50, -28.60], [20.00, -24.80], [25.50, -25.00], [31.20, -22.40], [32.90, -26.80], [30.80, -30.50], [25.60, -34.00], [20.00, -34.80], [18.30, -33.90], [16.50, -28.60]]],
    },
    "NGA": {
        "name": "نيجيريا", "en": "Nigeria", "iso2": "NG",
        "polygons": [[[2.70, 6.40], [3.80, 11.50], [7.50, 13.20], [14.20, 13.50], [13.50, 10.00], [9.00, 4.60], [6.00, 4.30], [2.70, 6.40]]],
    },
}

# Built-in World & Arab Cities Gazetteer (Arabic & English aliases -> lat, lon)
WORLD_CITIES: dict[str, tuple[float, float]] = {
    "طرابلس": (32.89, 13.19), "tripoli": (32.89, 13.19),
    "بنغازي": (32.12, 20.07), "benghazi": (32.12, 20.07),
    "سرت": (31.20, 16.59), "sirte": (31.20, 16.59),
    "مصراتة": (32.38, 15.09), "misrata": (32.38, 15.09),
    "سبها": (27.04, 14.43), "sebha": (27.04, 14.43),
    "القاهرة": (30.04, 31.24), "cairo": (30.04, 31.24),
    "تونس": (36.81, 10.18), "tunis": (36.81, 10.18),
    "الجزائر": (36.75, 3.06), "algiers": (36.75, 3.06),
    "الرباط": (34.02, -6.84), "rabat": (34.02, -6.84),
    "الرياض": (24.71, 46.68), "riyadh": (24.71, 46.68),
    "جدة": (21.49, 39.19), "jeddah": (21.49, 39.19),
    "دبي": (25.20, 55.27), "dubai": (25.20, 55.27),
    "أبوظبي": (24.45, 54.38), "abu dhabi": (24.45, 54.38),
    "الدوحة": (25.29, 51.53), "doha": (25.29, 51.53),
    "بغداد": (33.31, 44.37), "baghdad": (33.31, 44.37),
    "دمشق": (33.51, 36.29), "damascus": (33.51, 36.29),
    "بيروت": (33.89, 35.50), "beirut": (33.89, 35.50),
    "القدس": (31.77, 35.21), "jerusalem": (31.77, 35.21),
    "غزة": (31.50, 34.47), "gaza": (31.50, 34.47),
    "عمّان": (31.95, 35.91), "amman": (31.95, 35.91),
    "صنعاء": (15.37, 44.19), "sanaa": (15.37, 44.19),
    "الخرطوم": (15.50, 32.56), "khartoum": (15.50, 32.56),
    "إسطنبول": (41.01, 28.98), "istanbul": (41.01, 28.98),
    "أنقرة": (39.93, 32.86), "ankara": (39.93, 32.86),
    "طهران": (35.69, 51.39), "tehran": (35.69, 51.39),
    "روما": (41.90, 12.50), "rome": (41.90, 12.50),
    "أثينا": (37.98, 23.73), "athens": (37.98, 23.73),
    "باريس": (48.86, 2.35), "paris": (48.86, 2.35),
    "برلين": (52.52, 13.40), "berlin": (52.52, 13.40),
    "لندن": (51.51, -0.13), "london": (51.51, -0.13),
    "مدريد": (40.42, -3.70), "madrid": (40.42, -3.70),
    "موسكو": (55.76, 37.62), "moscow": (55.76, 37.62),
    "كييف": (50.45, 30.52), "kyiv": (50.45, 30.52),
    "واشنطن": (38.91, -77.04), "washington": (38.91, -77.04),
    "نيويورك": (40.71, -74.01), "new york": (40.71, -74.01),
    "بكين": (39.90, 116.41), "beijing": (39.90, 116.41),
    "شنغهاي": (31.23, 121.47), "shanghai": (31.23, 121.47),
    "طوكيو": (35.68, 139.65), "tokyo": (35.68, 139.65),
    "سيول": (37.57, 126.98), "seoul": (37.57, 126.98),
    "نيودلهي": (28.61, 77.21), "new delhi": (28.61, 77.21),
    "سيدني": (-33.87, 151.21), "sydney": (-33.87, 151.21),
    "برازيليا": (-15.79, -47.88), "brasilia": (-15.79, -47.88),
}


def list_geojson_countries() -> list[str]:
    """Return sorted ISO-3 country codes bundled in BUILTIN_GEOJSON."""
    return sorted(BUILTIN_GEOJSON.keys())


def resolve_country_code(query: str) -> str | None:
    """Resolve an ISO-3, ISO-2, Arabic name, or English name to a canonical ISO-3 code."""
    q = str(query or "").strip()
    if not q:
        return None
    qu = q.upper()
    if qu in BUILTIN_GEOJSON:
        return qu
    ql = q.lower()
    for code, entry in BUILTIN_GEOJSON.items():
        if entry.get("iso2", "").upper() == qu:
            return code
        if entry.get("en", "").lower() == ql or entry.get("name", "") == q:
            return code
    return qu if len(qu) == 3 and qu.isalpha() else None


def resolve_city_coords(city: str) -> tuple[float, float] | None:
    """Resolve a city name (Arabic or English) to (lat, lon) from WORLD_CITIES."""
    key = str(city or "").strip().lower()
    return WORLD_CITIES.get(key) or WORLD_CITIES.get(str(city or "").strip())


def load_external_geojson(path: str, filter_codes: list[str] | None = None) -> dict | None:
    """Load an external GeoJSON file (e.g., Natural Earth ne_110m/ne_50m) with optional country filtering."""
    p = pathlib.Path(path)
    if not p.is_file():
        return None
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not data.get("features"):
        return None
    if not filter_codes:
        return data
    wanted = {str(c).upper() for c in filter_codes}
    kept = []
    for feat in data["features"]:
        props = feat.get("properties") or {}
        candidates = {
            str(props.get(k, "")).upper()
            for k in ("ISO_A3", "iso_a3", "ADM0_A3", "code", "ISO_A2", "iso_a2", "NAME", "name", "ADMIN")
            if props.get(k)
        }
        if candidates & wanted:
            kept.append(feat)
    return {"type": "FeatureCollection", "features": kept} if kept else data


def _merc_y(lat: float) -> float:
    lat_c = max(-82.0, min(82.0, float(lat)))
    rad = math.radians(lat_c)
    return math.log(math.tan(math.pi / 4.0 + rad / 2.0))


def project_mercator(
    lon: float,
    lat: float,
    bbox: tuple[float, float, float, float],
    width: float = 560.0,
    height: float = 360.0,
    pad: float = 24.0,
) -> tuple[float, float]:
    """True Web Mercator projection from (lon, lat) into SVG (x, y)."""
    min_lon, min_lat, max_lon, max_lat = bbox
    min_x, max_x = math.radians(min_lon), math.radians(max_lon)
    min_y, max_y = _merc_y(min_lat), _merc_y(max_lat)
    dx = max(1e-6, max_x - min_x)
    dy = max(1e-6, max_y - min_y)
    uw = width - 2 * pad
    uh = height - 2 * pad
    scale = min(uw / dx, uh / dy)
    ox = (width - dx * scale) / 2.0
    oy = (height - dy * scale) / 2.0
    px = ox + (math.radians(lon) - min_x) * scale
    py = height - (oy + (_merc_y(lat) - min_y) * scale)
    return round(px, 2), round(py, 2)


project_lonlat = project_mercator


def _extract_polygons(
    geojson: dict | None,
    countries: list[str] | None,
    geojson_file: str | None = None,
) -> list[dict]:
    """Extract normalized [{code, name, rings}] from external GeoJSON, inline GeoJSON, or country names/codes."""
    resolved_codes = [c for c in (resolve_country_code(x) for x in (countries or [])) if c]
    if geojson_file and not geojson:
        geojson = load_external_geojson(geojson_file, filter_codes=resolved_codes or None)

    features: list[dict] = []
    if isinstance(geojson, dict) and geojson.get("features"):
        for idx, feat in enumerate(geojson["features"]):
            props = feat.get("properties") or {}
            geom = feat.get("geometry") or {}
            gtype = geom.get("type", "")
            raw_coords = geom.get("coordinates") or []
            rings = []
            if gtype == "Polygon" and raw_coords:
                rings.append(raw_coords[0])
            elif gtype == "MultiPolygon":
                for poly in raw_coords:
                    if poly:
                        rings.append(poly[0])
            if rings:
                code = str(props.get("ISO_A3") or props.get("iso_a3") or props.get("code") or f"F{idx}").upper()
                name = str(props.get("name_ar") or props.get("name") or props.get("NAME") or "")
                features.append({"code": code, "name": name, "rings": rings})
        return features

    codes = resolved_codes or ["LBY", "TUN", "EGY", "DZA", "ITA", "MLT", "GRC"]
    for code in codes:
        if code in BUILTIN_GEOJSON:
            entry = BUILTIN_GEOJSON[code]
            features.append({"code": code, "name": entry["name"], "rings": entry["polygons"]})
    return features


def _compute_km_scale(bbox: tuple[float, float, float, float], width: float = 560.0) -> int:
    min_lon, min_lat, max_lon, max_lat = bbox
    mid_lat = (min_lat + max_lat) / 2.0
    lon_span_deg = max(1.0, max_lon - min_lon)
    km_total = lon_span_deg * 111.32 * math.cos(math.radians(mid_lat))
    km_90 = km_total * (90.0 / width)
    for step in (50, 100, 200, 250, 500, 1000, 2000, 5000):
        if km_90 <= step * 1.25:
            return step
    return 2000


def build_geojson_map_svg(scene: dict) -> str:
    """Build a precision Web Mercator broadcast cartography SVG for ANY country/region on Earth."""
    features = _extract_polygons(
        scene.get("geojson"),
        scene.get("countries"),
        geojson_file=scene.get("geojson_file"),
    )
    if not features:
        features = _extract_polygons(None, ["LBY", "TUN", "EGY", "DZA", "ITA", "MLT"])

    raw_hl = scene.get("highlight_countries") or []
    hl_set = {c for c in (resolve_country_code(x) for x in raw_hl) if c}
    if not hl_set and features:
        hl_set = {f["code"] for f in features} if len(features) >= 2 else {features[0]["code"]}

    # Resolve city-name pins automatically via WORLD_CITIES
    raw_pins = scene.get("pins") or []
    pins: list[dict] = []
    for p in raw_pins:
        p_copy = dict(p)
        if ("lat" not in p_copy or "lon" not in p_copy) and p_copy.get("city"):
            coords = resolve_city_coords(str(p_copy["city"]))
            if coords:
                p_copy["lat"], p_copy["lon"] = coords
                if not p_copy.get("label"):
                    p_copy["label"] = str(p_copy["city"])
        pins.append(p_copy)

    # Compute bounding box centered on highlighted countries + pins
    focus_lons: list[float] = []
    focus_lats: list[float] = []
    all_lons: list[float] = []
    all_lats: list[float] = []
    for f in features:
        is_hl = f["code"] in hl_set
        for ring in f["rings"]:
            for pt in ring:
                lon_v, lat_v = float(pt[0]), float(pt[1])
                all_lons.append(lon_v)
                all_lats.append(lat_v)
                if is_hl:
                    focus_lons.append(lon_v)
                    focus_lats.append(lat_v)

    for p in pins:
        if "lon" in p and "lat" in p:
            focus_lons.append(float(p["lon"]))
            focus_lats.append(float(p["lat"]))
            all_lons.append(float(p["lon"]))
            all_lats.append(float(p["lat"]))

    use_lons = focus_lons if focus_lons else all_lons
    use_lats = focus_lats if focus_lats else all_lats
    pad_lon = max(2.2, (max(use_lons) - min(use_lons)) * 0.16)
    pad_lat = max(1.8, (max(use_lats) - min(use_lats)) * 0.18)
    bbox = (min(use_lons) - pad_lon, min(use_lats) - pad_lat, max(use_lons) + pad_lon, max(use_lats) + pad_lat)

    # Lat/lon graticule with degree labels
    graticule: list[str] = []
    span_lon = bbox[2] - bbox[0]
    step_deg = 20 if span_lon > 80 else (10 if span_lon > 35 else (5 if span_lon > 14 else 2))
    lon_start = int(math.floor(bbox[0] / step_deg) * step_deg)
    lon_end = int(math.ceil(bbox[2] / step_deg) * step_deg)
    for glon in range(lon_start, lon_end + 1, step_deg):
        gx, _ = project_mercator(glon, bbox[1], bbox)
        if 12 <= gx <= 548:
            graticule.append(
                f'<line x1="{gx}" y1="0" x2="{gx}" y2="360" stroke="#7FA1BC" stroke-width="0.7" '
                'stroke-dasharray="3 5" opacity="0.42"/>'
                f'<text x="{gx + 3}" y="352" fill="#5A7A94" font-size="9.5" font-weight="700" '
                f'direction="ltr" unicode-bidi="isolate">{abs(glon)}°{"E" if glon >= 0 else "W"}</text>'
            )
    lat_start = int(math.floor(bbox[1] / step_deg) * step_deg)
    lat_end = int(math.ceil(bbox[3] / step_deg) * step_deg)
    for glat in range(lat_start, lat_end + 1, step_deg):
        _, gy = project_mercator(bbox[0], glat, bbox)
        if 14 <= gy <= 340:
            graticule.append(
                f'<line x1="0" y1="{gy}" x2="560" y2="{gy}" stroke="#7FA1BC" stroke-width="0.7" '
                'stroke-dasharray="3 5" opacity="0.42"/>'
                f'<text x="8" y="{gy - 3}" fill="#5A7A94" font-size="9.5" font-weight="700" '
                f'direction="ltr" unicode-bidi="isolate">{abs(glat)}°{"N" if glat >= 0 else "S"}</text>'
            )

    shadow_els: list[str] = []
    land_els: list[str] = []
    label_els: list[str] = []
    country_centroids: list[tuple[str, float, float]] = []
    for f in features:
        is_hl = f["code"] in hl_set
        fill = "url(#edMapHatch)" if is_hl else "#F3EFE4"
        stroke = "var(--accent)" if is_hl else "#5E6B78"
        sw = "2.5" if is_hl else "1.15"
        ring_xs: list[float] = []
        ring_ys: list[float] = []
        for ring in f["rings"]:
            pts = [project_mercator(float(pt[0]), float(pt[1]), bbox) for pt in ring]
            d = "M " + " L ".join(f"{x},{y}" for x, y in pts) + " Z"
            if is_hl:
                shadow_els.append(f'<path d="{d}" transform="translate(3,4)" fill="#0F172A" opacity="0.18"/>')
            land_els.append(
                f'<path class="map-land" data-code="{_attr(f["code"])}" d="{d}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"/>'
            )
            if not ring_xs:
                ring_xs = [p[0] for p in pts]
                ring_ys = [p[1] for p in pts]
        if ring_xs:
            cx = sum(ring_xs) / len(ring_xs)
            cy = sum(ring_ys) / len(ring_ys)
            if is_hl:
                country_centroids.append((f["code"], cx, cy))
        is_multi_route = (not (scene.get("routes") or []) and len(hl_set) >= 2)
        if f["name"] and ring_xs:
            if 25 <= cx <= 535 and 20 <= cy <= 340:
                lbl_color = "#7F1D1D" if is_hl else "#64748B"
                lbl_size = "14" if (is_hl and is_multi_route) else ("15" if is_hl else "11")
                if is_hl and is_multi_route:
                    ly = cy + 20.0 if cy <= 315.0 else cy - 14.0
                    label_els.append(
                        f'<text class="map-country-label" x="{cx:.1f}" y="{ly:.1f}" text-anchor="middle" fill="{lbl_color}" '
                        f'font-size="{lbl_size}" font-weight="900" stroke="#FFFFFF" stroke-width="3.5" '
                        f'stroke-linejoin="round" style="paint-order:stroke" opacity="0.96">{_esc(f["name"])}</text>'
                    )
                else:
                    label_els.append(
                        f'<text class="map-country-label" x="{cx:.1f}" y="{cy:.1f}" text-anchor="middle" fill="{lbl_color}" '
                        f'font-size="{lbl_size}" font-weight="900" opacity="0.72">{_esc(f["name"])}</text>'
                    )

    pin_xy: dict[str, tuple[float, float]] = {}
    pin_els: list[str] = []
    placed_boxes: list[tuple[float, float]] = []
    for idx, pin in enumerate(pins):
        pid = str(pin.get("id") or f"p{idx}")
        if "lon" in pin and "lat" in pin:
            px, py = project_mercator(float(pin["lon"]), float(pin["lat"]), bbox)
        else:
            px, py = float(pin.get("x", 280)), float(pin.get("y", 180))
        pin_xy[pid] = (px, py)
        lbl = _esc(str(pin.get("label") or ""))
        val = _esc(str(pin.get("value") or ""))
        color = _attr(str(pin.get("color") or ("var(--accent)" if idx == 0 else "var(--blue)")))
        delay = round(0.18 + idx * 0.22, 2)
        box_x = max(72.0, min(488.0, px))
        box_y = py - 46 if py > 88 else py + 26
        for prev_x, prev_y in placed_boxes:
            if abs(box_x - prev_x) < 132.0 and abs(box_y - prev_y) < 42.0:
                box_y = py + 28 if box_y < py else py - 50
        placed_boxes.append((box_x, box_y))
        pin_els.append(
            f'<g class="map-pin" data-delay="{delay}">'
            f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{box_x:.1f}" y2="{box_y:.1f}" '
            f'stroke="{color}" stroke-width="1.6" stroke-dasharray="3 3" opacity="0.75"/>'
            f'<circle class="map-ping" cx="{px:.1f}" cy="{py:.1f}" r="12" fill="none" stroke="{color}" stroke-width="2.2" opacity="0.5"/>'
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="6" fill="{color}" stroke="#FFFFFF" stroke-width="2.2"/>'
            f'<g class="map-callout" transform="translate({box_x:.1f},{box_y:.1f})">'
            '<rect x="-66" y="-19" width="132" height="36" rx="9" fill="#0F172A" opacity="0.94" stroke="rgba(255,255,255,0.22)" stroke-width="1.2"/>'
            f'<text x="0" y="-2" text-anchor="middle" fill="#FFFFFF" font-size="12" font-weight="800">{lbl}</text>'
            + (
                f'<text x="0" y="12" text-anchor="middle" fill="#FACC15" font-size="10.2" font-weight="800">{val}</text>'
                if val else ""
            )
            + "</g></g>"
        )

    route_els: list[str] = []
    if not (scene.get("routes") or []) and len(country_centroids) >= 2:
        # Preserve narrative order from scene["countries"] when available
        req_order = [resolve_country_code(c) for c in (scene.get("countries") or [])]
        by_code = {code: (cx, cy) for code, cx, cy in country_centroids}
        ordered_pts = [by_code[c] for c in req_order if c in by_code]
        if len(ordered_pts) < 2:
            ordered_pts = [(cx, cy) for _, cx, cy in country_centroids]
        for k in range(len(ordered_pts) - 1):
            x1, y1 = ordered_pts[k]
            x2, y2 = ordered_pts[k + 1]
            mx, my = (x1 + x2) / 2.0, min(y1, y2) - 28.0
            route_els.append(
                f'<path class="map-route-glow" d="M {x1:.1f},{y1:.1f} Q {mx:.1f},{my:.1f} {x2:.1f},{y2:.1f}" '
                'fill="none" stroke="var(--accent)" stroke-width="6" opacity="0.18" stroke-linecap="round"/>'
                f'<path class="map-route-arc" d="M {x1:.1f},{y1:.1f} Q {mx:.1f},{my:.1f} {x2:.1f},{y2:.1f}" '
                'fill="none" stroke="var(--accent)" stroke-width="2.8" stroke-dasharray="7 5" stroke-linecap="round" marker-end="url(#edRouteArrow)"/>'
            )
        for sx, sy in ordered_pts:
            route_els.append(
                f'<circle class="map-route-stop" cx="{sx:.1f}" cy="{sy:.1f}" r="5.5" '
                'fill="#FACC15" stroke="#0F172A" stroke-width="2"/>'
            )
    for ridx, rt in enumerate(scene.get("routes") or []):
        a = pin_xy.get(str(rt.get("from", "")))
        b = pin_xy.get(str(rt.get("to", "")))
        if not (a and b):
            continue
        x1, y1 = a
        x2, y2 = b
        mx, my = (x1 + x2) / 2.0, min(y1, y2) - 32.0
        est_len = math.hypot(x2 - x1, y2 - y1) * 1.28
        delay = round(0.28 + ridx * 0.25, 2)
        route_els.append(
            f'<path class="map-route-glow" d="M {x1:.1f},{y1:.1f} Q {mx:.1f},{my:.1f} {x2:.1f},{y2:.1f}" '
            'fill="none" stroke="var(--accent)" stroke-width="7" opacity="0.18" stroke-linecap="round"/>'
            f'<path class="map-route" d="M {x1:.1f},{y1:.1f} Q {mx:.1f},{my:.1f} {x2:.1f},{y2:.1f}" '
            'fill="none" stroke="var(--accent)" stroke-width="3.2" stroke-linecap="round" '
            f'stroke-dasharray="{est_len:.1f}" stroke-dashoffset="{est_len:.1f}" '
            f'data-len="{est_len:.1f}" data-delay="{delay}"/>'
            f'<circle class="map-beacon" r="4.8" fill="#FACC15" stroke="#0F172A" stroke-width="1.8" '
            f'data-x1="{x1:.1f}" data-y1="{y1:.1f}" data-mx="{mx:.1f}" data-my="{my:.1f}" '
            f'data-x2="{x2:.1f}" data-y2="{y2:.1f}" data-delay="{delay}" cx="{x1:.1f}" cy="{y1:.1f}" opacity="0"/>'
        )

    cam_path_svg: list[dict] = []
    for stop in (scene.get("camera_path") or []):
        slat, slon = stop.get("lat"), stop.get("lon")
        if (slat is None or slon is None) and stop.get("city"):
            cxy = resolve_city_coords(str(stop["city"]))
            if cxy:
                slat, slon = cxy
        if slon is not None and slat is not None:
            sx, sy = project_mercator(float(slon), float(slat), bbox)
        else:
            sx, sy = float(stop.get("x", 280)), float(stop.get("y", 180))
        cam_path_svg.append({
            "t": round(float(stop.get("t", 0.0)), 3),
            "x": sx,
            "y": sy,
            "z": round(float(stop.get("zoom", 1.25)), 3),
            "lat": round(float(slat if slat is not None else (bbox[1] + bbox[3]) / 2.0), 2),
            "lon": round(float(slon if slon is not None else (bbox[0] + bbox[2]) / 2.0), 2),
        })
    cam_path_attr = _attr(json.dumps(cam_path_svg)) if cam_path_svg else ""
    km_scale = _compute_km_scale(bbox)

    hud_overlay = (
        '<g class="map-hud" pointer-events="none">'
        '<g transform="translate(34,34)">'
        '<circle r="18" fill="rgba(15,23,42,0.82)" stroke="rgba(255,255,255,0.28)" stroke-width="1.2"/>'
        '<polygon points="0,-13 4,0 0,-3 -4,0" fill="#EF4444"/>'
        '<polygon points="0,13 4,0 0,3 -4,0" fill="#E2E8F0"/>'
        '<text x="0" y="-14" text-anchor="middle" fill="#FFFFFF" font-size="8" font-weight="900">N</text>'
        '</g>'
        '<g transform="translate(442,326)">'
        '<rect x="-8" y="-12" width="110" height="26" rx="6" fill="rgba(15,23,42,0.82)"/>'
        '<line x1="2" y1="6" x2="92" y2="6" stroke="#F8FAFC" stroke-width="2.2"/>'
        '<line x1="2" y1="1" x2="2" y2="8" stroke="#F8FAFC" stroke-width="2"/>'
        '<line x1="92" y1="1" x2="92" y2="8" stroke="#F8FAFC" stroke-width="2"/>'
        f'<text x="47" y="1" text-anchor="middle" fill="#FACC15" font-size="10" font-weight="800" direction="ltr" unicode-bidi="isolate">{km_scale} km</text>'
        '</g>'
        '<g transform="translate(420,16)">'
        '<rect x="0" y="0" width="126" height="24" rx="6" fill="rgba(15,23,42,0.82)" stroke="rgba(255,255,255,0.2)" stroke-width="1"/>'
        '<text class="map-coord-hud" x="63" y="15.5" text-anchor="middle" fill="#38BDF8" font-size="10.5" font-weight="800" font-family="monospace" direction="ltr" unicode-bidi="isolate">'
        f'{abs((bbox[1]+bbox[3])/2):.2f}°{"N" if (bbox[1]+bbox[3])>=0 else "S"} {abs((bbox[0]+bbox[2])/2):.2f}°{"E" if (bbox[0]+bbox[2])>=0 else "W"}</text>'
        '</g></g>'
    )

    return (
        f'<svg class="ed-map-svg ed-geojson-map" viewBox="0 0 560 360" '
        f'data-fx="280" data-fy="180" data-fzoom="1.20" data-cam-path="{cam_path_attr}">'
        '<defs>'
        '<radialGradient id="edSeaGrad" cx="50%" cy="42%" r="70%">'
        '<stop offset="0%" stop-color="#D7E7F3"/>'
        '<stop offset="100%" stop-color="#B6CFE2"/>'
        '</radialGradient>'
        '<pattern id="edMapHatch" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        '<rect width="10" height="10" fill="#FDE68A" fill-opacity="0.42"/>'
        '<line x1="0" y1="0" x2="0" y2="10" stroke="#D62828" stroke-width="1.6" stroke-opacity="0.28"/>'
        '</pattern>'
        '<marker id="edRouteArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">'
        '<path d="M 1 1 L 9 5 L 1 9 z" fill="var(--accent)"/>'
        '</marker>'
        '</defs>'
        '<rect x="0" y="0" width="560" height="360" rx="16" fill="url(#edSeaGrad)"/>'
        + '<g class="map-cam">'
        + "".join(graticule)
        + "".join(shadow_els)
        + "".join(land_els)
        + "".join(route_els)
        + "".join(label_els)
        + "".join(pin_els)
        + "</g>"
        + hud_overlay
        + "</svg>"
    )
