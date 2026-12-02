"""Smart Arabic Script-to-Spec Director for AgentCut (v3.4.5).

Deterministically converts raw Arabic or mixed Arabic/English scripts into a
rich, varied `spec.json` ready for the browser render engine:
- Splits paragraphs or sentences into logical scenes.
- Infers optimal scene types (`intro`, `question`, `statistic`, `comparison`,
  `process`, `layers`, `cycle`, `callout`, `conclusion`) with anti-repetition
  variety guards so consecutive scenes never repeat the same template.
- Matches Arabic & English domain keywords to the 104-icon library (`icons.py`)
  and 6 composite SVG illustrations.
- Extracts numbers/percentages for `badge` and `statistic` cards, and tags
  keywords for kinetic caption highlighting.
"""
from __future__ import annotations

import re
from typing import Any

from .brand_kits import apply_brand_kit

_PARA_SPLIT = re.compile(r"\n\s*\n+")

def detect_language(text: str, language: str = "auto") -> str:
    """Detect script language ('ar' or 'en') unless explicitly overridden."""
    req = str(language or "auto").strip().lower()
    if req in ("ar", "en"):
        return req
    return "ar" if any("\u0600" <= ch <= "\u06ff" for ch in str(text or "")) else "en"


_YEAR_RE = re.compile(r"(?<!\d)(1[89]\d{2}|20\d{2})(?!\d)")
_COUNTRY_KEYWORDS: list[tuple[tuple[str, ...], str, str]] = [
    (("ليبيا", "طرابلس", "بنغازي", "Libya"), "LBY", "ليبيا"),
    (("مصر", "القاهرة", "الإسكندرية", "Egypt"), "EGY", "مصر"),
    (("تونس", "Tunisia"), "TUN", "تونس"),
    (("الجزائر", "Algeria"), "DZA", "الجزائر"),
    (("المغرب", "الرباط", "الدار البيضاء", "Morocco"), "MAR", "المغرب"),
    (("السعودية", "الرياض", "جدة", "Saudi"), "SAU", "السعودية"),
    (("الإمارات", "دبي", "أبوظبي", "UAE"), "ARE", "الإمارات"),
    (("قطر", "الدوحة", "Qatar"), "QAT", "قطر"),
    (("الكويت", "Kuwait"), "KWT", "الكويت"),
    (("عمان", "مسقط", "Oman"), "OMN", "عُمان"),
    (("اليمن", "صنعاء", "Yemen"), "YEM", "اليمن"),
    (("العراق", "بغداد", "Iraq"), "IRQ", "العراق"),
    (("سوريا", "دمشق", "Syria"), "SYR", "سوريا"),
    (("الأردن", "عمّان", "Jordan"), "JOR", "الأردن"),
    (("لبنان", "بيروت", "Lebanon"), "LBN", "لبنان"),
    (("فلسطين", "القدس", "غزة", "Palestine"), "PSE", "فلسطين"),
    (("السودان", "الخرطوم", "Sudan"), "SDN", "السودان"),
    (("تركيا", "إسطنبول", "أنقرة", "Turkey"), "TUR", "تركيا"),
    (("إيطاليا", "روما", "Italy"), "ITA", "إيطاليا"),
    (("فرنسا", "باريس", "France"), "FRA", "فرنسا"),
    (("ألمانيا", "برلين", "Germany"), "DEU", "ألمانيا"),
    (("إسبانيا", "مدريد", "Spain"), "ESP", "إسبانيا"),
    (("اليونان", "أثينا", "Greece"), "GRC", "اليونان"),
    (("بريطانيا", "لندن", "المملكة المتحدة", "UK", "Britain"), "GBR", "بريطانيا"),
    (("أمريكا", "الولايات المتحدة", "واشنطن", "نيويورك", "USA"), "USA", "الولايات المتحدة"),
    (("اليابان", "طوكيو", "Japan"), "JPN", "اليابان"),
    (("الصين", "بكين", "شنغهاي", "China"), "CHN", "الصين"),
    (("الهند", "نيودلهي", "India"), "IND", "الهند"),
    (("روسيا", "موسكو", "Russia"), "RUS", "روسيا"),
    (("البرازيل", "Brazil"), "BRA", "البرازيل"),
    (("كندا", "Canada"), "CAN", "كندا"),
    (("أستراليا", "Australia"), "AUS", "أستراليا"),
    (("إيران", "طهران", "Iran"), "IRN", "إيران"),
    (("مالطا", "Malta"), "MLT", "مالطا"),
]
_DIST_WORDS = ("تتوزع", "توزع", "تشكّل", "تشكل", "حصة", "نصيب", "تنقسم", "تتقاسم")
_BA_MARKERS = ("سابقاً", "سابقا", "قديماً", "قديما", "قبل ", "مقارنة ب")



def _extract_timeline_items(seg: str, years: list[str]) -> list[dict[str, str]]:
    """Extract real event text paired with each calendar year (even without commas)."""
    text = str(seg or "").strip()
    if len(years) >= 2:
        # Try splitting on punctuation or Arabic transition conjunctions before a second year/verb
        split_re = re.compile(
            r"[،؛.,]+|\s+ثم\s+|\s+و(?=في\s|بحلول\s|مع\s|منذ\s|حتى\s|توسع|ارتفع|وصل|بلغ|انطلق|أصبح|صار|تحول|بدأ|قفز|تجاوز|انتقل|ارتبط|تضاعف)|\s+(?:and\s+by|and\s+in|before|then|while)\s+",
            re.IGNORECASE,
        )
        parts = [p.strip(" ،؛.") for p in split_re.split(text) if p.strip(" ،؛.")]
        if len(parts) < 2:
            # Direct slice around year positions so each year gets its own clause
            matches = list(_YEAR_RE.finditer(text))
            if len(matches) >= 2:
                m0, m1 = matches[0], matches[1]
                p1 = text[:m0.end()].strip(" ،؛.")
                p2 = text[m0.end():].strip(" ،؛.و")
                parts = [p for p in (p1, p2) if p]
        items: list[dict[str, str]] = []
        for j, p in enumerate(parts[:3]):
            ym = _YEAR_RE.search(p)
            tag = ym.group(1) if ym else (years[j] if j < len(years) else f"0{j + 1}")
            # Clean leading redundant "في عام YYYY" / "بحلول عام YYYY" while keeping real event words
            cleaned = re.sub(r"(?:(?:في|بحلول|منذ|حتى)?\s*عام\s+|\b(?:in|by|since|from)\s+)?" + re.escape(tag) + r"\b", "", p, flags=re.IGNORECASE)
            cleaned = re.sub(r"\s+", " ", cleaned).strip(" ،؛.:-و")
            final_txt = cleaned if len(cleaned.split()) >= 2 else p
            items.append({"tag": tag, "text": final_txt})
        if len(items) >= 2:
            return items
    parts = [c.strip() for c in re.split(r"[،؛.]|ثم|وحتى|إلى عام|وفي عام", text) if c.strip()]
    if len(parts) < 2:
        return []
    return [{"tag": years[j] if j < len(years) else f"0{j + 1}", "text": p} for j, p in enumerate(parts[:3])]


def _detect_countries(text: str) -> list[tuple[str, str]]:
    from .geo_maps import BUILTIN_GEOJSON
    found: list[tuple[int, str, str]] = []
    seen: set[str] = set()
    clean_text = _AR_DIACRITICS_RE.sub("", str(text or ""))
    for kws, code, label_ar in _COUNTRY_KEYWORDS:
        if code not in BUILTIN_GEOJSON or code in seen:
            continue
        best_pos: int | None = None
        for k in kws:
            if k.isascii():
                m = re.search(r"\b" + re.escape(k) + r"\b", clean_text, re.IGNORECASE)
            else:
                m = re.search(
                    r"(?<![\u0621-\u064a])(?:[وفبلك])?" + re.escape(k) + r"(?![\u0621-\u064a])",
                    clean_text,
                )
            if m and (best_pos is None or m.start() < best_pos):
                best_pos = m.start()
        if best_pos is not None:
            seen.add(code)
            found.append((best_pos, code, label_ar))
    found.sort(key=lambda item: item[0])
    return [(code, label_ar) for _, code, label_ar in found]

_SENT_SPLIT = re.compile(r"(?<=[.?؟!])\s+")
_NUM_EXTRACT = re.compile(r"([×x]?\s*[0-9\u0660-\u0669]+(?:\.[0-9\u0660-\u0669]+)?\s*[%٪°]?)")

