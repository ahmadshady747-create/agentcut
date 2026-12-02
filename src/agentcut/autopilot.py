"""One-Command Autopilot Production Pipeline for AgentCut v4.9.0.

Chains the complete Arabic/English video workflow in a single call:
1. Polish raw script (`script_polisher.clean_spoken_text`)
2. Auto-direct into multi-template `spec.json` (`director_browser.script_to_spec`)
3. Optional pre-render layout repair (`visual_qc.auto_heal_spec` via `auto_heal=True`)
4. Synthesize or import per-scene narration audio (`tts.synthesize_speech`) supporting
   `auto`, `edge`, `espeak`, and `audio-dir` providers with loud fallback/error reporting,
   optional `strict_tts=True` hard failure, and automatic persistence of real `edge-tts`
   word timings into `.words.json` when Deepgram is not configured
5. Align word timestamps via Deepgram (`deepgram_align.align_scene_audio`) when API key is set
6. Optional soundscape (`soundscape.generate_ambient_music_bed` + auto SFX + sidechain ducking)
   and post-render `-14 LUFS` loudness audit (`browser_render.audit_audio_mix`)
7. Export overlap-free `.srt` subtitle track (`export_spec_srt`, j_cut-safe) and optional `.otio`
8. Render final MP4 via the fast browser engine (`capture_format="jpeg"`, `use_scene_cache=True`)
"""
from __future__ import annotations

import json
import os
import pathlib
import sys
from typing import Any

from .browser_render import audit_audio_mix
from .captions import balance_caption_chunks
from .deepgram_align import align_scene_audio
from .director_browser import detect_language, script_to_spec
from .scene_patch import generate_hook_ab_variants
from .flat_reels import compute_scene_timings, even_word_timings, render_video
from .preflight import PLAYWRIGHT_AVAILABLE
_DEFAULT_RENDER_VIDEO = render_video
import copy
import shutil
import re
from .bundle import export_project_bundle
from .media_resolver import resolve_spec_media
from .multi_export import render_thumbnail_html, render_thumbnail_png
from .otio import export_otio_timeline
from .script_polisher import clean_spoken_text
from .soundscape import generate_ambient_music_bed
from .tts import TTS_PROVIDERS, synthesize_speech
from .visual_qc import auto_heal_spec, render_contact_sheet



def _fmt_chapter_ts(sec: float) -> str:
    s_tot = max(0, int(round(sec)))
    m, s = divmod(s_tot, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"


_AR_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670]")
_AR_TAG_STOPWORDS = {
    "أثناء", "اثناء", "اللذين", "اللذان", "اللتين", "اللتان", "خلال", "طوال", "لدى", "نحو", "تجاه", "عبر", "حول", "داخل", "خارج", "قرب", "وسط",
    "كيف", "لماذا", "ماذا", "هل", "هذا", "هذه", "ذلك", "تلك", "التي", "الذي", "الذين",
    "هكذا", "اليوم", "الآن", "دائما", "دائماً", "أبدا", "أبداً", "جدا", "جداً", "فقط",
    "حول", "وسط", "فوق", "تحت", "عبر", "خلال", "دون", "بلا", "عند", "بعد", "قبل", "مع",
    "من", "إلى", "في", "على", "عن", "بين", "حتى", "رغم", "منذ", "بحلول", "بسبب", "لأن",
    "أكثر", "أقل", "كاملة", "المستمرة", "المباشرة", "المتجددة", "الأولى", "الثانية",
    "بدأت", "بدأ", "تولد", "تلتقط", "تطورت", "تشغل", "لتشغل", "يبقي", "تصنع", "تعمل",
    "تمتد", "تحولت", "انطلقت", "توسعت", "تغذي", "لتغذي", "ينخفض", "تنخفض", "تتخلص",
    "تحمي", "فتحمي", "تجد", "تعيش", "تبقى", "فتبقى", "تفرغ", "ينسى", "تدرسه", "تشعر",
    "استخدامها", "سقوطها", "نضجه", "كفاءتها", "رطوبته", "ألواحها", "أوراقها", "جذورها",
    "كهرباءها", "انقطاع", "عام", "سنوات", "السنين", "ملايين", "مئات", "آلاف",
}
_AR_VERB_PREFIX_RE = re.compile(r"^(?:ت|ي|ن|س|لت|لي|فت|في)[\u0621-\u064A]{2,}$")


_AR_EXPLICIT_VERBS = {
    "يختار", "تختار", "يبني", "تبني", "توفر", "يوفر", "تقيس", "يقيس", "تعتمد", "يعتمد",
    "تعمل", "يعمل", "تولد", "يولد", "تلتقط", "يلتقط", "تطورت", "تطور", "تشغل", "يشغل",
    "يبقي", "تبقي", "تصنع", "يصنع", "ينخفض", "تنخفض", "تتخلص", "يتخلص", "تحمي", "يحمي",
    "تتحرك", "يتحرك", "تستخدم", "يستخدم", "تبحر", "يبحر", "ترسل", "يرسل", "تضاعف", "يضاعف",
    "تعيش", "يعيش", "تبقى", "يبقى", "تفرغ", "يفرغ", "ينسى", "تنسى", "تدرسه", "يدرس",
    "تشعر", "يشعر", "بدأت", "بدأ", "انطلقت", "انطلق", "توسعت", "توسع", "تحولت", "تحول",
}

_AR_GENERIC_ADJS = {
    "المدهشة", "الثمينة", "العظيمة", "الضخمة", "الكبيرة", "الصغيرة", "الجديدة", "القديمة",
    "السريعة", "البطيئة", "الواسعة", "الضيقة", "القوية", "الضعيفة", "المستقرة", "المتناهية",
    "الكبرى", "الصغرى", "العالمية", "المذهلة", "الرائعة", "البسيطة", "المهمة",
    "الفرق", "العمل", "اليوم", "الوقت", "الحالة", "النتيجة", "الطريقة", "الموضوع", "الأمر", "الشيء",
    "الطويل", "القصير", "الكبير", "الصغير", "القديم", "الجديد", "السريع", "البطيء",
    "الواسع", "الضيق", "القوي", "الضعيف", "الهادئ", "العالي", "البسيط", "المهم", "العميق", "المفيد",
}

_EN_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "over", "under", "after",
    "before", "about", "above", "below", "between", "through", "during", "without", "within",
    "around", "inside", "outside", "across", "along", "near", "toward", "towards", "onto",
    "upon", "against", "behind", "beyond", "via", "per",
    "you", "your", "yours", "our", "ours", "their", "theirs", "there", "these", "those",
    "they", "them", "his", "her", "hers", "its", "who", "whom", "whose",
    "because", "while", "where", "when", "what", "why", "how", "which",
    "then", "than", "also", "only", "just", "very", "more", "most", "much", "many",
    "some", "each", "every", "both", "such", "even", "still", "here", "pure", "tiny", "loud",
    "have", "has", "had", "were", "been", "being", "does", "did", "will", "would", "could",
    "should", "might", "must", "can", "may", "make", "makes", "made", "take", "takes", "took",
    "keep", "keeps", "kept", "help", "helps", "turn", "turns", "turned", "drop", "drops", "dropped",
    "rise", "rises", "rose", "grow", "grows", "grew", "move", "moves", "moved", "reach",
    "reaches", "reached", "cross", "crossed", "launch", "launched", "built", "build", "builds",
    "invert", "inverts", "inverted", "silence", "silences", "silenced", "debut", "debuted",
    "master", "mastered", "use", "uses", "used", "need", "needs", "work", "works", "worked",
    "create", "creates", "created", "allow", "allows", "prevent", "prevents", "reduce",
    "reduces", "reduced", "increase", "increases", "cause", "causes", "send", "sends", "sent",
    "store", "stores", "stored", "detect", "detects", "measure", "measures", "protect",
    "protects", "stay", "stays", "become", "becomes", "became", "find", "finds", "found",
    "give", "gives", "gave", "show", "shows", "start", "starts", "started", "exceed",
    "exceeded", "flow", "flows", "see", "sees", "saw", "seen", "scan", "scans", "scanned",
    "today", "years", "year", "percent", "first", "second", "third", "single", "entire",
}


