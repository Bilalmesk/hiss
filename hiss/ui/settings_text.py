"""The settings window, in his two languages.

It is the surface he reaches for first when something is wrong, so it is the
worst place in the app to be in a language he did not choose. The keys here are
the window's own words; the model names, their sizes, their licences and the
notes that come from the model catalogue stay as they are, because those are
data about the thing rather than sentences about it.
"""

from __future__ import annotations

SETTINGS = {
    "en": {
        "window": "Settings",
        "title": "Settings",
        "tab_ears": "Ears",
        "tab_models": "Models",
        "tab_devices": "Devices",
        "tab_remote": "Remote",
        # ears
        "model": "Model",
        "engine": "Engine",
        "engine_auto": "the engine the model needs",
        "engine_auto_short": "Automatic",
        "engine_whisper_short": "Whisper",
        "engine_midad_short": "Midad",
        "engine_whisper": "Whisper, built in (faster-whisper)",
        "engine_midad": "Midad's Arabic engine (transcribe-cli)",
        "language": "Language",
        "wake": "Wake word",
        "wake_box": "Only answer sentences that start with حس",
        "hotwords": "Words it should hear",
        "hotwords_count": "{count} words, one per line, each one biasing the transcription towards his names and projects.",
        "hotwords_scrolls": " The list scrolls: it is longer than the box.",
        "fetched_on_first_use": "will be fetched on first use",
        "calibrate": "Calibrate from a recording...",
        "calibrate_hint": (
            "Say حس three times at the start, each on its own, then talk normally for ten or twenty "
            "seconds. On the microphone you will actually use. Nothing of the recording is kept."
        ),
        "calibrate_audio": "A recording of his name",
        "calibrate_audio_filter": "Audio (*.wav *.m4a *.mp3 *.ogg *.flac)",
        "calibrating": "measuring the recording...",
        "calibrated": (
            "{caught} of {total} sayings of the name caught, {false} false wakes in {others} other "
            "utterances. Threshold {threshold}, with the worst name at {worst} and the nearest other "
            "at {nearest}."
        ),
        "calibrated_badly": (
            "{caught} of {total} caught, {false} false wakes. The line is not clean on this recording: "
            "record again somewhere quieter, or say the name more clearly."
        ),
        "calibrate_failed": "could not calibrate: {error}",
        "engine_ready": "Engine ready: ",
        "engine_missing": "Engine missing: ",
        # models
        "col_model": "Model",
        "col_size": "Size",
        "col_licence": "Licence",
        "col_disk": "On disk",
        "download": "Download",
        "remove": "Remove",
        "open_folder": "Open folder",
        "models_note": (
            "Models are fetched from the addresses in hiss/engines.py and land in the folder above. "
            "Nothing is downloaded until you press Download or choose a model that is not there yet."
        ),
        "already_here": "{name} is already here: {path}",
        "from_whisper": "{name} comes from the whisper package, not from a download: choose it and it fetches itself.",
        "fetching": "fetching {name}...",
        "fetching_pct": "{name}: {pct}% · {detail}",
        "is_here": "{name} is here: {path}",
        "not_on_machine": "{name} is not on this machine, so there is nothing to remove.",
        "removed": "removed {path}",
        "could_not_remove": "could not remove {path}: {error}",
        "ready": "ready",
        "not_downloaded": "not downloaded",
        "ready_in_cache": "ready (in the whisper cache)",
        # devices
        "microphone": "Microphone",
        "system_default": "System default",
        "camera": "Camera",
        "camera_n": "Camera {index}",
        "file": "File...",
        "open": "Open",
        "models_folder": "Models folder",
        "camera_file": "Camera file",
        "video_files": "Video (*.mp4 *.mkv *.mov *.avi)",
        # remote
        "base_url": "Base URL",
        "key": "Key",
        "test": "Test",
        "stored": "stored: {mask}",
        "paste_key": "paste the key here",
        "model_placeholder": "the model name the provider uses",
        "remote_ears": "Transcribe through this model instead of the local one",
        "remote_eyes": "Let this model look at a camera or screen frame when asked",
        "no_key": "No key means nothing is sent anywhere.",
        "no_key_yet": "no key yet: nothing is sent anywhere until one is saved",
        "sending": "sending one small request...",
        "save": "Save",
        "cancel": "Cancel",
    },
    "ar": {
        "window": "الإعدادات",
        "title": "الإعدادات",
        "tab_ears": "الأذن",
        "tab_models": "النماذج",
        "tab_devices": "الأجهزة",
        "tab_remote": "الخدمة الخارجية",
        # ears
        "model": "النموذج",
        "engine": "المحرك",
        "engine_auto": "المحرك الذي يحتاجه النموذج",
        "engine_auto_short": "تلقائي",
        "engine_whisper_short": "ويسبر",
        "engine_midad_short": "مداد",
        "engine_whisper": "ويسبر، مدمج (faster-whisper)",
        "engine_midad": "محرك مداد العربي (transcribe-cli)",
        "language": "اللغة",
        "wake": "كلمة التنبيه",
        "wake_box": "لا تجب إلا الجمل التي تبدأ بـ حس",
        "hotwords": "كلمات يجب أن يسمعها",
        "hotwords_count": "{count} كلمة، كلمة في كل سطر، كل واحدة تميل بالتفريغ نحو أسمائه ومشاريعه.",
        "hotwords_scrolls": " القائمة تتحرك: أطول من الصندوق.",
        "fetched_on_first_use": "سيُجلب عند أول استخدام",
        "calibrate": "عاير من تسجيل...",
        "calibrate_hint": (
            "قل حس ثلاث مرات في البداية، كل مرة وحدها، ثم تكلم عاديًا عشرين ثانية. "
            "على الميكروفون الذي ستستعمله فعلًا. لا يُحفظ شيء من التسجيل."
        ),
        "calibrate_audio": "تسجيل فيه الاسم",
        "calibrate_audio_filter": "صوت (*.wav *.m4a *.mp3 *.ogg *.flac)",
        "calibrating": "أقيس التسجيل...",
        "calibrated": (
            "أمسكت {caught} من {total} لفظات للاسم، و{false} إنذارًا خاطئًا في {others} جملة أخرى. "
            "الحد {threshold}، وأضعف لفظة عند {worst} وأقرب جملة أخرى عند {nearest}."
        ),
        "calibrated_badly": (
            "أمسكت {caught} من {total}، و{false} إنذارًا خاطئًا. الحد غير نظيف على هذا التسجيل: "
            "سجّل مرة أخرى في مكان أهدأ، أو قل الاسم أوضح."
        ),
        "calibrate_failed": "لم أستطع المعايرة: {error}",
        "engine_ready": "المحرك جاهز: ",
        "engine_missing": "المحرك غير موجود: ",
        # models
        "col_model": "النموذج",
        "col_size": "الحجم",
        "col_licence": "الرخصة",
        "col_disk": "على القرص",
        "download": "نزّل",
        "remove": "احذف",
        "open_folder": "افتح المجلد",
        "models_note": (
            "تُجلب النماذج من العناوين في hiss/engines.py وتُحفظ في المجلد أعلاه. "
            "لا يُنزَّل شيء حتى تضغط نزّل أو تختار نموذجًا غير موجود بعد."
        ),
        "already_here": "{name} موجود أصلًا: {path}",
        "from_whisper": "{name} يأتي مع حزمة ويسبر لا من تنزيل: اختره فيجلبه بنفسه.",
        "fetching": "أنزّل {name}...",
        "fetching_pct": "{name}: {pct}% · {detail}",
        "is_here": "{name} هنا: {path}",
        "not_on_machine": "{name} ليس على هذا الجهاز، فلا شيء لأحذفه.",
        "removed": "حذفت {path}",
        "could_not_remove": "لم أستطع حذف {path}: {error}",
        "ready": "جاهز",
        "not_downloaded": "غير منزّل",
        "ready_in_cache": "جاهز (في ذاكرة ويسبر)",
        # devices
        "microphone": "الميكروفون",
        "system_default": "افتراضي النظام",
        "camera": "الكاميرا",
        "camera_n": "كاميرا {index}",
        "file": "ملف...",
        "open": "افتح",
        "models_folder": "مجلد النماذج",
        "camera_file": "ملف الكاميرا",
        "video_files": "فيديو (*.mp4 *.mkv *.mov *.avi)",
        # remote
        "base_url": "العنوان",
        "key": "المفتاح",
        "test": "اختبر",
        "stored": "محفوظ: {mask}",
        "paste_key": "الصق المفتاح هنا",
        "model_placeholder": "اسم النموذج عند المزود",
        # Not فرّغ: emptying a container is not sending audio anywhere, and a
        # reader would take it as the audio being thrown away.
        "remote_ears": "يُرسَل الصوت إلى هذا النموذج بدل النموذج المحلي",
        "remote_eyes": "دع هذا النموذج ينظر إلى إطار من الكاميرا أو الشاشة إذا طُلب",
        "no_key": "بلا مفتاح، لا يُرسَل شيء إلى أي مكان.",
        "no_key_yet": "بلا مفتاح بعد: لا يُرسَل شيء حتى يُحفظ واحد",
        "sending": "أرسل طلبًا صغيرًا...",
        "save": "احفظ",
        "cancel": "إلغاء",
    },
}