# Arabic/English keyword -> icon mapping across our 104-icon catalog
_KEYWORD_ICONS: list[tuple[tuple[str, ...], str]] = [
    (("قطار", "قطارات", "سكة", "سكك", "شينكانسن", "train", "trains", "railway", "rail", "locomotive", "subway", "metro"), "train"),
    (("جسر", "جسور", "كوبري", "كباري", "bridge", "bridges", "viaduct", "overpass"), "bridge"),
    (("سماعة", "سماعات", "أذن", "صوتيات", "ضوضاء", "مكالمة", "مكالمات", "الصوت البشري", "headphones", "headset", "headsets", "earbuds", "audio", "acoustic", "sound"), "headphones"),
    (("طائرة", "طائرات", "طيران", "مقصورة", "plane", "planes", "airplane", "aircraft", "aviation", "jet", "wings", "cabin"), "plane"),
    (("قهوة", "كافيين", "إسبريسو", "شاهي", "شاي", "coffee", "caffeine", "espresso", "tea"), "coffee"),
    (("نوم", "نعاس", "أرق", "sleep", "insomnia", "dream", "nap"), "sleep_zzz"),
    (("واي فاي", "الواي فاي", "جهاز التوجيه", "راوتر", "router", "wifi", "wi-fi"), "wifi"),
    (("قارب", "قوارب", "ميناء", "سفينة", "سفن", "مرساة", "anchor", "harbor", "port", "boat", "ship"), "anchor"),
    (("سفر", "رحلة فضائية", "رحلة جوية", "رحلة إلى القمر", "صاروخ", "فضاء", "فضائية", "مسبار", "المريخ", "المدار", "مركبة", "rocket", "space", "flight", "launch", "spacecraft", "orbit"), "rocket"),
    (("قمر صناعي", "أقمار صناعية", "الأقمار الصناعية", "صناعية", "اتصالات", "satellite", "satellites", "telescope", "signal"), "satellite"),
    (("محيط", "بحر", "بحرية", "أمواج", "موج", "المد والجزر", "تيارات بحرية", "سفين", "شراع", "عباب", "غواصات", "كابلات", "كابل", "ocean", "sea", "wave", "marine", "submarine"), "wave"),
    (("خافتة", "خافت", "مظلمة", "ظلام", "مساء", "منتصف الليل", "قمر", "والليل", "الليل", "سكون", "moon", "dim", "darkness", "midnight"), "moon"),
    (("معدة", "المعدة", "هضم", "الهضم", "غذاء", "stomach", "digestion", "gut"), "stomach"),
    (("شمسية", "شمسي", "الشمس", "شمس", "مشمسة", "صبح", "صباح", "فجر", "غروب", "ضوء", "إضاءة", "سطوع", "solar", "sun", "sunlight", "light", "morning", "dawn", "sunset"), "sun"),
    (("صحراء", "رمال", "حار", "بوصلة", "البوصلة", "ملاحة", "الملاحة", "compass", "navigation"), "compass"),
    (("بطارية", "كهرباء", "شحن", "battery", "electric", "power", "charge"), "battery"),
    (("ميكروسكوب", "مختبر", "تجربة علمية", "تجربة مخبرية", "تجارب علمية", "كيمياء", "كيميائية", "كيميائي", "تفاعل", "تفاعلات", "علم", "science", "lab", "microscope", "experiment", "chemistry", "chemical"), "microscope"),
    (("مطر", "أمطار", "سحاب", "مناخ", "طقس", "rain", "rainfall"), "rain"),
    (("رياح", "ريح", "عاصفة", "ضباب", "ضغط", "جو", "storm", "wind", "fog"), "wind"),
    (("العالم", "دولة", "كوكب", "خريطة", "أرض", "جزيرة", "أوروبا", "آسيا", "أفريقيا", "قارة", "world", "earth", "planet", "global"), "globe"),
    (("ماء", "مياه", "جفاف", "رطوبة", "شرب", "كوب", "قطرة", "water", "humidity", "moisture", "drop"), "droplet"),
    (("حرارة", "البرد", "بارد", "باردة", "برودة", "شتاء", "درجة", "37", "سخونة", "تبريد", "صيف", "أسطح المباني", "سطح ساخن", "heat", "temperature", "cold", "winter", "thermal", "cooling", "summer", "roof", "rooftop", "roofs", "radiative"), "thermometer"),
    (("ثلج", "صقيع", "متجمد"), "snowflake"),
    (("شعلة", "نار", "حريق", "حرق", "بركان", "براكين", "صهارة", "حمم", "تنصهر", "طاقة", "وقود", "flame", "fire", "volcano", "magma", "lava"), "flame"),
    (("دماغ", "مخ", "عقل", "تفكير", "تحت المهاد", "ذاكرة", "ذكرى", "ذكريات", "brain", "memory", "mind", "neural"), "brain"),
    (("عصب", "إشارة", "نبضة", "مستقبلات"), "neuron"),
    (("قلب", "نبض", "ضخ", "heart", "pulse", "beat"), "heart"),
    (("دم", "أوعية", "شرايين", "وريد"), "vessel"),
    (("عضلات", "عضلة", "ارتجاف", "تمارين", "muscle", "muscles"), "muscle"),
    (("رئة", "تنفس", "أكسجين", "هواء"), "lungs"),
    (("خلية", "خلايا", "بيولوجيا"), "cell"),
    (("دواء", "علاج", "كبسولة", "حبوب"), "pill"),
    (("فيروس", "عدوى", "مناعة"), "virus"),
    (("حماية", "تحمي", "يحمي", "دفاع", "إنذار", "أمان", "سلامة", "السلامة", "اختراق", "الاختراق", "concrete", "bridge", "mortar", "material", "structure", "infrastructure", "shield", "protect", "safety"), "shield"),
    (("كود", "برمجة", "مبرمج", "دالة", "سكريبت", "code", "coding"), "code"),
    (("طرفية", "أمر", "تشغيل", "CLI"), "terminal"),
    (("معالج", "حاسوب", "عتاد", "CPU"), "cpu"),
    (("هاتف", "الهاتف", "جوال", "موبايل", "محمول", "الهاتف الذكي", "لمس", "شاشات", "شاشة", "smartphone", "phone", "mobile"), "smartphone"),
    (("ذكاء اصطناعي", "روبوت", "نموذج ذكي", "نموذج لغوي", "وكيل ذكي", "AI", "robot", "robots"), "robot"),
    (("بيانات", "قاعدة بيانات", "قواعد بيانات", "تخزين", "قرص", "رقمي", "ملف", "ملفات", "database", "storage", "disk"), "database"),
    (("سحابية", "سحابة", "احتياطية", "نسخ", "cloud", "backup"), "cloud"),
    (("خادم", "سيرفر", "تحديث", "ترس", "نظام", "server", "update", "firmware"), "gear"),
    (("شبكة", "إنترنت", "اتصال"), "network"),
    (("مال", "سعر", "تكلفة", "دولار", "ميزانية"), "coin"),
    (("بنك", "استثمار", "اقتصاد"), "bank"),
    (("نبات", "نباتات", "نعناع", "جذور", "أصيص", "تربة", "سماد", "شجرة", "أشجار", "ورقة", "أوراق", "طحالب", "غابة", "زرع", "يزرع", "زراعة", "plant", "tree", "leaf", "leaves", "forest", "mint"), "leaf"),
    (("نمو", "زيادة", "ارتفاع", "صعود"), "trend_up"),
    (("هبوط", "انخفاض", "خسارة"), "trend_down"),
    (("نسبة", "مئوية", "%", "٪"), "percent"),
    (("وقت", "ساعة", "ساعات", "كل دقيقة", "خلال دقيقة", "بعد دقيقة", "في دقيقة", "نصف دقيقة", "ربع دقيقة", "دقيقة واحدة", "دقائق", "ثانية", "ثوان", "ثواني", "زمن", "clock", "time", "hour", "hours", "minute", "minutes", "century", "decade"), "clock"),
    (("أيام", "الأيام", "غد", "غده", "انتظار", "صبر", "الصبر", "قرون", "أجيال", "الأجيال", "آلاف السنين", "ملايين السنين", "hourglass", "patience", "centuries", "generations"), "hourglass"),
    (("تجيب", "تتكلم", "حوار", "نقاش", "النقاش", "كلمات", "الكلمات", "محادثة", "الحديث", "صوت", "صوتاً", "رسالة نصية", "رسائل", "تواصل", "chat", "dialogue", "conversation", "voice"), "chat_bubble"),
    (("خزائن", "خزانة", "مجلد", "مجلدات", "رفوف", "مكتبة", "مكتبات", "كتاب", "كتب", "أصل كلمة", "الكلمة", "لغة", "معجم", "قاموس", "لفظ", "اللفظ", "ترجمة", "ترجم", "book", "books", "library", "cabinet", "folder", "folders", "shelves"), "book"),
    (("بردي", "لفائف", "رقوق", "مخطوطة", "مخطوطات", "أرشيف", "ورقي", "سجلات", "سجل", "عقد", "تاريخ", "وثيقة", "العصور الوسطى", "العصور", "اللاتينية", "حضارة", "papyrus", "scroll", "archive", "paper", "ledger"), "scroll"),
    (("مدينة", "طرابلس", "زقاق", "أزقة", "شارع", "شوارع", "طرق", "أحياء", "سوق", "السوق", "city", "street", "streets", "road", "roads", "alley", "town", "bazaar", "market"), "map_pin"),
    (("عقل النعناع", "شجرة", "أشجار", "غرس", "اغرس", "بذور", "تتفرع", "tree", "trees", "sprout"), "tree"),
    (("طاسة", "رغوة", "لوز", "محمص", "هدوء", "ود", "عطرة", "دافئ", "sparkle", "warm"), "sparkles"),
    (("جيران", "يجتمع", "الناس", "أصدقاء", "طاولة", "قعدة", "اجتماع", "اللقاء", "لقاء", "الشركات", "فريق", "تعاون", "neighbors", "people", "community", "team", "collaboration"), "handshake"),
    (("عين", "العين", "بصريات", "تبصر", "رؤية", "ملاحظة", "eye", "vision", "optics"), "eye"),
    (("كاميرا", "الكاميرا", "قمرة مظلمة", "القمرة المظلمة", "عدسة", "تصوير", "صورة", "فوتوغرافية", "لقطة", "photo", "photograph", "camera", "lens"), "camera"),
    (("طبقات", "طبقة", "غرف ", "أدوار", "مراحل", "layers", "layer", "stack", "stacked"), "layers"),
    (("مصباح", "منارة", "فانوس", "فكرة", "اكتشاف", "lighthouse", "lamp"), "bulb"),
    (("سرعة", "صاروخ", "انطلاق"), "rocket"),
    (("هدف", "دقة", "معيار", "تركيز", "تركيزك", "أولويات", "focus", "target", "priority"), "target"),
    (("تضاعف", "إنجاز", "إنجازك", "منحنى", "نمو", "chart", "growth", "trend"), "chart"),
    (("مقارنة", "ميزان", "توازن", "مقابل", "وحدات القياس", "القياس", "قياس", "احكم", "قرار", "خيار", "قيمة", "قيمته"), "scale"),
    (("تحذير", "خطر", "مشكلة", "خطأ"), "warning"),
    (("نجاح", "خلاصة", "نتيجة", "حل"), "check"),
]