_AR_EXTRA_VERBS = {
    "يضعف", "تضعف", "يحجب", "تحجب", "يترك", "تترك", "يسبب", "تسبب",
    "يبطئ", "تبطئ", "يستنزف", "تستنزف", "ينتبه", "تنتبه", "يحمل", "تحمل",
    "حاول", "تطفئها", "يطفئ", "اشتعل", "تشتعل", "اهتدت", "انطفأ", "صعد",
    "تاهت", "عاد", "يدور", "تدور", "تنسى", "ينسى", "يصل", "تصل",
    "ابدأ", "املأ", "اغرس", "اروها", "قلم", "اترك", "اختر", "أضف",
}


_AR_NON_VERB_NOUNS = {
    "فيديو", "فيديوهات", "فيزياء", "فيتامين", "فيتامينات", "وسائل", "وسيلة",
    "وصول", "سيارة", "سيارات", "ساعة", "ساعات", "سفينة", "سينما", "سياسة",
}


_AR_PAST_VERBS = {
    "أوضح", "أوضحت", "أشار", "أشارت", "أعلن", "أعلنت", "أضاف", "أضافت",
    "أكد", "أكدت", "كشف", "كشفت", "قرر", "قررت", "أطلق", "أطلقت",
    "أصدر", "أصدرت", "أثبت", "أثبتت", "أظهر", "أظهرت", "سجل", "سجلت",
    "شهد", "شهدت", "بدأ", "بدأت", "انتهى", "انتهت", "وصل", "وصلت", "رفع", "رفعت",
    "خفض", "خفضت", "حذر", "حذرت", "ذكر", "ذكرت", "قال", "قالت", "جاء", "جاءت",
    "كان", "كانت", "صار", "صارت", "دام", "دامت", "زال", "زالت", "بات", "باتت",
    "ظل", "ظلت", "أصبح", "أصبحت", "أمسى", "أمست", "أضحى", "أضحت",
    "بقي", "بقيت", "عاد", "عادت", "أتى", "أتت", "وجد", "وجدت", "رأى", "رأت",
    "أخذ", "أخذت", "جعل", "جعلت", "عرفت", "عرف", "عاش", "عاشت", "مر", "مرت",
    "ابتكر", "ابتكرت", "اكتشف", "اكتشفت",
    "اختفى", "اختفت", "انخفض", "انخفضت", "اضطرب", "اضطربت", "ارتفع", "ارتفعت",
    "توقف", "توقفت", "تغير", "تغيرت", "تقلب", "تقلبت", "تحول", "تحولت",
    "اختل", "اختلت", "فقد", "فقدت",
    "خسر", "خسرت", "فشل", "فشلت", "نجح", "نجحت", "بلغ", "بلغت",
    "سقط", "سقطت", "فتح", "فتحت", "ظهر", "ظهرت", "استمر", "استمرت",
    "تحطم", "تحطمت", "احترق", "احترقت", "ترجم", "ترجمت", "اختصر", "اختصرت",
    "استخدم", "استخدمت", "استطاع", "استطاعت", "انتقل", "انتقلت", "انطلق", "انطلقت", "توسع", "توسعت",
}
_AR_PAST_VERB_RE = re.compile(r"^(?:أ[ء-ي]{3}ت?|است[ء-ي]{3,4}ت?|ان[ء-ي]{3}ت?|ا[ء-ي][تطد][ء-ي]{2}ت?|ت[ء-ي]{3}ت)$")


def _is_arabic_past_verb(word: str) -> bool:
    if word in _AR_NON_VERB_NOUNS or word.startswith("ال") or word.endswith("ات"):
        return False
    if word in _AR_PAST_VERBS:
        return True
    if _AR_PAST_VERB_RE.match(word) and not word.endswith(("ة", "ون", "ين", "ان", "اء")):
        return True
    return False


def _is_arabic_verb(tok: str) -> bool:
    if tok in _AR_NON_VERB_NOUNS:
        return False
    # Form II Arabic verbal nouns (تفعيل pattern, 5 chars: ت + C + C + ي + C, e.g. تنشيط، تطوير، تحديث، تحسين، تدوين)
    if len(tok) == 5 and tok[0] == "ت" and tok[1] != "ت" and tok[3] == "ي":
        return False
    # Active participle nouns (فاعل pattern, 4 chars with ا at index 1, e.g. سائر، كاتب، طالب، باحث)
    if len(tok) == 4 and tok[1] == "ا" and tok not in _AR_PAST_VERBS and tok not in ("كان", "صار", "قال", "عاد", "تاه", "دام", "زال", "بات"):
        return False
    if tok in _AR_EXPLICIT_VERBS or tok in _AR_EXTRA_VERBS or _is_arabic_past_verb(tok):
        return True
    if not tok.startswith("ال") and _AR_VERB_PREFIX_RE.match(tok):
        return True
    # Also catch verbs prefixed with coordinating/future clitics (و / ف / س), e.g. ويضعف، وأوضح، فأشارت، وتاهت
    if len(tok) >= 4 and tok[0] in ("و", "ف", "س") and not tok.startswith(("وال", "فال", "سال")):
        stem = tok[1:]
        if stem in _AR_EXPLICIT_VERBS or stem in _AR_EXTRA_VERBS or _is_arabic_past_verb(stem):
            return True
        if len(tok) >= 5 and not stem.startswith("ال") and not stem.endswith("و") and _AR_VERB_PREFIX_RE.match(stem):
            return True
    return False


def _is_arabic_adj_agreement(noun_a: str, adj_b: str) -> bool:
    """True when `adj_b` agrees morphologically as a modifier of `noun_a` (both definite `الـ`)."""
    if not (noun_a.startswith("ال") and adj_b.startswith("ال")):
        return False
    a_fem = noun_a.endswith("ة") or noun_a.endswith("ات")
    b_fem = adj_b.endswith("ة")
    # Feminine singular or plural noun + feminine adjective (e.g. الخلية_الهندسية, الساعات_الذرية, المربعات_الواسعة)
    if a_fem and b_fem:
        return True
    # Guard common singular masculine nouns from pairing with feminine "ة" adjectives across an intervening construct noun (e.g. قطرة الماء الصافية)
    _ar_masc_sing = {
        "الماء", "الهواء", "الضوء", "الصوت", "الوقت", "العالم", "البحر", "النهر",
        "الخبز", "اللب", "الطريق", "السوق", "المال", "الراتب", "الدخل", "النطاق",
    }
    if b_fem and noun_a in _ar_masc_sing:
        return False
    # Broken plurals on pattern فعائل (e.g. الحرائق، الرسائل، الشوائب، الروائح، الوسائل) take feminine adjectives only
    if not b_fem and len(noun_a) == 7 and noun_a[4:6] == "ائ":
        return False
    # Broken plural inanimate nouns (e.g. الأقمار، التروس، الألواح، الأنظمة) take feminine singular adj ending in ية/ة
    if b_fem and (adj_b.endswith("ية") or adj_b.endswith("عة") or adj_b.endswith("قة")):
        return True
    # Masculine noun + masculine nisba or descriptive adjective (e.g. الشكل_السداسي, المحيط_العميق)
    if not a_fem and not b_fem and (
        adj_b.endswith("ي")
        or adj_b.endswith("يق")
        or adj_b.endswith("ير")
        or adj_b.endswith("يم")
        or adj_b.endswith("يد")
        or adj_b.endswith("يع")
        or adj_b.endswith("يل")
        or adj_b.endswith("يط")
        or adj_b.endswith("يب")
        or adj_b.endswith("يف")
        or adj_b.endswith("يز")
        or adj_b.endswith("ين")
        or (adj_b.startswith("الم") and len(adj_b) >= 6)
    ):
        return True
    return False


