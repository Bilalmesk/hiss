"""Interface text, in English and in Arabic.

Arabic is not a translation pass bolted on at the end here: the labels, the
font stack and the layout direction are chosen for it from the start, because
that is the language Hiss has to be good at.
"""

from __future__ import annotations

STRINGS = {
    "en": {
        "settings": "Settings",
        "do_it": "Do it",
        "action_placeholder": "focus Notepad   ·   open notepad   ·   read   ·   click Save   ·   type hello",
        "ears": "Ears",
        "ears_ar": "أذن",
        "screen": "Screen",
        "screen_ar": "شاشة",
        "room": "Room",
        "room_ar": "غرفة",
        "transcript_empty": "Listening. Speak and the words appear here.",
        "screen_empty": "no window read yet",
        "room_empty": "no camera frame yet",
        "listening": "listening",
        "speaking": "hearing you",
        "hearing": "hearing you",
        "thinking": "writing it down",
        "stopped": "stopped",
        "no_controls": "this window exposes no named controls",
        "language": "language",
        "local": "local only",
        "words": "words",
        "word": "word",
        "fps": "fps",
        "objects": "objects",
        "controls": "controls",
    },
    "ar": {
        "settings": "الإعدادات",
        "do_it": "نفّذ",
        "action_placeholder": "ركّز على Notepad   ·   افتح notepad   ·   اقرأ   ·   اضغط على Save   ·   اكتب مرحبا",
        "ears": "الأذن",
        "ears_ar": "Ears",
        "screen": "الشاشة",
        "screen_ar": "Screen",
        "room": "الغرفة",
        "room_ar": "Room",
        "transcript_empty": "أسمع. تكلم وستظهر الكلمات هنا.",
        "screen_empty": "لم تُقرأ نافذة بعد",
        "room_empty": "لا توجد صورة من الكاميرا بعد",
        "listening": "أسمع",
        "speaking": "أسمعك",
        "hearing": "أسمعك",
        "thinking": "أكتب",
        "stopped": "متوقف",
        "no_controls": "هذه النافذة لا تعرض عناصر باسم",
        "language": "اللغة",
        "local": "محلي فقط",
        "words": "كلمة",
        "word": "كلمة",
        "fps": "إطار/ث",
        "objects": "جسم",
        "controls": "عنصر",
    },
}


def pick(lang: str | None) -> str:
    if lang in STRINGS:
        return lang
    import locale

    try:
        code = (locale.getlocale()[0] or "").lower()
    except Exception:
        code = ""
    return "ar" if code.startswith("ar") else "en"


class Text:
    def __init__(self, lang: str):
        self.lang = lang
        self.table = STRINGS[lang]

    def __getitem__(self, key: str) -> str:
        return self.table.get(key, key)

    def get(self, key: str, default: str | None = None) -> str:
        return self.table.get(key, default if default is not None else key)

    @property
    def rtl(self) -> bool:
        return self.lang == "ar"