_FALLBACK_ICONS = (
    "bulb", "sparkles", "compass", "target", "star",
    "rocket", "shield", "cpu", "chart", "hourglass",
)


_NEGATED_GROWTH_RE = re.compile(r"(?:لا|لم|لن|دون|توقف)\s+(?:تنمو|ينمو|نمو|ترتفع|يرتفع|يزداد|تزداد)")
_PLANT_CONTEXT_RE = re.compile(r"(?:نعناع|نبات|أصيص|تربة|جذور|اغرس|غرس|زراعة|زرع|أوراق|سماد|بذور)")
_EXPLICIT_BRAIN_RE = re.compile(r"(?:دماغ|مخ|العقل|تفكير|تحت المهاد|brain|memory|mind|neural)", re.IGNORECASE)
_DIM_LIGHT_RE = re.compile(r"(?:خافتة|خافت|مظلمة|ظلام|معتم|مساء|منتصف الليل|dim|darkness)", re.IGNORECASE)
_EXPLICIT_SUN_RE = re.compile(r"(?:شمس|مشمس|شمسي|صباح|فجر|sun|solar|morning|dawn)", re.IGNORECASE)
_AR_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670]")
_COUPLET_SEP_RE = re.compile(r"\s+(?:—|–|\.\.\.|\|)\s+")
_SPEAKER_LINE_RE = re.compile(r"^([^\s:،؛.؟!]{2,20}(?:\s+[^\s:،؛.؟!]{2,15})?\s*:\s*)(.+)$")


_PRIORITY_CUSTOM_ICONS = {"train", "bridge", "plane", "headphones", "coffee", "sleep_zzz", "book", "camera", "eye", "clock", "smartphone", "compass"}


def _first_keyword_pos(text: str, keywords: tuple[str, ...]) -> int | None:
    """Return the earliest character index in text matching any keyword, or None."""
    low = _AR_DIACRITICS_RE.sub("", text).lower()
    best: int | None = None
    for k in keywords:
        pos: int | None = None
        if k.isascii() and k.isalnum():
            m = re.search(r"\b" + re.escape(k) + r"\b", text, re.IGNORECASE)
            if m:
                pos = m.start()
        else:
            k_low = k.lower()
            if (len(k_low) <= 3 or k_low == "قطار") and any("\u0621" <= ch <= "\u064a" for ch in k_low):
                m = re.search(
                    r"(?<![\u0621-\u064a])(?:[وفبلك]?ال|[وفبلك])?" + re.escape(k_low) + r"(?:[كها]|ها|هم|نا)?(?![\u0621-\u064a])",
                    low,
                )
                if m:
                    pos = m.start()
            else:
                idx = low.find(k_low)
                if idx != -1:
                    pos = idx
        if pos is not None and (best is None or pos < best):
            best = pos
    return best


def _pick_icon(text: str, index: int, used: set[str]) -> str:
    # Strip leading dialogue speaker label (e.g. "المعلم: ...") so speaker names don't hijack icon matching
    _spk = _SPEAKER_LINE_RE.match(str(text or "").strip())
    if _spk:
        text = _spk.group(2).strip()
    # Pass 1: subject-priority matching — prefer keywords appearing earlier in the sentence
    # (the subject/topic) over tail destination nouns (e.g. 'roof/heat' over 'into deep space'),
    # while preserving a modest bonus for dedicated custom SVG icons (train/bridge/plane/headphones).
    best_cand: tuple[int, int, str] | None = None
    for row_idx, (keywords, icon_name) in enumerate(_KEYWORD_ICONS):
        if icon_name in used:
            continue
        if icon_name == "trend_up" and _NEGATED_GROWTH_RE.search(text):
            continue
        if icon_name == "brain" and _PLANT_CONTEXT_RE.search(text) and not _EXPLICIT_BRAIN_RE.search(text):
            continue
        if icon_name == "sun" and _DIM_LIGHT_RE.search(_AR_DIACRITICS_RE.sub("", text)) and not _EXPLICIT_SUN_RE.search(_AR_DIACRITICS_RE.sub("", text)):
            continue
        pos = _first_keyword_pos(text, keywords)
        if pos is None:
            continue
        score = max(0, pos - 40) if icon_name in _PRIORITY_CUSTOM_ICONS else pos
        cand = (score, row_idx, icon_name)
        if best_cand is None or cand < best_cand:
            best_cand = cand
    if best_cand is not None:
        chosen_icon = best_cand[2]
        used.add(chosen_icon)
        return chosen_icon
    # Pass 2: fallback to an unused curated icon so two scenes never repeat the same icon
    for cand in _FALLBACK_ICONS:
        if cand not in used:
            used.add(cand)
            return cand
    chosen = _FALLBACK_ICONS[index % len(_FALLBACK_ICONS)]
    used.add(chosen)
    return chosen


def _extract_keywords(text: str, max_kw: int = 3) -> list[str]:
    words = [w.strip(".,،؛:!؟\"'()[]«»") for w in text.split()]
    kws: list[str] = []
    # Prioritize numeric tokens and key domain nouns
    for w in words:
        if not w:
            continue
        if any(ch.isdigit() for ch in w) or any(ch in w for ch in "%٪°×"):
            if w not in kws:
                kws.append(w)
    for w in words:
        if len(kws) >= max_kw:
            break
        if len(w) >= 5 and w not in kws:
            kws.append(w)
    return kws[:max_kw]


_DANGLING_PREPS = {
    "إلى", "في", "من", "عن", "على", "مع", "بين", "حتى", "رغم",
    "و", "أو", "ثم", "أن", "إن", "بأن", "لأن", "ما", "لا", "لم", "لن",
    "بدل", "دون", "بدون", "غير", "نحو", "قرب", "فوق", "تحت", "وسط",
    "حول", "ضد", "عند", "بعد", "قبل", "خلال", "عبر", "أمام", "خلف",
    "بسبب", "لأجل", "بحلول",
    "to", "in", "of", "for", "with", "on", "at", "by", "from", "and", "or",
    "the", "a", "an", "as", "into", "over", "under", "between", "without", "instead",
}


_ORDINAL_WORDS_RE = re.compile(
    r"^(?:أولاً|أولا|ثانياً|ثانيا|ثالثاً|ثالثا|رابعاً|رابعا|خامساً|خامسا|"
    r"سادساً|سادسا|سابعاً|سابعا|ثامناً|ثامنا|تاسعاً|تاسعا|عاشراً|عاشرا|أخيراً|أخيرا|"
    r"first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|finally|lastly)$",
    re.IGNORECASE,
)
_ORDINAL_LEAD_RE = re.compile(
    r"^((?:أولاً|أولا|ثانياً|ثانيا|ثالثاً|ثالثا|رابعاً|رابعا|خامساً|خامسا|"
    r"سادساً|سادسا|سابعاً|سابعا|ثامناً|ثامنا|تاسعاً|تاسعا|عاشراً|عاشرا|أخيراً|أخيرا|"
    r"First|Second|Third|Fourth|Fifth|Sixth|Seventh|Eighth|Ninth|Tenth|Finally|Lastly)"
    r"\s*[،,:—–-]\s*)(.+)$",
    re.IGNORECASE,
)


def _is_bare_ordinal(text: str) -> bool:
    cleaned = str(text or "").strip(" .،؛:,!؟?-—–")
    return bool(cleaned and _ORDINAL_WORDS_RE.match(cleaned))