def _extract_clean_arabic_tags(spec: dict[str, Any], max_tags: int = 12) -> list[str]:
    """Extract semantically valid Arabic noun-phrase tags with zero duplicate singletons.

    - Never crosses scene or punctuation boundaries.
    - Blocks `الـ + الـ` subject+object pairs immediately following a verb (e.g. "يختار النحل الشكل").
    - Requires morphological noun+adjective agreement for `الـ + الـ` compounds (e.g. "الشكل_السداسي", "الخلية_الهندسية").
    - Suppresses any standalone singleton word already covered inside a compound tag.
    """
    scenes = spec.get("scenes") or []
    clauses_tokens: list[list[str]] = []
    all_tokens: list[str] = []

    for sc in scenes:
        sc_txt = _AR_DIACRITICS_RE.sub("", str(sc.get("text") or ""))
        for cl in re.split(r"[.,،؛:!؟\n]+", sc_txt):
            toks = [t.strip("\"'()[]«»-—") for t in cl.split() if t.strip("\"'()[]«»-—")]
            if toks:
                clauses_tokens.append(toks)
                all_tokens.extend(toks)

    tags: list[str] = []
    seen: set[str] = set()
    used_in_compound: set[str] = set()

    def _is_valid_noun(tok: str) -> bool:
        if len(tok) < 4 or tok in _AR_TAG_STOPWORDS or _is_arabic_verb(tok):
            return False
        if any(ch.isdigit() for ch in tok) or "%" in tok or "٪" in tok:
            return False
        if tok.startswith(("و", "ف", "ب", "ل")) and not tok.startswith("ال") and tok[1:] in _AR_TAG_STOPWORDS:
            return False
        return True

    def _add(tag: str) -> None:
        t = tag.strip("_ ")
        if t and t not in seen:
            seen.add(t)
            tags.append(t)

    _AR_FIXED_COMPOUNDS: dict[tuple[str, str], str] = {
        ("الواي", "فاي"): "الواي_فاي",
        ("واي", "فاي"): "الواي_فاي",
        ("ثاني", "أكسيد"): "ثاني_أكسيد",
        ("قبل", "بعد"): "قبل_وبعد",
    }

    # Pass 1: clause-scoped, non-overlapping, grammatically validated noun phrases
    for toks in clauses_tokens:
        i = 0
        while i + 1 < len(toks):
            a, b = toks[i], toks[i + 1]
            fixed = _AR_FIXED_COMPOUNDS.get((a, b))
            if fixed:
                _add(fixed)
                used_in_compound.update((a, b))
                i += 2
                continue
            if i + 2 < len(toks) and (b, toks[i + 2]) in _AR_FIXED_COMPOUNDS:
                i += 1
                continue
            _ar_root_bl = {
                "بجوار", "بفضل", "بفضله", "بانتظام", "بسرعة", "بكثافة", "بضغطة",
                "بداية", "بلدية", "بلاد", "بحيرة", "بطارية", "برمجة", "بصريات", "بيانات", "بكتيريا",
                "لبنان", "ليبيا", "لندن", "ليلة", "لحظة", "كهرباء", "كاميرا", "كابلات",
            }
            a_norm = a
            if len(a_norm) >= 7 and a_norm.startswith(("وبال", "فبال", "وكال", "فكال")):
                a_norm = "ال" + a_norm[4:]
            elif len(a_norm) >= 6 and a_norm.startswith(("بال", "كال")):
                a_norm = "ال" + a_norm[3:]
            elif len(a_norm) >= 5 and a_norm.startswith(("وال", "فال")):
                a_norm = a_norm[1:]
            elif len(a_norm) >= 5 and a_norm.startswith("لل"):
                a_norm = "ال" + a_norm[2:]
            _ar_root_lam = {
                "لندن", "لبنان", "ليبيا", "ليلة", "ليل", "لحظة", "لغة", "لغات",
                "لون", "لوز", "لوحة", "لوحات", "لعبة", "لجنة", "لقاح", "لحم",
                "لسان", "لقب", "لهجة", "لبن", "لفائف", "لفافة", "لوائح", "لقطة", "لقطات",
            }
            _ar_root_wf = {
                "وزارة", "وزارات", "وكالة", "وكالات", "وثيقة", "وثائق", "وسيلة", "وسائل",
                "وقاية", "وصول", "وحدة", "وحدات", "وجود", "وجهة", "وظيفة", "وظائف",
                "وقت", "وصف", "وزن", "وسط", "وضع", "وجه", "ورق", "وطن", "وعاء", "وفاء", "وادي", "وقود", "وعي", "وهج",
                "فكرة", "فرصة", "فريق", "فترة", "فترات", "فوائد", "فائدة", "فصول", "فيديو",
                "فيديوهات", "فيزياء", "فيتامين",
                "فصل", "فحص", "فهم", "فرع", "فكر", "فعل", "فضاء", "فجر", "فحم", "فقد", "فيلم", "فلم", "فشل", "فوز", "فلك",
            }
            a_lam_stripped = False
            a_wf_stripped = False
            if (
                len(a_norm) >= 4
                and a_norm.startswith("ل")
                and not a_norm.startswith(("ال", "لل"))
                and a_norm not in _ar_root_lam
                and a_norm not in _ar_root_bl
                and b.startswith("ال")
            ):
                cand_stem = a_norm[1:]
                if (
                    len(cand_stem) >= 3
                    and cand_stem not in _AR_TAG_STOPWORDS
                    and not _is_arabic_verb(cand_stem)
                    and not any(ch.isdigit() for ch in cand_stem)
                ):
                    a_norm = cand_stem
                    a_lam_stripped = True
            elif (
                len(a_norm) >= 4
                and a_norm[0] in ("و", "ف")
                and not a_norm.startswith(("وال", "فال"))
                and a_norm not in _ar_root_wf
                and b.startswith("ال")
            ):
                cand_stem = a_norm[1:]
                if (
                    len(cand_stem) >= 3
                    and cand_stem not in _AR_TAG_STOPWORDS
                    and not _is_arabic_verb(cand_stem)
                    and not any(ch.isdigit() for ch in cand_stem)
                ):
                    a_norm = cand_stem
                    a_wf_stripped = True
            elif (
                len(a_norm) >= 5
                and a_norm.startswith("ب")
                and not a_norm.startswith("ال")
                and a_norm not in _ar_root_bl
                and b.startswith("ال")
            ):
                cand_stem = a_norm[1:]
                if len(cand_stem) >= 4 and cand_stem[0] != "ل" and _is_valid_noun(cand_stem):
                    a_norm = cand_stem
            if (a_lam_stripped or a_wf_stripped or _is_valid_noun(a_norm)) and _is_valid_noun(b) and b.startswith("ال") and not a.startswith(("وب", "فب", "ول")):
                prev_is_verb = i > 0 and _is_arabic_verb(toks[i - 1])
                if a_norm.startswith("ال"):
                    # Definite + Definite: MUST satisfy adjective agreement AND not be verb + subject + object
                    a_had_prep = a.startswith(("بال", "لل", "كال", "وبال", "فبال"))
                    if _is_arabic_adj_agreement(a_norm, b) and not (prev_is_verb and not a_had_prep and not b.endswith(("ي", "ية"))):
                        _add(f"{a_norm}_{b}")
                        used_in_compound.update((a, a_norm, b))
                        i += 2
                        continue
                else:
                    # If b + next token form a clean definite noun+adj pair (e.g. سائر الدرب الطويل -> الدرب_الطويل), prefer (b, c)
                    if (
                        not a_lam_stripped
                        and not a_wf_stripped
                        and i + 2 < len(toks)
                        and toks[i + 2].startswith("ال")
                        and _is_valid_noun(toks[i + 2])
                        and _is_arabic_adj_agreement(b, toks[i + 2])
                        and a_norm not in ("بجوار", "جهاز", "مسار", "كتاب", "بداية", "منتصف", "طريقة", "طاسة", "بساطة", "قدام", "ألواح", "لفائف", "اتساع", "بلدية", "أطباء", "وقاية", "إبعاد")
                    ):
                        i += 1
                        continue
                    # Indefinite noun + Definite noun (Idafa construct, e.g. ذرات_السيزيوم, بلدية_المدينة, كمية_الشمع)
                    if not prev_is_verb or a_norm.endswith("ة") or a_lam_stripped or a_wf_stripped:
                        _add(f"{a_norm}_{b}")
                        used_in_compound.update((a, a_norm, b))
                        i += 2
                        continue
            i += 1

    # Pass 2: clean standalone definite nouns ONLY when compounds are scarce (< 3), excluding generic adjectives
    if len(tags) < 3:
        for tok in all_tokens:
            if len(tags) >= 5:
                break
            if (
                _is_valid_noun(tok)
                and tok.startswith("ال")
                and tok not in used_in_compound
                and tok not in _AR_GENERIC_ADJS
            ):
                _add(tok)

    for base_tag in ("طب_ازاي", "معلومات", "فيديو_قصير"):
        _add(base_tag)

    return tags[:max_tags]


