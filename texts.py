# Tugmalar tartibi: keys bilan bir xil
KEYS = ["music", "video", "search", "shazam", "fav", "history", "qr", "lang", "help"]

BUTTONS = {
    "uz": ["🎵 Musiqa", "🎬 Video", "🔎 Qo'shiq qidirish", "🎧 Qo'shiqni aniqlash",
           "⭐ Sevimlilar", "📥 Tarix", "📱 QR kod", "🌐 Til", "ℹ️ Yordam"],
    "ru": ["🎵 Музыка", "🎬 Видео", "🔎 Поиск песни", "🎧 Распознать песню",
           "⭐ Избранное", "📥 История", "📱 QR код", "🌐 Язык", "ℹ️ Помощь"],
    "en": ["🎵 Music", "🎬 Video", "🔎 Search song", "🎧 Recognize song",
           "⭐ Favorites", "📥 History", "📱 QR code", "🌐 Language", "ℹ️ Help"],
}

T = {
    "uz": {"start": "Salom! Menyudan tanlang.", "music": "Havola yuboring, MP3 qilib beraman.",
           "video": "Video havolasini yuboring.", "search": "Qo'shiq nomini yozing.",
           "shazam": "Ovozli xabar, audio yoki video yuboring.", "qr": "QR kod uchun matn yuboring.",
           "wait": "⏳ Kuting...", "error": "❌ Bajarib bo'lmadi.", "empty": "Hozircha bo'sh.",
           "choose": "Tanlang:", "saved": "⭐ Saqlandi", "bad": "Faqat YouTube, Instagram, TikTok.",
           "big": "Fayl 20 MB dan kichik bo'lsin.",
           "help": "Havola yuboring yoki menyudan bo'lim tanlang."},
    "ru": {"start": "Привет! Выберите в меню.", "music": "Отправьте ссылку, пришлю MP3.",
           "video": "Отправьте ссылку на видео.", "search": "Напишите название песни.",
           "shazam": "Отправьте голосовое, аудио или видео.", "qr": "Отправьте текст для QR кода.",
           "wait": "⏳ Подождите...", "error": "❌ Не получилось.", "empty": "Пока пусто.",
           "choose": "Выберите:", "saved": "⭐ Сохранено", "bad": "Только YouTube, Instagram, TikTok.",
           "big": "Файл должен быть меньше 20 МБ.",
           "help": "Отправьте ссылку или выберите раздел в меню."},
    "en": {"start": "Hi! Choose from the menu.", "music": "Send a link, I will return MP3.",
           "video": "Send a video link.", "search": "Type a song name.",
           "shazam": "Send a voice message, audio or video.", "qr": "Send text for the QR code.",
           "wait": "⏳ Please wait...", "error": "❌ Failed.", "empty": "Nothing here yet.",
           "choose": "Choose:", "saved": "⭐ Saved", "bad": "Only YouTube, Instagram, TikTok.",
           "big": "The file must be under 20 MB.",
           "help": "Send a link or pick a section from the menu."},
}

# tugma matni -> kalit (barcha tillar)
ACTIONS = {label: key for labels in BUTTONS.values() for key, label in zip(KEYS, labels)}
