# Бот для генерации чеков

Telegram-бот генерирует чеки по шаблонам скриншотов. Поддерживает личные чаты, историю генераций, ручной ввод и OCR.

## Установка

```bash
cd /root/bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Также нужен системный `tesseract` с русским языком (`rus`) и шрифты, указанные в `.env`. Для работы достаточно хотя бы одной полной пары шаблонов: `number.jpg` + `number_details.jpg` или `qr.jpg` + `qr_details.jpg`. Недоступный режим просто не показывается в меню.

Для Alpine/Acode:

```bash
apk add tesseract-ocr tesseract-ocr-data-rus tesseract-ocr-data-eng
```

После установки проверить:

```bash
which tesseract
tesseract --list-langs
```

Ожидаемые пути в этом окружении:

- бинарник: `/usr/bin/tesseract`
- языковые данные: `/usr/share/tessdata/`

Для Termux:

```bash
pkg install tesseract tesseract-data-rus tesseract-data-eng
```

Там пути обычно `/data/data/com.termux/files/usr/bin/tesseract` и `/data/data/com.termux/files/usr/share/tessdata/`. Бот определяет `tesseract` через `PATH`, а пути можно явно задать через `TESSERACT_CMD` и `TESSDATA_PREFIX` в `.env`.

Скопируйте `.env.example` в `.env` и заполните `BOT_TOKEN`. Пути к шаблонам, шрифтам и базе можно переопределить в `.env`.

Запуск:

```bash
python bot.py
```

Тесты:

```bash
python -m unittest discover -s tests -v
```

## Универсальная разметка

Раньше координаты, размеры шрифтов, навбар и отступы были жёстко прописаны под один шаблон `1080×2340`. Теперь разметка хранится в JSON-профиле:

- `layouts/default.json` — эталонная разметка для шаблонов `1080×2340`;
- `LAYOUT_DIR` — директория с профилями (по умолчанию `layouts`);
- `LAYOUT_PROFILE` — имя профиля без `.json` (по умолчанию `default`).

При генерации ширина конкретного шаблона сравнивается с `reference_width` профиля:

```text
scale = ширина_шаблона / reference_width
```

На этот масштаб переводятся все координаты, области стирания, размеры шрифтов, высота навбара, пороги и отступы. Поэтому один и тот же UI на другом разрешении (например, `720×1560` или `1440×3120`) работает без создания нового профиля.

### Если другой телефон или другая раскладка

Если интерфейс приложения выглядит иначе, а не просто имеет другое разрешение:

1. Возьмите свои шаблоны `number.jpg`, `number_details.jpg`, `qr.jpg`, `qr_details.jpg`.
2. Скопируйте `layouts/default.json` в `layouts/my_phone.json`.
3. Поправьте координаты, цвета, шрифты и размеры под свой шаблон. Удобно задать `reference_width` и `reference_height` равными размерам своего шаблона и вписать координаты в его пикселях.
4. Укажите в `.env`:

   ```env
   LAYOUT_PROFILE=my_phone
   ```

5. Перезапустите бота.

Код менять не нужно. Если профиль отсутствует или в нём не хватает шрифта/поля, бот сообщит об этом при запуске/в `/start`.

### Что лежит в профиле

- `reference_width`, `reference_height` — размер эталонного шаблона;
- `nav_bar` — параметры определения и затирания нижней навигационной панели;
- `drawing` — отступы и толщина подчёркивания для суммы с символом `с`;
- `fonts` — семейства (`FREG`, `FGILROY`, `FSOM`, `FDET`) и размеры шрифтов;
- `main` — статус-бар, сумма, номер/дата для перевода по номеру, имя/номер/дата для QR;
- `details` — поля детальных чеков для номера и QR.

Пути к самим файлам шрифтов задаются в `.env` (`FONT_FREG`, `FONT_FGILROY`, `FONT_FSOM`, `FONT_FDET`).