_EN_AUX_TRIGGERS = {"to"}
_EN_LY_NOUN_WHITELIST = {"family", "supply", "assembly", "anomaly", "monopoly", "butterfly", "firefly", "rally", "ally", "belly", "jelly", "lily", "folly"}
_EN_ING_NOUN_WHITELIST = {
    "engineering", "computing", "lighting", "cooling", "heating", "building",
    "manufacturing", "shipping", "mapping", "mining", "farming", "housing",
    "clothing", "training", "funding", "banking", "imaging", "routing", "casting",
    "braking", "drilling", "welding", "coating", "packaging", "recycling",
}
_EN_EXPLAINER_VERBS = {
    "repair", "repairs", "repaired", "cut", "cuts", "double", "doubles", "doubled",
    "triple", "triples", "tripled", "begin", "begins", "began", "begun", "test", "tests", "tested",
    "fix", "fixes", "fixed", "heal", "heals", "healed", "seal", "seals", "sealed",
    "absorb", "absorbs", "absorbed", "reflect", "reflects", "reflected", "block", "blocks", "blocked",
    "pump", "pumps", "pumped", "cool", "cools", "cooled", "heat", "heats", "heated",
    "drive", "drives", "drove", "driven", "carry", "carries", "carried", "hold", "holds", "held",
    "lift", "lifts", "lifted", "push", "pushes", "pushed", "pull", "pulls", "pulled",
    "spin", "spins", "spun", "bend", "bends", "bent", "break", "breaks", "broke", "broken",
    "guide", "guides", "guided", "track", "tracks", "tracked", "emit", "emits", "emitted",
    "bounce", "bounces", "bounced", "filter", "filters", "filtered", "trap", "traps", "trapped",
    "release", "releases", "released", "convert", "converts", "converted", "generate", "generates", "generated",
    "produce", "produces", "produced", "deliver", "delivers", "delivered", "power", "powers", "powered",
    "charge", "charges", "charged", "drain", "drains", "drained", "freeze", "freezes", "froze", "frozen",
    "melt", "melts", "melted", "boil", "boils", "boiled", "expand", "expands", "expanded",
    "shrink", "shrinks", "shrank", "compress", "compresses", "compressed", "connect", "connects", "connected",
    "split", "splits", "travel", "travels", "traveled", "float", "floats", "floated",
    "glide", "glides", "glided", "soar", "soars", "soared", "survive", "survives", "survived",
    "adapt", "adapts", "adapted", "harvest", "harvests", "harvested", "capture", "captures", "captured",
    "replace", "replaces", "replaced", "eliminate", "eliminates", "eliminated", "save", "saves", "saved",
    "maintain", "maintains", "maintained", "sustain", "sustains", "sustained", "run", "runs", "ran",
    "slash", "slashes", "slashed", "tame", "tames", "tamed", "turn", "turns", "turned",
    "boost", "boosts", "boosted", "dampen", "dampens", "dampened", "reduce", "reduces", "reduced",
    "prevent", "prevents", "prevented", "protect", "protects", "protected",
    "deflect", "deflects", "deflected", "divert", "diverts", "diverted",
    "scatter", "scatters", "scattered", "amplify", "amplifies", "amplified",
    "extract", "extracts", "extracted", "purify", "purifies", "purified",
    "stabilize", "stabilizes", "stabilized", "detect", "detects", "detected",
    "measure", "measures", "measured", "decode", "decodes", "decoded", "encode", "encodes", "encoded",
    "transform", "transforms", "transformed", "adopt", "adopts", "adopted",
    "cancel", "cancels", "canceled", "invert", "inverts", "inverted", "silence", "silences", "silenced",
    "steer", "steers", "steered", "channel", "channels", "channeled",
    "trigger", "triggers", "triggered", "enable", "enables", "enabled", "allow", "allows", "allowed",
    "avoid", "avoids", "avoided", "resist", "resists", "resisted",
    "reclaim", "reclaims", "reclaimed", "recover", "recovers", "recovered", "recycle", "recycles", "recycled",
    "keep", "keeps", "kept", "make", "makes", "made", "stop", "stops", "stopped",
    "build", "builds", "built", "create", "creates", "created", "form", "forms", "formed",
    "grow", "grows", "grew", "grown", "send", "sends", "sent", "reach", "reaches", "reached",
    "pass", "passes", "passed", "enter", "enters", "entered", "leave", "leaves", "left",
    "force", "forces", "forced", "cause", "causes", "caused", "spend", "spends", "spent",
    "waste", "wastes", "wasted", "twist", "twists", "twisted", "fold", "folds", "folded",
    "blend", "blends", "blended", "merge", "merges", "merged", "unlock", "unlocks", "unlocked",
    "lower", "lowers", "lowered", "raise", "raises", "raised",
    "increase", "increases", "increased", "decrease", "decreases", "decreased",
    "suspend", "suspends", "suspended", "nourish", "nourishes", "nourished", "propel", "propels", "propelled", "bathe", "bathes", "bathed",
}