def _short_title(text: str, max_words: int = 9) -> str:
    """Return a complete, non-truncated title without dangling prepositions or orphan ordinals."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    ord_prefix = ""
    ord_m = _ORDINAL_LEAD_RE.match(raw)
    body_raw = raw
    if ord_m:
        ord_prefix = ord_m.group(1).strip()
        body_raw = ord_m.group(2).strip()
    else:
        spk_m = _SPEAKER_LINE_RE.match(raw)
        if spk_m:
            ord_prefix = spk_m.group(1).strip()
            body_raw = spk_m.group(2).strip()
            # Also fold 1-word dialogue acknowledgments ("نعم، ...", "لا، ...", "Yes, ...") into the prefix
            ack_m = re.match(r"^((?:نعم|لا|أجل|بلى|طبعاً|طبعا|حسناً|حسنا|بالطبع|yes|no|sure|well)\s*[،,]\s*)(.+)$", body_raw, re.IGNORECASE)
            if ack_m:
                ord_prefix = f"{ord_prefix} {ack_m.group(1).strip()}".strip()
                body_raw = ack_m.group(2).strip()
    has_arabic = bool(re.search(r"[\u0600-\u06FF]", raw))
    if _COUPLET_SEP_RE.search(body_raw) and not re.search(r"[.؟!]", body_raw) and len(body_raw.split()) <= 18 and len(body_raw) <= 118:
        first_clause = body_raw
    elif has_arabic and max_words >= 12:
        full_cand = (f"{ord_prefix} {body_raw}".strip() if ord_prefix else body_raw).rstrip(".،؛:")
        if len(full_cand.split()) <= 22 and len(full_cand) <= 140:
            first_clause = body_raw.rstrip(".،؛:")
        else:
            m = re.match(r"^(.+?)(?:([؟?!])|[.،؛:—–]|\s+-\s+|$)", body_raw)
            first_clause = (m.group(1).strip() + (m.group(2) or "")) if m else body_raw
    else:
        m = re.match(r"^(.+?)(?:([؟?!])|[.،؛:—–]|\s+-\s+|$)", body_raw)
        first_clause = (m.group(1).strip() + (m.group(2) or "")) if m else body_raw
    if ord_prefix:
        first_clause = f"{ord_prefix} {first_clause}".strip()
    is_english = bool(re.search(r"[A-Za-z]", first_clause)) and not bool(re.search(r"[\u0600-\u06FF]", first_clause))

    if is_english and max_words >= 9:
        # 1. Stop cleanly before a coordinating second clause (", and ...", ", while ...", ", but ...")
        #    so timeline/compound sentences never leave dangling tails like ", and in 2014".
        conj_m = re.search(r",\s+(?:and|while|but|then|yet|so)\b", first_clause, flags=re.IGNORECASE)
        if conj_m and len(first_clause[:conj_m.start()].split()) >= 4:
            first_clause = first_clause[:conj_m.start()].strip()
        # 2. If an English bars sentence contains "from X% ... to Y%", trim before "from X%"
        #    so the headline stays crisp while the bar chart displays the percentages.
        bars_m = re.search(r"\s+from\s+\d+(?:\.\d+)?%", first_clause, flags=re.IGNORECASE)
        if bars_m and len(first_clause[:bars_m.start()].split()) >= 4:
            first_clause = first_clause[:bars_m.start()].strip().rstrip(",")

    tokens = first_clause.split()
    # Keep a complete sentence within max_words (+1 slack for standard 9-word Arabic,
    # up to 16 words / 105 chars for English or explicit wide-margin intro/conclusion calls).
    if len(tokens) <= max_words or (max_words >= 9 and len(tokens) == max_words + 1):
        return first_clause
    if (is_english or max_words >= 12) and len(tokens) <= 22 and len(first_clause) <= 140:
        return first_clause

    cut = list(tokens[:max_words])
    # If cut ends on a dangling preposition (e.g. "إلى"), pull 1 completing token if it's short/numeric
    if cut and cut[-1].strip("،؛:.,").lower() in _DANGLING_PREPS and len(tokens) > max_words:
        nxt = tokens[max_words]
        if any(ch.isdigit() for ch in nxt) or "%" in nxt or "٪" in nxt:
            cut.append(nxt)
        else:
            while len(cut) > 3 and cut[-1].strip("،؛:.,").lower() in _DANGLING_PREPS:
                cut.pop()
    # Prevent ending a truncated Arabic title mid-predicate on a bare dangling verb (e.g. "يغيّر", "تُضعف")
    if not is_english:
        _ar_diac = re.compile(r"[\u064B-\u065F\u0670]")
        _ar_dangling_verb = re.compile(
            r"^(?:[ويتنأ]|س[يتنأ])(?:غير|ضعف|محو|حجب|ترك|سبب|بطئ|ستنزف|جعل|حمل|ظهر|فتح|جمع|حفظ|حمي|رفع|خفض|منع|حول|قد[م]|وفر)$"
        )
        while len(cut) > 4:
            tail_clean = _ar_diac.sub("", cut[-1].strip("،؛:.,"))
            if tail_clean in _DANGLING_PREPS or _ar_dangling_verb.match(tail_clean):
                cut.pop()
            else:
                break
    return " ".join(cut).rstrip("،؛:,")


def _secondary_body(text: str, title: str) -> str:
    """Return a distinct secondary clause for card body (never duplicating the title or bare ordinals)."""
    clauses = [
        c.strip(" .،؛:—–-")
        for c in re.split(r"[،؛.]", str(text or "").strip())
        if c.strip(" .،؛:—–-") and not _is_bare_ordinal(c)
    ]
    t_clean = title.strip(" .؟!،؛:—–-")
    ord_m = _ORDINAL_LEAD_RE.match(t_clean)
    t_body = ord_m.group(2).strip(" .؟!،؛:—–-") if ord_m else t_clean
    raw_norm = str(text or "").strip(" .؟!،؛:—–-")
    if raw_norm and (raw_norm == t_clean or raw_norm in t_clean):
        return ""
    for cl in clauses:
        if (
            cl != t_clean
            and cl != t_body
            and cl not in t_clean
            and cl not in t_body
            and not t_clean.startswith(cl)
            and not t_body.startswith(cl)
            and not cl.startswith(t_body)
        ):
            return _short_title(cl, 8)
    return ""


def _split_script_segments(script_text: str, max_scenes: int = 12) -> list[str]:
    cleaned = str(script_text or "").strip()
    if not cleaned:
        return ["مقدمة سريعة عن الموضوع."]
    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    if len(lines) >= 2 and (
        sum(1 for ln in lines if _COUPLET_SEP_RE.search(ln)) >= max(2, (len(lines) + 1) // 2)
        or sum(1 for ln in lines if _SPEAKER_LINE_RE.match(ln)) >= max(2, (len(lines) + 1) // 2)
    ):
        return lines[:max_scenes]
    if 3 <= len(lines) <= max_scenes and all(5 <= len(ln.split()) <= 24 for ln in lines):
        return lines[:max_scenes]
    paras = [p.strip() for p in _PARA_SPLIT.split(cleaned) if p.strip()]
    if len(paras) >= 3:
        return paras[:max_scenes]
    sents = [s.strip() for s in _SENT_SPLIT.split(cleaned) if s.strip()]
    # Expand long sentences (>11 words) on Arabic comma/semicolon so short scripts get 3-4 brisk scenes
    expanded: list[str] = []
    for s in (sents or [cleaned]):
        s_low = s.lower()
        is_ba_pair = (
            (("سابقاً" in s or "سابقا" in s or "قديماً" in s or "قديما" in s) and ("اليوم" in s or "الآن" in s or "حالياً" in s))
            or ("before " in s_low and "after " in s_low)
        )
        if not is_ba_pair and len(s.split()) > 11 and any(sep in s for sep in ("،", "؛")):
            raw_clauses = [c.strip() for c in re.split(r"[،؛]+", s) if c.strip()]
            clauses: list[str] = []
            idx_c = 0
            while idx_c < len(raw_clauses):
                cl_cur = raw_clauses[idx_c]
                if _is_bare_ordinal(cl_cur) and idx_c + 1 < len(raw_clauses):
                    clauses.append(f"{cl_cur}، {raw_clauses[idx_c + 1]}")
                    idx_c += 2
                else:
                    clauses.append(cl_cur)
                    idx_c += 1
            buf = ""
            for cl in clauses:
                cand = f"{buf}، {cl}".strip("، ") if buf else cl
                if buf and not _is_bare_ordinal(buf) and len(cand.split()) > 12:
                    expanded.append(buf)
                    buf = cl
                else:
                    buf = cand
            if buf:
                expanded.append(buf)
        else:
            expanded.append(s)
    if len(expanded) == 2 and sum(len(x.split()) for x in expanded) >= 18:
        # Ensure at least 3 visual beats for ~20-40 word reels
        longest_idx = 0 if len(expanded[0].split()) >= len(expanded[1].split()) else 1
        words = expanded[longest_idx].split()
        if len(words) >= 10:
            mid = len(words) // 2
            expanded[longest_idx:longest_idx + 1] = [" ".join(words[:mid]), " ".join(words[mid:])]
    return (expanded or [cleaned])[:max_scenes]



# Scene types that actually render scene["image"] via flat_reels._image_or_icon
_IMAGE_RENDERING_SCENE_TYPES = frozenset({"intro", "concept", "split"})

_LATIN_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'’-]{1,}")
_EN_MEDIA_STOPWORDS = frozenset({
    "the", "and", "for", "with", "from", "that", "this", "these", "those",
    "into", "onto", "over", "under", "about", "above", "below", "between",
    "through", "during", "before", "after", "while", "where", "when", "what",
    "which", "who", "whom", "whose", "why", "how", "are", "was", "were",
    "been", "being", "have", "has", "had", "does", "did", "will", "would",
    "could", "should", "may", "might", "must", "can", "not", "but", "yet",
    "nor", "very", "just", "only", "also", "even", "still", "more", "most",
    "less", "many", "much", "some", "any", "each", "every", "all", "both",
    "few", "other", "such", "than", "then", "now", "here", "there", "our",
    "your", "their", "its", "his", "her", "you", "they", "them", "she",
    "him", "we", "us", "it", "is", "be", "to", "of", "in", "on", "at", "by",
    "as", "or", "if", "so", "no", "up", "out", "off", "per", "via", "vs",
    "mp3", "wav", "http", "https", "www", "com",
})

_ICON_MEDIA_QUERIES: dict[str, str] = {
    "book": "books",
    "camera": "camera",
    "factory": "factory",
    "bank": "bank building",
    "smartphone": "smartphone",
    "coffee": "coffee",
    "eye": "human eye",
    "train": "train railway",
    "bridge": "bridge architecture",
    "headphones": "headphones audio",
    "plane": "airplane flight",
    "sleep_zzz": "sleeping bedroom",
    "wifi": "wifi router",
    "anchor": "ship harbor",
    "rocket": "space rocket launch",
    "satellite": "satellite space",
    "wave": "ocean wave",
    "moon": "moon night sky",
    "stomach": "human stomach anatomy",
    "sun": "sunlight sky",
    "compass": "compass navigation",
    "battery": "electric battery",
    "microscope": "laboratory microscope",
    "rain": "rain clouds",
    "wind": "wind storm",
    "globe": "planet earth",
    "droplet": "water droplet",
    "thermometer": "thermometer temperature",
    "snowflake": "snow winter",
    "flame": "fire volcano",
    "brain": "human brain",
    "neuron": "neuron brain",
    "heart": "human heart",
    "vessel": "blood vessels",
    "muscle": "human muscle",
    "lungs": "human lungs",
    "cell": "biological cell microscope",
    "pill": "medicine pills",
    "virus": "virus microscope",
    "code": "computer programming",
    "terminal": "computer terminal",
    "cpu": "microprocessor cpu",
    "robot": "robot technology",
    "database": "server room data center",
    "cloud": "clouds sky",
    "gear": "mechanical gears",
    "network": "network cables",
    "coin": "gold coins",
    "leaf": "green plant leaves",
    "clock": "antique clock",
    "hourglass": "hourglass sand",
    "scroll": "ancient manuscript scroll",
    "map_pin": "city street",
    "tree": "green tree forest",
    "handshake": "business handshake",
    "bulb": "light bulb",
    "scale": "balance scale",
}


def _extract_latin_media_query(text: str) -> str | None:
    """Extract deterministic Latin-script proper nouns / English content words."""
    seen: set[str] = set()
    kept: list[str] = []
    for tok in _LATIN_WORD_RE.findall(str(text or "")):
        clean = tok.strip("'’-")
        low = clean.lower()
        if len(clean) < 2 or low in _EN_MEDIA_STOPWORDS or low in seen:
            continue
        seen.add(low)
        kept.append(clean)
        if len(kept) >= 3:
            break
    return " ".join(kept) if kept else None


def _derive_media_query(scene: dict[str, Any]) -> str | None:
    """Derive a deterministic Wikimedia media_query for image-rendering scenes.

    Priority:
      (a) keep an explicit media_query if already present;
      (b) Latin-script proper noun / English words in the scene text;
      (c) curated icon -> English query table for the scene's resolved icon;
      (d) None.
    Never sets media_query when scene already has "image" or does not render
    scene["image"] via flat_reels._image_or_icon.
    """
    existing_img = scene.get("image")
    if isinstance(existing_img, str) and existing_img.strip():
        return None
    if str(scene.get("type") or "") not in _IMAGE_RENDERING_SCENE_TYPES:
        return None
    existing_mq = scene.get("media_query")
    if isinstance(existing_mq, str) and existing_mq.strip():
        return existing_mq.strip()
    latin_q = _extract_latin_media_query(str(scene.get("text") or ""))
    if latin_q:
        return latin_q
    icon_name = str(scene.get("icon") or "").strip()
    if icon_name in _ICON_MEDIA_QUERIES:
        return _ICON_MEDIA_QUERIES[icon_name]
    return None


def script_to_spec(
    script_text: str,
    title: str = "",
    spec_id: str = "auto-reel",
    brand_kit: str = "tab_ezzay",
    format_name: str = "vertical",
    narration_pattern: str = "s{index}.wav",
    target_duration: float | None = None,
    language: str = "auto",
) -> dict[str, Any]:
    """Convert raw Arabic text into a complete, multi-template `spec.json`."""
    lang = detect_language(script_text, language=language)
    segments = _split_script_segments(script_text)
    n = len(segments)
    _direct_reserve_rules = (
        (("الهاتف الذكي", "هاتف ذكي", "smartphone"), "smartphone"),
        (("كتاب", "كتب", "مكتبة", "مكتبات", "book", "books"), "book"),
        (("كاميرا", "الكاميرا", "قمرة مظلمة", "القمرة المظلمة", "camera"), "camera"),
        (("قهوة", "القهوة", "إسبريسو", "coffee"), "coffee"),
        (("بصريات", "العين", "eye", "optics"), "eye"),
    )
    reserved_by_idx: dict[int, str] = {}
    reserved_icons: set[str] = set()
    for _ri, _rseg in enumerate(segments):
        for _rkws, _ricon in _direct_reserve_rules:
            _rpos = _first_keyword_pos(_rseg, _rkws)
            if _ricon not in reserved_icons and _rpos is not None:
                _earliest_other = min(
                    (
                        _p
                        for _kws_o, _ic_o in _KEYWORD_ICONS
                        if _ic_o != _ricon
                        and (_p := _first_keyword_pos(_rseg, _kws_o)) is not None
                    ),
                    default=None,
                )
                if _rpos <= int(len(_rseg) * 0.65) or _earliest_other is None or _earliest_other >= _rpos:
                    reserved_by_idx[_ri] = _ricon
                    reserved_icons.add(_ricon)
                    break

    used_icons: set[str] = set()
    scenes: list[dict[str, Any]] = []
    prev_type = ""

    mid_cycle = ("concept", "callout", "process", "layers")
    mid_cursor = 0

    is_dialogue_script = (
        len(segments) >= 2
        and sum(1 for _s in segments if _SPEAKER_LINE_RE.match(_s)) >= max(2, (len(segments) + 1) // 2)
    )

    for i, seg in enumerate(segments):
        sid = f"s{i + 1}"
        nar_file = narration_pattern.format(index=i + 1, id=sid)
        _spk_seg = _SPEAKER_LINE_RE.match(seg) if is_dialogue_script else None
        spoken_seg = _spk_seg.group(2).strip() if _spk_seg else seg
        if i in reserved_by_idx and reserved_by_idx[i] not in used_icons:
            icon = reserved_by_idx[i]
        else:
            blocked = used_icons | {ic for idx_r, ic in reserved_by_idx.items() if idx_r > i}
            icon = "sun" if (any(k in seg for k in ("شمسية", "شمسي", "الشمس")) and "sun" not in blocked) else _pick_icon(seg, i, blocked)
        kws = _extract_keywords(spoken_seg)
        num_match = _NUM_EXTRACT.search(seg)
        num_val = num_match.group(1).strip() if num_match else ""
        words_count = len(seg.split())

        pct_list_pre = [m.group(1).strip() for m in re.finditer(r"([0-9٠-٩]+(?:\.[0-9٠-٩]+)?\s*[%٪])", seg)]
        has_from_to_pct = bool(
            re.search(
                r"من\s+[0-9٠-٩]+(?:\.[0-9٠-٩]+)?\s*[%٪](?:\s+[^،؛.؟!]+?)?\s+إلى\s+[0-9٠-٩]+(?:\.[0-9٠-٩]+)?\s*[%٪]",
                seg,
            )
            or re.search(
                r"\bfrom\s+[0-9]+(?:\.[0-9]+)?%(?:\s+[^,.;!?]+?)?\s+to\s+[0-9]+(?:\.[0-9]+)?%",
                seg,
                re.IGNORECASE,
            )
        )
        years_found = _YEAR_RE.findall(seg)
        countries_found = _detect_countries(seg)
        seg_low = seg.lower()
        has_before_after = (
            ("قبل" in seg and "بعد" in seg)
            or (("سابقاً" in seg or "سابقا" in seg or "قديماً" in seg or "قديما" in seg) and ("اليوم" in seg or "الآن" in seg or "حالياً" in seg))
            or ("before " in seg_low and "after " in seg_low)
            or (("previously" in seg_low or "formerly" in seg_low) and ("today" in seg_low or "now" in seg_low))
        )
        is_donut_dist = (
            not has_from_to_pct
            and (len(pct_list_pre) >= 3 or (len(pct_list_pre) >= 2 and any(dw in seg for dw in _DIST_WORDS)))
        )

        if i == 0:
            sc_type = "intro"
        elif i == n - 1 and n >= 3:
            sc_type = "conclusion"
        elif ("؟" in seg and words_count <= 5) or seg.strip().startswith("طب ازاي"):
            sc_type = "question"
        elif has_from_to_pct and prev_type != "statistic":
            sc_type = "statistic"
        elif (
            ":" in seg
            and ("بالأعمدة" in seg or "أعمدة" in seg)
            and len(re.findall(r"([0-9]+(?:\.[0-9]+)?)\s*[%٪]?\s*مقابل\s*([0-9]+(?:\.[0-9]+)?)\s*[%٪]?", seg)) >= 2
            and prev_type != "chart_bars"
        ):
            sc_type = "chart_bars"
        elif is_donut_dist and prev_type != "chart_donut":
            sc_type = "chart_donut"
        elif (
            ":" in seg
            and any(k in seg for k in ("منحنى", "هبط", "تراجع", "ارتفع", "نمو"))
            and len(re.findall(r"([0-9]+(?:\.[0-9]+)?)\s*(?:دولاراً|دولار|دولارات|%|٪|\$|جنيه|ريال|يورو|نقطة|مليون|ألف)?\s*(?:في|عام)\s*((?:19|20)[0-9]{2})", seg)) >= 3
            and prev_type != "chart_line"
        ):
            sc_type = "chart_line"
        elif countries_found and not pct_list_pre and len(years_found) < 2 and prev_type != "map_spotlight":
            sc_type = "map_spotlight"
        elif len(years_found) >= 2 and prev_type != "timeline":
            sc_type = "timeline"
        elif has_before_after and prev_type != "before_after":
            sc_type = "before_after"
        elif num_val and prev_type != "statistic":
            sc_type = "statistic"
        elif countries_found and prev_type != "map_spotlight":
            sc_type = "map_spotlight"
        elif re.search(r"(?:^|\s)(?:طبقات|ثلاث\s+طبقات|أربع\s+طبقات|طبقتين|الطبقة\s+الأولى)(?:\s|[،؛.:]|$)", seg) and (":" in seg or seg.count("،") >= 2) and prev_type != "layers":
            sc_type = "layers"
        elif re.search(r"(?:^|\s)(?:دورة|دورة\s+متجددة|دورة\s+طبيعية|دورة\s+مغلقة|دائرة\s+متصلة)(?:\s|[،؛.:]|$)", seg) and (":" in seg or seg.count("،") >= 2 or " ثم " in seg) and prev_type != "cycle":
            sc_type = "cycle"
        elif re.search(r"(?:^|\s)(?:افحص|تحقق\s+من|تأكد\s+من|راجع\s+(?:ثلاث|أربع|هذه))(?:\s|[،؛.:]|$)", seg) and ":" in seg and seg.count("،") >= 1 and prev_type != "checklist":
            sc_type = "checklist"
        elif re.search(r"(?:^|\s)(?:تتصفّى|تتصفى|تُصفّى|تصفى|قمع|مراحل\s+التصفية|مراحل\s+التنقية|عبر\s+(?:ثلاث|أربع)\s+مراحل)(?:\s|[،؛.:]|$)", seg) and ":" in seg and (seg.count("،") >= 1 or " ثم " in seg) and prev_type != "funnel":
            sc_type = "funnel"
        elif re.search(r"(?:^|\s)(?:مصفوفة|أربع\s+خانات|أربعة\s+أرباع|2x2|2×2)(?:\s|[،؛.:]|$)", seg) and ":" in seg and seg.count("،") >= 2 and prev_type != "matrix_2x2":
            sc_type = "matrix_2x2"
        elif re.search(r"(?:^|\s)(?:ركائز|عناصر|محاور|عوامل|أسس)(?:\s|[،؛.:]|$)", seg) and ":" in seg and seg.count("،") >= 1 and prev_type != "split":
            sc_type = "split"
        elif re.search(r"(?:^|\s)(?:خطوات|ثلاث\s+خطوات|أربع\s+خطوات|خطوتين)(?:\s|[،؛.:]|$)", seg) and ":" in seg and (seg.count("،") >= 1 or " ثم " in seg) and prev_type != "process":
            sc_type = "process"
        elif (
            (
                re.search(r"«[^»]{18,}»", seg)
                or (
                    ":" in seg
                    and re.search(r"(?:القاعدة\s+الذهبية|المبدأ\s+الذهبي|تقول\s+القاعدة|تقول\s+الحكمة)", seg)
                )
            )
            and prev_type != "callout"
        ):
            sc_type = "callout"
        elif re.search(r"(?:^|\s)(?:مقابل|بينما|الفرق\s+بين)(?:\s|[،؛.]|$)", seg) and prev_type != "comparison":
            sc_type = "comparison"
        else:
            sc_type = mid_cycle[mid_cursor % len(mid_cycle)]
            mid_cursor += 1
            if sc_type == prev_type:
                sc_type = mid_cycle[mid_cursor % len(mid_cycle)]
                mid_cursor += 1

        if sc_type not in ("cycle", "layers", "map_spotlight", "chart_donut", "chart_line", "chart_bars", "timeline", "checklist", "funnel", "matrix_2x2", "process", "callout"):
            used_icons.add(icon)
        prev_type = sc_type
        sc: dict[str, Any] = {
            "id": sid,
            "type": sc_type,
            "layout": "body",
            "narration": nar_file,
            "text": spoken_seg,
            "title": _short_title(seg, 15 if len(pct_list_pre) <= 1 else 9),
            "icon": icon,
            "keywords": kws,
        }

        if sc_type == "intro":
            sc["layout"] = "zoom"
            if num_val:
                sc["badge"] = num_val
            sub_body = _secondary_body(seg, sc["title"])
            if sub_body:
                sc["body"] = sub_body
        elif sc_type == "statistic":
            sc["layout"] = "scale"
            stat_lbl = _secondary_body(seg, sc["title"])
            # Extract homogeneous percentages separately from time/quantity numbers
            pct_matches = [m.group(1).strip() for m in re.finditer(r"([0-9٠-٩]+(?:\.[0-9٠-٩]+)?\s*[%٪])", seg)]
            time_match = re.search(
                r"(بعد\s+[0-9٠-٩]+\s*(?:ساعات|ساعة|دقائق|دقيقة|ثوانٍ|ثانية|أيام|يوم|أسابيع|أشهر|سنوات|عاماً|عام))",
                seg,
            )
            unit_match = re.search(
                r"([0-9٠-٩]+(?:\.[0-9٠-٩]+)?\s*(?:ساعات|ساعة|دقائق|دقيقة|ثوانٍ|ثانية|أيام|يوم|أسابيع|أشهر|سنوات|عاماً|عام|مليار|مليون|ألف|كيلومتر|كم|متر|درجة))",
                seg,
            )
            # Flexible Arabic "من X% ... إلى Y%" or English "from X% ... to Y%" pattern
            from_to = re.search(
                r"من\s+([0-9٠-٩]+(?:\.[0-9٠-٩]+)?\s*[%٪])(?:\s+([^،؛.؟!]+?))?\s+إلى\s+([0-9٠-٩]+(?:\.[0-9٠-٩]+)?\s*[%٪])(?:\s+([^،؛.؟!]+))?",
                seg,
            )
            if not from_to:
                from_to = re.search(
                    r"\bfrom\s+([0-9]+(?:\.[0-9]+)?%)(?:\s+([^,.;!?]+?))?\s+to\s+([0-9]+(?:\.[0-9]+)?%)(?:\s+([^,.;!?]+))?",
                    seg,
                    re.IGNORECASE,
                )
            # Validate that the middle descriptive phrase (if present) is at most 4 words
            if from_to and from_to.group(2) and len(from_to.group(2).split()) > 4:
                from_to = None

            def _clean_bar_phrase(raw_phrase: str | None, fallback: str) -> str:
                if not raw_phrase:
                    return fallback
                toks = [t.strip(".,،؛:!؟") for t in raw_phrase.split() if t.strip(".,،؛:!؟")]
                while toks and toks[0] in ("فقط", "تقريباً", "تقريبا", "نحو", "حوالي", "فحسب"):
                    toks.pop(0)
                while toks and toks[-1] in ("فقط", "تقريباً", "تقريبا", "فحسب"):
                    toks.pop()
                toks = toks[:4]
                cleaned = " ".join(toks).strip()
                return cleaned if len(cleaned) >= 2 else fallback

            # Choose the cleanest bigstat value (prefer final percentage on "من X% ... إلى Y%" transitions)
            if pct_matches:
                primary_stat = from_to.group(3).strip() if from_to else pct_matches[0]
            elif unit_match:
                primary_stat = re.sub(r"\s+", " ", unit_match.group(1).strip())
            else:
                primary_stat = num_val or "100%"
            sc["stat"] = {"value": primary_stat, "label": stat_lbl}

            # Build bars ONLY from homogeneous percentages with real meaningful labels (ZERO generic 'مؤشر N')
            real_bars = []
            if from_to:
                v1_str, mid_phrase, v2_str, tail_phrase = (
                    from_to.group(1).strip(),
                    from_to.group(2),
                    from_to.group(3).strip(),
                    from_to.group(4),
                )
                v1 = min(100.0, max(5.0, float(re.sub(r"[^0-9.]", "", v1_str))))
                v2 = min(100.0, max(5.0, float(re.sub(r"[^0-9.]", "", v2_str))))
                lbl1 = _clean_bar_phrase(mid_phrase, "At Start" if lang == "en" else "في البداية")
                if time_match:
                    lbl2 = re.sub(r"\s+", " ", time_match.group(1).strip())
                else:
                    lbl2 = _clean_bar_phrase(tail_phrase, "After" if lang == "en" else "بعد ذلك")
                real_bars = [
                    {"label": lbl1, "value": v1, "display": v1_str, "color": "blue"},
                    {"label": lbl2, "value": v2, "display": v2_str, "color": "accent"},
                ]
            elif len(pct_matches) >= 2:
                colors = ("accent", "blue", "marker")
                clauses = [c.strip() for c in re.split(r"[،؛.]|مقابل|بينما", seg) if c.strip()]
                if len(clauses) >= len(pct_matches[:3]):
                    candidates = []
                    for bi, nv in enumerate(pct_matches[:3]):
                        num_clean = re.sub(r"[^0-9.]", "", nv)
                        if not num_clean:
                            continue
                        v_float = min(100.0, max(5.0, float(num_clean)))
                        raw_cl = clauses[bi]
                        clean_cl = raw_cl.replace(nv, "").strip(" ،؛:-إلى")
                        clean_cl = re.sub(r"\s+", " ", clean_cl).strip()
                        lbl_txt = _short_title(clean_cl, 4)
                        if lbl_txt and len(lbl_txt) >= 3:
                            candidates.append({"label": lbl_txt, "value": v_float, "display": nv, "color": colors[bi % len(colors)]})
                    if len(candidates) >= 2:
                        real_bars = candidates
            if real_bars:
                sc["bars"] = real_bars
        elif sc_type == "comparison":
            if re.search(r"مقابل|بينما", seg):
                clauses = [
                    c.strip(" ،؛.")
                    for c in re.split(r"\s*(?:،\s*)?(?:مقابل|بينما)\s*", seg, maxsplit=1)
                    if c.strip(" ،؛.") and not _is_bare_ordinal(c.strip(" ،؛."))
                ]
            else:
                clauses = [
                    c.strip(" ،؛.")
                    for c in re.split(r"،", seg)
                    if c.strip(" ،؛.") and not _is_bare_ordinal(c.strip(" ،؛."))
                ]
            if len(clauses) >= 2:
                p1, p2 = clauses[0], clauses[1]
                t1, t2 = _short_title(p1, 3), _short_title(p2, 3)
                b1 = p1[len(t1):].strip(" ،؛.:") if p1.startswith(t1) and len(p1) > len(t1) else p1
                b2 = p2[len(t2):].strip(" ،؛.:") if p2.startswith(t2) and len(p2) > len(t2) else p2
                b1 = _short_title(b1, 10)
                b2 = _short_title(b2, 10)
                icon2 = _pick_icon(p2, i, used_icons | {icon}) or "check"
                sc["separator"] = "≠"
                sc["panels"] = [
                    {"title": t1, "body": b1, "icon": icon},
                    {"title": t2, "body": b2, "icon": icon2},
                ]
            else:
                sc["type"] = "concept"
                sc["layout"] = "body"
                sub_body = _secondary_body(seg, sc["title"])
                if sub_body:
                    sc["body"] = sub_body
        elif sc_type == "map_spotlight":
            sc["layout"] = "body"
            codes = [c for c, _lbl in countries_found] or ["LBY"]
            labels = [lbl for _c, lbl in countries_found]
            sc["countries"] = codes
            sc["focus_country"] = codes[0]
            sc["body"] = " · ".join(labels[:3]) if labels else _secondary_body(seg, sc["title"])
        elif sc_type == "before_after":
            parts = [
                c.strip()
                for c in re.split(r"[،؛.]|وبعد|واليوم|والآن|مقابل|بينما", seg)
                if c.strip() and not _is_bare_ordinal(c.strip())
            ]
            if len(parts) >= 2:
                sc["layout"] = "cards"
                b_txt, a_txt = parts[0], parts[1]
                sc["before"] = {"badge": "قبل", "title": "", "items": [b_txt[:72]]}
                sc["after"] = {"badge": "بعد", "title": "", "items": [a_txt[:72]]}
            else:
                sc["type"] = "concept"
                sc["layout"] = "body"
                sub_body = _secondary_body(seg, sc["title"])
                if sub_body:
                    sc["body"] = sub_body
        elif sc_type == "chart_donut":
            sc["layout"] = "chart"
            colors = ("accent", "blue", "marker")
            clauses = [c.strip() for c in re.split(r"[،؛.]|و(?=[0-9٠-٩])", seg) if c.strip()]
            segs = []
            for bi, pv in enumerate(pct_list_pre[:3]):
                num_c = re.sub(r"[^0-9.]", "", pv)
                if not num_c:
                    continue
                val_f = max(1.0, float(num_c))
                raw_lbl = clauses[bi] if bi < len(clauses) else f"فئة {bi + 1}"
                if pv in raw_lbl:
                    after_pv = raw_lbl.split(pv, 1)[1].strip(" ،؛:-و")
                    clean_lbl = re.sub(r"\s+", " ", after_pv if after_pv else raw_lbl.replace(pv, "").strip(" ،؛:-و")).strip()
                else:
                    clean_lbl = re.sub(r"\s+", " ", raw_lbl.strip(" ،؛:-و")).strip()
                segs.append({"label": _short_title(clean_lbl, 4) or f"فئة {bi + 1}", "value": val_f, "color": colors[bi % len(colors)]})
            if len(segs) == 1:
                rem = max(1.0, 100.0 - segs[0]["value"])
                segs.append({"label": "المتبقي", "value": rem, "color": "blue"})
            top_seg = max(segs, key=lambda x: x["value"]) if segs else {"value": 100.0, "label": ""}
            sc["chart"] = {
                "segments": segs,
                "center_value": f"{int(round(top_seg['value']))}%",
                "center_label": _short_title(top_seg["label"], 3),
            }
        elif sc_type in ("process", "timeline"):
            if sc_type == "process":
                lead_in, body_src = (seg.split(":", 1)[0].strip(), seg.split(":", 1)[1].strip()) if ":" in seg else ("", seg)
                parts = [
                    c.strip(" ،؛.")
                    for c in re.split(r"\s*(?:[،؛.]\s*)?(?:\bثم\b|[،؛.])\s*", body_src)
                    if c.strip(" ،؛.") and not _is_bare_ordinal(c.strip(" ،؛."))
                ]
                if len(parts) >= 2:
                    sc["steps"] = [{"text": p} for p in parts[:4]]
                    if lead_in:
                        sc["title"] = lead_in
                else:
                    sc["type"] = "concept"
                    sc["layout"] = "body"
                    sub_body = _secondary_body(seg, sc["title"])
                    if sub_body:
                        sc["body"] = sub_body
            else:
                tl_items = _extract_timeline_items(seg, years_found) if len(years_found) >= 2 else []
                if len(tl_items) >= 2:
                    sc["layout"] = "timeline"
                    sc["icon"] = "clock" if "clock" not in used_icons else "scroll"
                    used_icons.add(sc["icon"])
                    sc["items"] = tl_items
                else:
                    sc["type"] = "concept"
                    sc["layout"] = "body"
                    sub_body = _secondary_body(seg, sc["title"])
                    if sub_body:
                        sc["body"] = sub_body
        elif sc_type == "layers":
            body_src = seg.split(":", 1)[1].strip() if ":" in seg else seg
            raw_parts = [
                c.strip(" ،؛.")
                for c in re.split(r"[،؛.]", body_src)
                if c.strip(" ،؛.") and not _is_bare_ordinal(c.strip(" ،؛."))
            ]
            _ROOT_WAW_PREFIXES = ("وحد", "وسط", "وزن", "وقت", "وضع", "وجه", "وعا", "وجود", "وقود", "وصول", "وقاي")
            parts = []
            for j, p in enumerate(raw_parts):
                if j > 0 and p.startswith("و") and len(p) > 3 and not p.startswith(_ROOT_WAW_PREFIXES):
                    p = p[1:].strip()
                parts.append(p)
            if len(parts) >= 2:
                sc["layout"] = "layers"
                sc["layers"] = [
                    {"label": f"طبقة {j + 1}", "text": p}
                    for j, p in enumerate(parts[:3])
                ]
            else:
                sc["type"] = "concept"
                sc["layout"] = "body"
                sub_body = _secondary_body(seg, sc["title"])
                if sub_body:
                    sc["body"] = sub_body
        elif sc_type == "cycle":
            lead_in, body_src = (seg.split(":", 1)[0].strip(), seg.split(":", 1)[1].strip()) if ":" in seg else ("", seg)
            raw_parts = [
                c.strip(" ،؛.")
                for c in re.split(r"\s*(?:[،؛.]\s*)?(?:\bثم\b|[،؛.])\s*", body_src)
                if c.strip(" ،؛.") and not _is_bare_ordinal(c.strip(" ،؛."))
            ]
            parts = [_short_title(p, 6) for p in raw_parts if p]
            if len(parts) >= 3:
                sc["layout"] = "cycle"
                m_cycle = re.search(r"دورة\s+\S+", lead_in or seg)
                sc["body"] = num_val or (m_cycle.group(0) if m_cycle else "دورة")
                sc["nodes"] = parts[:4]
            else:
                sc["type"] = "concept"
                sc["layout"] = "body"
                sub_body = _secondary_body(seg, sc["title"])
                if sub_body:
                    sc["body"] = sub_body
        elif sc_type == "checklist":
            lead_in, body_src = (seg.split(":", 1)[0].strip(), seg.split(":", 1)[1].strip()) if ":" in seg else ("", seg)
            raw_parts = [
                c.strip(" ،؛.")
                for c in re.split(r"[،؛.]", body_src)
                if c.strip(" ،؛.") and not _is_bare_ordinal(c.strip(" ،؛."))
            ]
            _ROOT_WAW_PREFIXES = ("وحد", "وسط", "وزن", "وقت", "وضع", "وجه", "وعا", "وجود", "وقود", "وصول", "وقاي")
            parts = []
            for j, p in enumerate(raw_parts):
                if j > 0 and p.startswith("و") and len(p) > 3 and not p.startswith(_ROOT_WAW_PREFIXES):
                    p = p[1:].strip()
                parts.append(p)
            if len(parts) >= 2:
                sc["items"] = parts[:4]
                if lead_in:
                    sc["title"] = lead_in
            else:
                sc["type"] = "concept"
                sc["layout"] = "body"
                sub_body = _secondary_body(seg, sc["title"])
                if sub_body:
                    sc["body"] = sub_body
        elif sc_type == "funnel":
            lead_in, body_src = (seg.split(":", 1)[0].strip(), seg.split(":", 1)[1].strip()) if ":" in seg else ("", seg)
            raw_parts = [
                c.strip(" ،؛.")
                for c in re.split(r"\s*(?:[،؛.]\s*)?(?:\bثم\b|[،؛.])\s*", body_src)
                if c.strip(" ،؛.") and not _is_bare_ordinal(c.strip(" ،؛."))
            ]
            if len(raw_parts) >= 2:
                sc["stages"] = [{"label": p, "value": ""} for p in raw_parts[:4]]
                if lead_in:
                    sc["title"] = lead_in
            else:
                sc["type"] = "concept"
                sc["layout"] = "body"
                sub_body = _secondary_body(seg, sc["title"])
                if sub_body:
                    sc["body"] = sub_body
        elif sc_type == "matrix_2x2":
            lead_in, body_src = (seg.split(":", 1)[0].strip(), seg.split(":", 1)[1].strip()) if ":" in seg else ("", seg)
            raw_parts = [
                c.strip(" ،؛.")
                for c in re.split(r"[،؛.]", body_src)
                if c.strip(" ،؛.") and not _is_bare_ordinal(c.strip(" ،؛."))
            ]
            _ROOT_WAW_PREFIXES = ("وحد", "وسط", "وزن", "وقت", "وضع", "وجه", "وعا", "وجود", "وقود", "وصول", "وقاي")
            parts = []
            for j, p in enumerate(raw_parts):
                if j > 0 and p.startswith("و") and len(p) > 3 and not p.startswith(_ROOT_WAW_PREFIXES):
                    p = p[1:].strip()
                parts.append(p)
            if len(parts) >= 4:
                sc["quadrants"] = [
                    {"tag": f"خانة {j + 1}", "title": p}
                    for j, p in enumerate(parts[:4])
                ]
                if lead_in:
                    sc["title"] = lead_in
            else:
                sc["type"] = "concept"
                sc["layout"] = "body"
                sub_body = _secondary_body(seg, sc["title"])
                if sub_body:
                    sc["body"] = sub_body
        elif sc_type == "chart_line":
            lead_in = seg.split(":", 1)[0].strip() if ":" in seg else ""
            pairs = re.findall(
                r"([0-9]+(?:\.[0-9]+)?)\s*(?:دولاراً|دولار|دولارات|%|٪|\$|جنيه|ريال|يورو|نقطة|مليون|ألف)?\s*(?:في|عام)\s*((?:19|20)[0-9]{2})",
                seg,
            )
            if len(pairs) >= 3:
                unit_sym = "$" if ("دولار" in seg or "$" in seg) else ("%" if ("%" in seg or "٪" in seg) else "")
                sc["layout"] = "chart"
                sc["chart"] = {
                    "points": [{"label": yr, "value": float(val)} for val, yr in pairs[:6]],
                    "unit": unit_sym,
                    "color": "accent",
                }
                if lead_in:
                    sc["title"] = lead_in
            else:
                sc["type"] = "concept"
                sc["layout"] = "body"
        elif sc_type == "chart_bars":
            lead_in, body_src = (seg.split(":", 1)[0].strip(), seg.split(":", 1)[1].strip()) if ":" in seg else ("", seg)
            m_ser = re.search(r"بين\s+(\S+)\s+و(\S+)", lead_in)
            series = [m_ser.group(1).strip(" ،؛.:"), m_ser.group(2).strip(" ،؛.:")] if m_ser else ["السلسلة 1", "السلسلة 2"]
            raw_parts = [c.strip(" ،؛.") for c in re.split(r"[،؛.]", body_src) if c.strip(" ،؛.")]
            _ROOT_WAW_PREFIXES = ("وحد", "وسط", "وزن", "وقت", "وضع", "وجه", "وعا", "وجود", "وقود", "وصول", "وقاي")
            groups = []
            for j, p in enumerate(raw_parts):
                if j > 0 and p.startswith("و") and len(p) > 3 and not p.startswith(_ROOT_WAW_PREFIXES):
                    p = p[1:].strip()
                m_g = re.match(r"^(.+?)\s+([0-9]+(?:\.[0-9]+)?)\s*[%٪]?\s*مقابل\s*([0-9]+(?:\.[0-9]+)?)\s*[%٪]?$", p)
                if m_g:
                    groups.append({"label": m_g.group(1).strip(), "values": [float(m_g.group(2)), float(m_g.group(3))]})
            if len(groups) >= 2:
                unit_sym = "%" if ("%" in seg or "٪" in seg) else ""
                sc["layout"] = "chart"
                sc["chart"] = {"series": series, "groups": groups[:4], "unit": unit_sym}
                if lead_in:
                    sc["title"] = lead_in
            else:
                sc["type"] = "concept"
                sc["layout"] = "body"
        elif sc_type == "split":
            lead_in, body_src = (seg.split(":", 1)[0].strip(), seg.split(":", 1)[1].strip()) if ":" in seg else ("", seg)
            raw_parts = [
                c.strip(" ،؛.")
                for c in re.split(r"[،؛.]", body_src)
                if c.strip(" ،؛.") and not _is_bare_ordinal(c.strip(" ،؛."))
            ]
            _ROOT_WAW_PREFIXES = ("وحد", "وسط", "وزن", "وقت", "وضع", "وجه", "وعا", "وجود", "وقود", "وصول", "وقاي")
            parts = []
            for j, p in enumerate(raw_parts):
                if j > 0 and p.startswith("و") and len(p) > 3 and not p.startswith(_ROOT_WAW_PREFIXES):
                    p = p[1:].strip()
                parts.append(p)
            if len(parts) >= 2:
                sc["bullets"] = parts[:4]
                if lead_in:
                    sc["title"] = lead_in
            else:
                sc["type"] = "concept"
                sc["layout"] = "body"
                sub_body = _secondary_body(seg, sc["title"])
                if sub_body:
                    sc["body"] = sub_body
        elif sc_type == "callout":
            m_q = re.search(r"«([^»]+)»", seg)
            if m_q:
                sc["quote"] = m_q.group(1).strip(" .،؛")
                lead_a = seg[:m_q.start()].strip(" :،؛.-")
                if lead_a:
                    sc["author"] = lead_a
            elif ":" in seg:
                lead_a, q_body = seg.split(":", 1)
                sc["quote"] = q_body.strip(" «»\'.،؛")
                if lead_a.strip():
                    sc["author"] = lead_a.strip(" :،؛.-")
            else:
                sc["quote"] = seg
            sc.setdefault("author", title or "خلاصة")
        elif sc_type == "conclusion":
            sub_body = _secondary_body(seg, sc["title"])
            if sub_body:
                sc["body"] = sub_body
            sc["subtitle"] = "Follow for more" if lang == "en" else "تابع السلسلة للمزيد"
        else:
            sub_body = _secondary_body(seg, sc["title"])
            if sub_body:
                sc["body"] = sub_body

        mq = _derive_media_query(sc)
        if mq:
            sc["media_query"] = mq

        scenes.append(sc)

    inferred_title = title.strip() or _short_title(segments[0], 6)
    spec: dict[str, Any] = {
        "id": spec_id,
        "title": inferred_title,
        "language": lang,
        "brand_kit": brand_kit,
        "format": format_name,
        "scenes": scenes,
    }
    if target_duration is not None:
        spec["target_duration"] = float(target_duration)
    applied = apply_brand_kit(spec)
    if lang == "en":
        if applied.get("series_tag") == "طب ازاي؟":
            applied["series_tag"] = "How It Works?"
        if applied.get("watermark") == "طب ازاي؟":
            applied["watermark"] = "How It Works?"
    return applied