# The sentence that has to come with a remote provider, in both languages. It is
# the one line in this window that is a promise rather than a setting.
NOTICE = {
    "en": (
        "Anything sent to a remote model leaves this computer. The audio and the frames go to the "
        "address above, under the key above, and what that provider does with them is theirs to decide."
    ),
    "ar": (
        "كل ما يُرسل إلى نموذج خارجي يخرج من هذا الجهاز. الصوت والإطارات تذهب إلى العنوان أعلاه، "
        "بالمفتاح أعلاه، وما يفعله المزود بها قرار يخصه."
    ),
}


class SettingsText:
    """The window's words, in one language, with a fallback that never hides a gap."""

    def __init__(self, lang: str = "en"):
        self.lang = lang if lang in SETTINGS else "en"
        self.table = SETTINGS[self.lang]

    def __getitem__(self, key: str) -> str:
        value = self.table.get(key)
        if value is None:
            value = SETTINGS["en"].get(key, key)
        return value

    def get(self, key: str, default: str | None = None) -> str:
        return self.table.get(key, default if default is not None else self[key])

    def fill(self, key: str, **fields) -> str:
        template = self[key]
        try:
            return template.format(**fields)
        except (KeyError, IndexError):
            return template

    @property
    def notice(self) -> str:
        return NOTICE.get(self.lang, NOTICE["en"])

    @property
    def rtl(self) -> bool:
        return self.lang == "ar"