def _extract_clean_english_tags(spec: dict[str, Any], max_tags: int = 12) -> list[str]:
    """Extract clean clause-scoped English noun-phrase tags with real verb/adverb filtering.

    - Blocks `-ly` adverbs (e.g. `automatically`, `rapidly`), standalone `-ing` participles,
      non-hyphenated `-ed` past verbs, verbs following auxiliaries (`does`/`can`/`will`/`to`),
      and an explicit scientific/explainer verb lexicon (`repair`, `cut`, `doubles`, `began`, `tested`, etc.).
    - Suppresses redundant standalone singletons when >= 4 strong compound tags already exist.
    """
    scenes = spec.get("scenes") or []
    total_scenes = len(scenes)
    clauses: list[tuple[int, list[str]]] = []
    all_toks: list[str] = []
    for sc_idx, sc in enumerate(scenes):
        for cl in re.split(r"[.,;:!?\n]+", str(sc.get("text") or "")):
            toks = [re.sub(r"[^A-Za-z0-9'-]", "", t) for t in cl.split()]
            toks = [t for t in toks if t]
            if toks:
                clauses.append((sc_idx, toks))
                all_toks.extend(toks)

    tags: list[str] = []
    seen: set[str] = set()
    used_words: set[str] = set()

    def _valid_en_noun(tok: str, prev_tok: str = "") -> bool:
        low = tok.lower()
        if len(low) < 3 or low in _EN_STOPWORDS or low in _EN_EXPLAINER_VERBS:
            return False
        if any(ch.isdigit() for ch in low):
            return False
        # Block -ly adverbs (automatically, rapidly, safely...) except whitelisted nouns
        if low.endswith("ly") and len(low) > 4 and low not in _EN_LY_NOUN_WHITELIST:
            return False
        # Block standalone -ing participles & -ed past-tense verbs (keep hyphenated compounds like self-healing, bio-engineered)
        if "-" not in low:
            if low.endswith("ing") and len(low) > 5 and low not in _EN_ING_NOUN_WHITELIST:
                return False
            if low.endswith("ed") and len(low) > 4:
                return False
        # Contextual verb guard: token immediately following an auxiliary or infinitive 'to'
        if prev_tok and prev_tok.lower() in _EN_AUX_TRIGGERS and "-" not in low:
            return False
        return True

    def _add(tag: str) -> None:
        key = tag.lower()
        if tag and key not in seen:
            seen.add(key)
            tags.append(tag)

    _VERB_SUFFIXES = ("ize", "ise", "ify", "ate", "ish")

    def _positional_verb_indices(toks: list[str]) -> set[int]:
        """Identify main-verb positions in 'How/Why do/does <NP> <VERB> <NP>' questions."""
        blocked: set[int] = set()
        if len(toks) < 5:
            return blocked
        w0, w1 = toks[0].lower(), toks[1].lower()
        if w0 not in ("how", "why") or w1 not in ("do", "does"):
            return blocked
        if w1 == "do":
            # Plural subject NP ends on a plural '-s' noun (indices 2..5); the immediately following
            # bare non-stopword token is structurally the main verb (e.g. 'winglets [slash] jet').
            for k in range(2, min(6, len(toks) - 1)):
                lk = toks[k].lower()
                if len(lk) >= 4 and lk.endswith("s") and not lk.endswith(("ss", "us", "is", "ous")):
                    nxt = toks[k + 1].lower()
                    if "-" not in nxt and nxt not in _EN_STOPWORDS and not nxt.endswith("ly"):
                        blocked.add(k + 1)
                    break
        else:
            # 'How/Why does <singular NP> <VERB> <NP>': check token right after a 1-3 word subject NP
            # when it has verbal morphology or sits right before an object noun/determiner.
            for k in range(3, min(6, len(toks) - 1)):
                cand = toks[k].lower()
                if "-" in cand or cand in _EN_STOPWORDS:
                    continue
                if cand.endswith(_VERB_SUFFIXES) or (
                    k >= 4 and toks[k + 1].lower() in ("a", "an", "the", "our", "its", "their")
                ):
                    blocked.add(k)
                    break
        return blocked

    _TECH_SUFFIXES = (
        "tion", "sion", "ment", "ity", "ism", "ics", "ogy", "sis",
        "ane", "ide", "ate", "ine", "ium", "mic", "tic", "cal",
    )
    _PURE_ADJECTIVES = {
        "crisp", "leafy", "safe", "fresh", "fine", "hot", "cold", "warm", "cool",
        "old", "older", "new", "big", "small", "tiny", "quiet", "loud", "good",
        "best", "modern", "early", "first", "last", "extra", "major", "minor",
        "simple", "real", "full", "pure", "dark", "deep", "high", "low", "long",
        "short", "fast", "slow", "hard", "soft", "empty", "endless", "reliable",
        "ordinary", "clean", "bright", "smooth", "sharp", "flat", "curved", "wide",
        "narrow", "thick", "thin", "heavy", "dry", "wet", "salty", "sweet", "strong",
        "weak", "dense", "raw", "wild", "steady", "predictable", "daily",
        "underwater", "submerged", "tidal", "coastal", "lunar", "solar", "urban",
        "rural", "marine", "aerial", "orbital", "thermal", "optical", "digital",
        "electric", "magnetic", "acoustic", "passive", "active", "static", "dynamic",
        "vertical", "horizontal", "indoor", "outdoor", "local", "global", "weekly",
        "annual", "seasonal", "rapid", "gentle", "shallow", "steep", "rigid",
        "hollow", "compact", "sparse", "faint", "silent", "audible", "visible",
        "portable", "durable", "flexible", "fragile", "elastic", "porous",
        "sterile", "toxic", "efficient", "effective", "clear", "vast", "calm",
    }
    _GENERIC_MODS = {
        "safe", "fresh", "hot", "old", "older", "new", "big", "small", "tiny",
        "quiet", "loud", "good", "best", "modern", "early", "first", "last",
        "extra", "major", "minor", "simple", "real", "full", "pure", "dark",
        "deep", "high", "low", "long", "short", "fast", "slow", "hard", "soft",
        "warm", "cool", "worldwide", "global", "ordinary", "everyday", "endless",
        "reliable",
    }

    def _compound_score(a: str, b: str, sc_idx: int) -> int:
        al, bl = a.lower(), b.lower()
        score = 0
        if bl in _EN_ING_NOUN_WHITELIST:
            score += 40
        elif al in _EN_ING_NOUN_WHITELIST:
            score += 22
        if (len(al) >= 7 and al.endswith(_TECH_SUFFIXES)) or (len(bl) >= 7 and bl.endswith(_TECH_SUFFIXES)):
            score += 15
        if sc_idx == 0 or (total_scenes > 1 and sc_idx == total_scenes - 1):
            score += 8
        if al in _GENERIC_MODS and bl in _GENERIC_MODS:
            score -= 15
        elif al in _GENERIC_MODS or bl in _GENERIC_MODS:
            score -= 5
        return score

    ranked_compounds: list[tuple[int, int, str]] = []
    comp_seen: set[str] = set()
    order_idx = 0
    for sc_idx, toks in clauses:
        pos_verbs = _positional_verb_indices(toks)
        i = 0
        while i + 1 < len(toks):
            if i in pos_verbs or (i + 1) in pos_verbs:
                i += 1
                continue
            prev = toks[i - 1] if i > 0 else ""
            a, b = toks[i], toks[i + 1]
            if _valid_en_noun(a, prev) and _valid_en_noun(b, a) and b.lower() not in _PURE_ADJECTIVES:
                tag_str = f"{a.capitalize()}_{b.capitalize()}"
                key = tag_str.lower()
                if key not in comp_seen:
                    comp_seen.add(key)
                    ranked_compounds.append((_compound_score(a, b, sc_idx), order_idx, tag_str))
                    order_idx += 1
                used_words.update((a.lower(), b.lower()))
                i += 2
                continue
            i += 1

    ranked_compounds.sort(key=lambda item: (-item[0], item[1]))
    for _sc, _ord, tag_str in ranked_compounds:
        _add(tag_str)

    # Singleton fallback ONLY when strong compounds are scarce (< 4), matching Arabic parity
    if len(tags) < 4:
        for idx, tok in enumerate(all_toks):
            if len(tags) >= 5:
                break
            prev = all_toks[idx - 1] if idx > 0 else ""
            if _valid_en_noun(tok, prev) and tok.lower() not in used_words:
                _add(tok.capitalize())

    for base_tag in ("HowItWorks", "Science", "Shorts"):
        _add(base_tag)

    return tags[:max_tags]


def build_publish_metadata(
    spec: dict[str, Any],
    timings: list[dict[str, Any]],
    total_duration: float,
    files: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build ready-to-publish metadata.json (title, description, clean bilingual tags, chapters)."""
    scenes = spec.get("scenes") or []
    scenes_by_id = {sc["id"]: sc for sc in scenes if isinstance(sc, dict) and "id" in sc}
    title = str(spec.get("title") or (scenes[0].get("title") if scenes else "") or "AgentCut Video").strip()
    lang = detect_language(" ".join(str(sc.get("text") or "") for sc in scenes), str(spec.get("language") or "auto"))

    chapters: list[dict[str, Any]] = []
    desc_lines: list[str] = []

    for tm in timings:
        sc = scenes_by_id.get(tm["id"], {})
        ch_title = str(sc.get("title") or sc.get("text") or tm["id"]).strip()
        start_s = float(tm.get("start", 0.0))
        chapters.append({
            "time": _fmt_chapter_ts(start_s),
            "seconds": round(start_s, 3),
            "scene_id": tm["id"],
            "title": ch_title,
        })
        txt = str(sc.get("text") or "").strip()
        if txt:
            desc_lines.append(txt)

    tags = _extract_clean_english_tags(spec, max_tags=12) if lang == "en" else _extract_clean_arabic_tags(spec, max_tags=12)
    chapters_block = "\n".join(f"{ch['time']} — {ch['title']}" for ch in chapters)
    ch_header = "Chapters:" if lang == "en" else "الفصول:"
    description = "\n".join(desc_lines) + (f"\n\n{ch_header}\n" + chapters_block if chapters_block else "")

    return {
        "schema": "agentcut.publish_metadata.v1",
        "language": lang,
        "title": title,
        "description": description,
        "tags": tags,
        "chapters": chapters,
        "duration": round(float(total_duration), 3),
        "brand_kit": spec.get("brand_kit", "tab_ezzay"),
        "scene_count": len(scenes),
        "files": dict(files or {}),
    }


def _fmt_srt_ts(sec: float) -> str:
    ms_total = max(0, int(round(sec * 1000)))
    h = ms_total // 3_600_000
    ms_total %= 3_600_000
    m = ms_total // 60_000
    ms_total %= 60_000
    s = ms_total // 1000
    ms = ms_total % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def normalize_srt_cues(
    raw_cues: list[dict[str, Any]],
    min_gap_sec: float = 0.01,
    min_duration_sec: float = 0.15,
) -> list[dict[str, Any]]:
    """Sequentially normalize SRT cues so no cue overlaps the next (j_cut-safe)."""
    if not raw_cues:
        return []
    ordered = sorted(
        (
            {
                "start": max(0.0, round(float(c["start"]), 3)),
                "end": max(0.0, round(float(c["end"]), 3)),
                "text": str(c["text"]).strip(),
            }
            for c in raw_cues
            if str(c.get("text", "")).strip()
        ),
        key=lambda c: (c["start"], c["end"]),
    )
    if not ordered:
        return []

    gap = max(0.01, float(min_gap_sec))
    min_dur = max(0.05, float(min_duration_sec))
    normalized: list[dict[str, Any]] = []

    for cue in ordered:
        s = cue["start"]
        e = max(s + min_dur, cue["end"])
        if normalized:
            prev = normalized[-1]
            max_prev_end = round(s - gap, 3)
            if prev["end"] > max_prev_end:
                if max_prev_end >= prev["start"] + min_dur:
                    prev["end"] = max_prev_end
                else:
                    prev["end"] = round(prev["start"] + min_dur, 3)
                    s = round(prev["end"] + gap, 3)
                    e = round(max(s + min_dur, e), 3)
        normalized.append({"start": round(s, 3), "end": round(e, 3), "text": cue["text"]})
    return normalized


def export_spec_srt(
    spec: dict[str, Any],
    timings: list[dict[str, Any]],
    output_srt: str,
    max_words_per_cue: int = 5,
    min_gap_sec: float = 0.01,
) -> tuple[bool, dict[str, Any]]:
    """Export a unified, balanced, overlap-free `.srt` subtitle file covering all scenes."""
    if not timings:
        return False, {"code": "EMPTY_TIMINGS", "message": "timings list is empty"}

    raw_cues: list[dict[str, Any]] = []
    scenes_by_id = {sc["id"]: sc for sc in (spec.get("scenes") or [])}

    for tm in timings:
        words = tm.get("words") or []
        if not words:
            sc = scenes_by_id.get(tm["id"], {})
            txt = str(sc.get("text") or "").strip()
            start_s = float(tm.get("audio_start", tm.get("start", 0.0)))
            end_s = start_s + max(0.5, float(tm.get("duration", 1.0)))
            words = even_word_timings(txt.split(), start_s, end_s)
        chunks = balance_caption_chunks(words, max_words_per_chunk=max_words_per_cue)
        for ch in chunks:
            if not ch:
                continue
            s = float(ch[0]["start"])
            e = max(s + 0.15, float(ch[-1]["end"]))
            line = " ".join(str(w["word"]) for w in ch).strip()
            if line:
                raw_cues.append({"start": s, "end": e, "text": line})

    norm_cues = normalize_srt_cues(raw_cues, min_gap_sec=min_gap_sec)
    cues_txt = [
        f"{idx}\n{_fmt_srt_ts(c['start'])} --> {_fmt_srt_ts(c['end'])}\n{c['text']}\n"
        for idx, c in enumerate(norm_cues, 1)
    ]
    srt_body = "\n".join(cues_txt)

    os.makedirs(os.path.dirname(os.path.abspath(output_srt)), exist_ok=True)
    with open(output_srt, "w", encoding="utf-8") as fh:
        fh.write(srt_body)
    return True, {"output": output_srt, "cues": len(norm_cues), "srt_preview": srt_body}


def autopilot_produce(
    script_text: str,
    output_mp4: str,
    work_dir: str | None = None,
    title: str = "",
    spec_id: str = "autopilot-video",
    brand_kit: str = "tab_ezzay",
    format_name: str = "vertical",
    voice: str | None = None,
    deepgram_api_key: str | None = None,
    strict_tts: bool = False,
    tts_provider: str = "auto",
    tts_rate: str = "+0%",
    audio_dir: str | None = None,
    with_soundscape: bool = False,
    music_preset: str = "documentary_drone",
    auto_heal: bool = False,
    capture_format: str = "jpeg",
    jpeg_quality: int = 92,
    preset: str = "fast",
    workers: int = 1,
    pipe_mode: bool = False,
    use_scene_cache: bool = True,
    export_srt: bool = True,
    export_otio: bool = False,
    publish_kit: bool = False,
    ab_hooks: bool = False,
    include_square: bool = False,
    language: str = "auto",
    wikimedia: bool = False,
) -> tuple[bool, dict[str, Any]]:
    """Run the full script -> polish -> spec -> optional auto-heal -> TTS/audio-dir -> alignment -> soundscape -> SRT/OTIO -> MP4 pipeline."""
    prov = str(tts_provider or "auto").strip().lower()
    if prov not in TTS_PROVIDERS:
        return False, {
            "code": "UNKNOWN_TTS_PROVIDER",
            "message": f"Unknown tts_provider {prov!r}; choose from {', '.join(TTS_PROVIDERS)}",
            "tts_mode": "failed",
        }

    polished = clean_spoken_text(script_text)
    if not polished:
        return False, {"code": "EMPTY_SCRIPT", "message": "script_text is empty after polishing"}

    if render_video is _DEFAULT_RENDER_VIDEO and not PLAYWRIGHT_AVAILABLE:
        return False, {
            "code": "PLAYWRIGHT_MISSING",
            "message": "Playwright is not installed; browser rendering cannot start. Install with: pip install playwright && playwright install chromium",
            "install_hint": "pip install playwright && playwright install chromium",
            "tts_mode": "skipped",
        }

    out_abs = os.path.abspath(output_mp4)
    out_stem = pathlib.Path(out_abs).with_suffix("")
    proj_dir = os.path.abspath(work_dir) if work_dir else str(out_stem.parent / f"{out_stem.name}_work")
    os.makedirs(proj_dir, exist_ok=True)

    spec = script_to_spec(
        polished,
        title=title,
        spec_id=spec_id,
        brand_kit=brand_kit,
        format_name=format_name,
        narration_pattern="s{index}.mp3",
        language=language,
    )

    wikimedia_report: dict[str, Any] | None = None
    if wikimedia:
        spec, wikimedia_report = resolve_spec_media(
            spec,
            base_dir=proj_dir,
            cache_dir=proj_dir,
            allow_network=True,
        )

    dg_key = deepgram_api_key or os.environ.get("DEEPGRAM_API_KEY") or None
    aligned_scenes = 0
    edge_tts_aligned_scenes = 0
    espeak_aligned_scenes = 0
    tts_modes_seen: set[str] = set()
    tts_fallback_scenes: list[str] = []
    tts_fallback_reasons: dict[str, str] = {}
    warnings: list[str] = []

    edge_short_circuit_reason: str | None = None
    for idx, sc in enumerate(spec["scenes"], 1):
        nar_path = os.path.join(proj_dir, sc["narration"])
        eff_prov = "espeak" if (prov == "auto" and edge_short_circuit_reason) else prov
        tts_res = synthesize_speech(
            sc["text"],
            nar_path,
            voice=voice,
            strict=strict_tts,
            provider=eff_prov,
            rate=tts_rate,
            audio_dir=audio_dir,
            scene_id=sc["id"],
            scene_index=idx,
        )
        short_circuited_scene = False
        if prov == "auto" and edge_short_circuit_reason and isinstance(tts_res, dict) and not tts_res.get("error"):
            tts_res["tts_mode"] = "espeak_fallback"
            tts_res["fallback"] = True
            tts_res["fallback_reason"] = edge_short_circuit_reason
            short_circuited_scene = True
        if isinstance(tts_res, dict) and tts_res.get("error"):
            return False, {
                "code": str(tts_res.get("code") or "TTS_FAILED"),
                "message": str(tts_res["error"]),
                "scene_id": sc["id"],
                "tts_provider": prov,
                "tts_mode": "failed",
                "tts_fallback_reason": tts_res.get("fallback_reason"),
            }

        is_fallback = bool(isinstance(tts_res, dict) and tts_res.get("fallback"))
        mode = str(tts_res.get("tts_mode") or ("offline_fallback" if is_fallback else prov)) if isinstance(tts_res, dict) else "unknown"
        tts_modes_seen.add(mode)
        if is_fallback:
            reason = str(tts_res.get("fallback_reason") or "edge_tts_unavailable")
            tts_fallback_scenes.append(sc["id"])
            tts_fallback_reasons[sc["id"]] = reason
            if mode == "espeak_fallback":
                if not short_circuited_scene:
                    if prov == "auto" and not edge_short_circuit_reason:
                        edge_short_circuit_reason = reason
                    warn_msg = (
                        f"TTS fallback active: edge-tts failed ({reason}); synthesized local espeak speech "
                        f"for scene {sc['id']} and short-circuited remaining scenes to espeak. "
                        f"Use --strict-tts to abort on TTS failures."
                    )
                    warnings.append(warn_msg)
                    sys.stderr.write(f"[AgentCut WARNING] {warn_msg}\n")
            else:
                warn_msg = (
                    f"TTS fallback active for scene {sc['id']}: generated offline procedural tone "
                    f"instead of neural speech ({reason}). Use --strict-tts to abort on TTS failures."
                )
                warnings.append(warn_msg)
                sys.stderr.write(f"[AgentCut WARNING] {warn_msg}\n")

        if isinstance(tts_res, dict) and tts_res.get("audio_path") and os.path.isfile(tts_res["audio_path"]):
            sc["narration"] = os.path.relpath(tts_res["audio_path"], proj_dir)
            nar_path = tts_res["audio_path"]

        scene_aligned = False
        if dg_key and os.path.isfile(nar_path) and not is_fallback:
            try:
                al = align_scene_audio(
                    sc["text"],
                    audio_path=nar_path,
                    provider="deepgram",
                    api_key=dg_key,
                    language=str(spec.get("language") or "ar"),
                )
                wt = al.get("word_timings") or []
                if wt:
                    words_file = f"{sc['id']}.words.json"
                    with open(os.path.join(proj_dir, words_file), "w", encoding="utf-8") as wfh:
                        json.dump({"words": wt}, wfh, ensure_ascii=False, indent=2)
                    sc["words"] = words_file
                    aligned_scenes += 1
                    scene_aligned = True
            except Exception:  # noqa: BLE001
                pass

        if not scene_aligned and (not is_fallback or mode == "espeak_fallback") and isinstance(tts_res, dict):
            edge_wt = tts_res.get("word_timings") or []
            if edge_wt:
                words_file = f"{sc['id']}.words.json"
                with open(os.path.join(proj_dir, words_file), "w", encoding="utf-8") as wfh:
                    json.dump({"words": edge_wt}, wfh, ensure_ascii=False, indent=2)
                sc["words"] = words_file
                if mode in ("espeak", "espeak_fallback"):
                    espeak_aligned_scenes += 1
                else:
                    edge_tts_aligned_scenes += 1

    if len(tts_modes_seen) == 1:
        overall_tts_mode = next(iter(tts_modes_seen))
    elif tts_modes_seen:
        overall_tts_mode = "mixed"
    else:
        overall_tts_mode = "unknown"
    if tts_modes_seen:
        print(f"[AgentCut TTS] tts_mode={overall_tts_mode}", file=sys.stderr)
        if "offline_fallback" in tts_modes_seen:
            print(
                f"[AgentCut AUDIO WARNING] tts_mode={overall_tts_mode} (synthesized sine tones, NO speech!). "
                "Install espeak-ng or pass --strict-tts to abort on TTS fallback.",
                file=sys.stderr,
            )

    if aligned_scenes > 0:
        alignment_mode = "deepgram"
    elif edge_tts_aligned_scenes > 0:
        alignment_mode = "edge_tts"
    elif espeak_aligned_scenes > 0:
        alignment_mode = "espeak_weighted"
    else:
        alignment_mode = "balanced_fallback"

    auto_heal_report: dict[str, Any] | None = None
    if auto_heal:
        spec, auto_heal_report = auto_heal_spec(spec, base_dir=proj_dir)

    timings, total, terrors = compute_scene_timings(spec, proj_dir)
    if terrors:
        return False, {"code": "TIMING_FAILED", "message": "; ".join(terrors)}

    soundscape_info: dict[str, Any] | None = None
    if with_soundscape:
        bed_path = os.path.join(proj_dir, "soundscape_bed.wav")
        ok_bed, bed_info = generate_ambient_music_bed(
            bed_path,
            duration=max(3.0, float(total) + 1.0),
            preset=music_preset,
        )
        if ok_bed and os.path.isfile(bed_path):
            spec["music"] = os.path.relpath(bed_path, proj_dir)
            spec["duck_music"] = True
            spec["auto_sfx"] = True
            spec["beat_sync_sfx"] = True
            soundscape_info = {"music_bed": bed_path, "preset": music_preset, "ducking": True, "auto_sfx": True}
        else:
            warn_sc = f"Soundscape music bed generation failed: {bed_info}"
            warnings.append(warn_sc)
            sys.stderr.write(f"[AgentCut WARNING] {warn_sc}\n")

    spec_path = str(out_stem) + ".spec.json"
    with open(spec_path, "w", encoding="utf-8") as sfh:
        json.dump(spec, sfh, ensure_ascii=False, indent=2)

    srt_path: str | None = None
    if export_srt:
        srt_out = str(out_stem) + ".srt"
        ok_srt, _ = export_spec_srt(spec, timings, srt_out)
        if ok_srt:
            srt_path = srt_out

    ok_r, info = render_video(
        spec,
        out_abs,
        base_dir=proj_dir,
        capture_format=capture_format,
        jpeg_quality=jpeg_quality,
        preset=preset,
        workers=workers,
        pipe_mode=pipe_mode,
        use_scene_cache=use_scene_cache,
    )
    if not ok_r:
        return False, info

    audio_loudness_audit: dict[str, Any] | None = None
    if with_soundscape and os.path.isfile(out_abs):
        lufs_res = audit_audio_mix(out_abs)
        audio_loudness_audit = lufs_res if isinstance(lufs_res, dict) else {"ok": bool(lufs_res)}

    otio_path: str | None = None
    if export_otio or publish_kit:
        otio_out = str(out_stem) + ".otio"
        ok_o, _ = export_otio_timeline(spec, timings, otio_out, video_path=out_abs, base_dir=proj_dir)
        if ok_o:
            otio_path = otio_out

    publish_kit_info: dict[str, Any] | None = None
    if publish_kit:
        kit_dir = str(out_stem) + "_publish_kit"
        os.makedirs(kit_dir, exist_ok=True)
        vert_mp4 = os.path.join(kit_dir, "vertical_9x16.mp4")
        land_mp4 = os.path.join(kit_dir, "landscape_16x9.mp4")

        # Vertical 9:16
        if str(format_name).lower() in ("vertical", "reel") and os.path.isfile(out_abs):
            shutil.copy2(out_abs, vert_mp4)
        else:
            v_spec = copy.deepcopy(spec)
            v_spec["format"] = "vertical"
            v_spec["target_duration"] = round(float(total), 3)
            v_spec.pop("width", None)
            v_spec.pop("height", None)
            render_video(
                v_spec, vert_mp4, base_dir=proj_dir,
                capture_format=capture_format, jpeg_quality=jpeg_quality,
                preset=preset, workers=workers, pipe_mode=pipe_mode,
                use_scene_cache=use_scene_cache,
            )

        # Landscape 16:9
        if str(format_name).lower() in ("landscape", "explainer", "youtube") and os.path.isfile(out_abs):
            shutil.copy2(out_abs, land_mp4)
        else:
            l_spec = copy.deepcopy(spec)
            l_spec["format"] = "landscape"
            l_spec["target_duration"] = round(float(total), 3)
            l_spec.pop("width", None)
            l_spec.pop("height", None)
            ok_l, info_l = render_video(
                l_spec, land_mp4, base_dir=proj_dir,
                capture_format=capture_format, jpeg_quality=jpeg_quality,
                preset=preset, workers=workers, pipe_mode=pipe_mode,
                use_scene_cache=use_scene_cache,
            )
            if not ok_l:
                warnings.append(f"Landscape 16:9 render in publish_kit failed: {info_l}")

        # Optional Square 1:1 (1080x1080) render for social feeds
        square_mp4 = os.path.join(kit_dir, "square_1x1.mp4")
        if include_square:
            if str(format_name).lower() == "square" and os.path.isfile(out_abs):
                shutil.copy2(out_abs, square_mp4)
            else:
                s_spec = copy.deepcopy(spec)
                s_spec["format"] = "square"
                s_spec["target_duration"] = round(float(total), 3)
                s_spec.pop("width", None)
                s_spec.pop("height", None)
                ok_sq, info_sq = render_video(
                    s_spec, square_mp4, base_dir=proj_dir,
                    capture_format=capture_format, jpeg_quality=jpeg_quality,
                    preset=preset, workers=workers, pipe_mode=pipe_mode,
                    use_scene_cache=use_scene_cache,
                )
                if not ok_sq:
                    warnings.append(f"Square 1:1 render in publish_kit failed: {info_sq}")

        # Thumbnail PNG (falls back to HTML if Playwright absent)
        thumb_png = os.path.join(kit_dir, "thumbnail.png")
        ok_th, _th_info = render_thumbnail_png(spec, thumb_png, format_name="landscape")
        thumb_html: str | None = None
        if not ok_th:
            thumb_html = os.path.join(kit_dir, "thumbnail.html")
            with open(thumb_html, "w", encoding="utf-8") as tfh:
                tfh.write(render_thumbnail_html(spec, format_name="landscape", embed_font=False))

        # Copy SRT, OTIO, and spec.json into publish_kit
        kit_srt = os.path.join(kit_dir, "subtitles.srt")
        if srt_path and os.path.isfile(srt_path):
            shutil.copy2(srt_path, kit_srt)
        else:
            export_spec_srt(spec, timings, kit_srt)

        kit_otio = os.path.join(kit_dir, "timeline.otio")
        if otio_path and os.path.isfile(otio_path):
            shutil.copy2(otio_path, kit_otio)

        kit_spec = os.path.join(kit_dir, "spec.json")
        shutil.copy2(spec_path, kit_spec)

        # Optional visual contact sheet PNG inside publish_kit
        kit_contact = os.path.join(kit_dir, "contact_sheet.png")
        contact_ok = False
        if os.path.isfile(vert_mp4):
            try:
                contact_ok, _ = render_contact_sheet(vert_mp4, kit_contact, cols=3, rows=2)
            except Exception:  # noqa: BLE001
                contact_ok = False

        ab_hooks_info: dict[str, Any] | None = None
        if ab_hooks and len(spec.get("scenes") or []) >= 2:
            hook_a_mp4 = os.path.join(kit_dir, "hook_a_vertical.mp4")
            hook_b_mp4 = os.path.join(kit_dir, "hook_b_vertical.mp4")
            if os.path.isfile(vert_mp4):
                shutil.copy2(vert_mp4, hook_a_mp4)
            s0 = spec["scenes"][0]
            alt_title = (
                f"Wait — {s0.get('title', '')}"
                if spec.get("language") == "en"
                else f"هل تعلم؟ {s0.get('title', '')}"
            ).strip()
            ok_ab, ab_res = generate_hook_ab_variants(
                spec,
                variants=[
                    {"name": "hook_a", "updates": {}},
                    {"name": "hook_b", "updates": {"title": alt_title, "layout": "scale"}},
                ],
            )
            b_spec = None
            reused_ids = [s["id"] for s in spec["scenes"][1:]]
            if ok_ab and isinstance(ab_res, dict):
                vlist = ab_res.get("variants") or []
                if len(vlist) >= 2:
                    b_spec = vlist[1].get("spec")
                    reused_ids = vlist[1].get("unchanged_scenes") or reused_ids
            if b_spec is None:
                b_spec = copy.deepcopy(spec)
                b_spec["scenes"][0]["title"] = alt_title
            b_spec["format"] = "vertical"
            b_spec["target_duration"] = round(float(total), 3)
            b_spec.pop("width", None)
            b_spec.pop("height", None)
            ok_hb, info_hb = render_video(
                b_spec,
                hook_b_mp4,
                base_dir=proj_dir,
                capture_format=capture_format,
                jpeg_quality=jpeg_quality,
                preset=preset,
                workers=workers,
                pipe_mode=pipe_mode,
                use_scene_cache=True,
            )
            ab_hooks_info = {
                "hook_a_mp4": hook_a_mp4 if os.path.isfile(hook_a_mp4) else None,
                "hook_b_mp4": hook_b_mp4 if ok_hb and os.path.isfile(hook_b_mp4) else None,
                "hook_b_title": alt_title,
                "reused_scenes": reused_ids,
                "hook_b_cache_hits": info_hb.get("cache_hits") if isinstance(info_hb, dict) else None,
            }

        kit_bundle = os.path.join(kit_dir, "project.bundle.zip")
        meta_path = os.path.join(kit_dir, "metadata.json")
        kit_files = {
            "vertical_mp4": vert_mp4 if os.path.isfile(vert_mp4) else None,
            "landscape_mp4": land_mp4 if os.path.isfile(land_mp4) else None,
            "square_mp4": square_mp4 if include_square and os.path.isfile(square_mp4) else None,
            "thumbnail_png": thumb_png if os.path.isfile(thumb_png) else None,
            "thumbnail_html": thumb_html,
            "contact_sheet_png": kit_contact if contact_ok and os.path.isfile(kit_contact) else None,
            "srt": kit_srt if os.path.isfile(kit_srt) else None,
            "otio": kit_otio if os.path.isfile(kit_otio) else None,
            "spec_json": kit_spec,
            "metadata_json": meta_path,
            "bundle_zip": kit_bundle,
            "bundle_missing_assets": [],
            "ab_hooks": ab_hooks_info,
        }
        meta_obj = build_publish_metadata(spec, timings, total, files=kit_files)
        meta_obj["include_square"] = bool(include_square)
        meta_obj["tts_mode"] = overall_tts_mode
        with open(meta_path, "w", encoding="utf-8") as mfh:
            json.dump(meta_obj, mfh, ensure_ascii=False, indent=2)

        # Full-asset portable project bundle containing ALL 6+ publish_kit exports & all audio assets
        ok_bdl, bdl_info = export_project_bundle(
            spec,
            kit_bundle,
            base_dir=proj_dir,
            video_path=vert_mp4 if os.path.isfile(vert_mp4) else None,
            srt_path=kit_srt if os.path.isfile(kit_srt) else None,
            otio_path=kit_otio if os.path.isfile(kit_otio) else None,
            extra_exports={
                "landscape_video": land_mp4 if os.path.isfile(land_mp4) else None,
                "square_video": square_mp4 if include_square and os.path.isfile(square_mp4) else None,
                "thumbnail": thumb_png if os.path.isfile(thumb_png) else thumb_html,
                "metadata": meta_path if os.path.isfile(meta_path) else None,
                "contact_sheet": kit_contact if contact_ok and os.path.isfile(kit_contact) else None,
            },
        )
        kit_files["bundle_zip"] = kit_bundle if ok_bdl and os.path.isfile(kit_bundle) else None
        kit_files["bundle_missing_assets"] = bdl_info.get("missing_assets", []) if ok_bdl else None
        publish_kit_info = {
            "dir": kit_dir,
            "metadata_path": meta_path,
            "files": kit_files,
        }

    first_reason = next(iter(tts_fallback_reasons.values()), None)
    return True, {
        **info,
        "spec_path": spec_path,
        "work_dir": proj_dir,
        "srt_path": srt_path,
        "otio_path": otio_path,
        "publish_kit": publish_kit_info,
        "tts_provider": prov,
        "tts_mode": overall_tts_mode,
        "tts_fallback_scenes": tts_fallback_scenes,
        "tts_fallback_reason": first_reason,
        "tts_fallback_reasons": tts_fallback_reasons,
        "warnings": warnings,
        "deepgram_aligned_scenes": aligned_scenes,
        "edge_tts_aligned_scenes": edge_tts_aligned_scenes,
        "espeak_aligned_scenes": espeak_aligned_scenes,
        "alignment_mode": alignment_mode,
        "auto_heal": auto_heal_report,
        "soundscape": soundscape_info,
        "audio_loudness_audit": audio_loudness_audit,
        "wikimedia": wikimedia_report,
        "duration": total,
    }
