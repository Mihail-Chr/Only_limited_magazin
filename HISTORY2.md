## 2026-11-09 — Парсер v3.5: отказ от создания изданий

**Источник истины** — `editionTypes` (seed). Парсер **только ищет** издания (точное нормализованное совпадение). Если не нашёл → `editionId = None`. Создание убрано.

**Удалено:**
- `EDITION_MAP`, `BASE_EDITIONS`, `SINGLE_WORD_EDITION_MAP`, `_find_or_create_edition`.

**Добавлено:**
- `normalize_edition(s)` — агрессивная нормализация (`lower`, убрать `' . - _`, схлопнуть пробелы). Например, `Collector's` = `collectors`, `K.O.` = `ko`.
- `GOTY` и `Game of the Year` — оба лежат в `editionTypes` (в данных встречаются оба написания).
- `seed_editionTypes` — заполнен максимально полно (46 изданий: базовые, составные, `GOTY`, `First Year`, `Survivor Steelbook`, одиночные в скобках типа `Platinum`).
- API-тесты удалены (старые v2). В будущем напишем с нуля.
- Тесты переписаны под новую логику. Проверяют поиск (а не создание). **87/87 PASSED**.

## 2026-11-09 — Итог по парсеру v3.6 (80%) и начало API-тестов

**Текущий статус:** парсер разобран на 80%. Оставшиеся косяки требуют ручной правки или отложены на этап «Конструктора».

**Что починили в v3.6:**

- **Заглушки:** алгоритм удаления переписан. Теперь он удаляет товары с `name LIKE 'Товар %'` или `baseGameName LIKE 'Товар %'` **вместе с их позициями в заказах** (независимо от того, были ли продажи). Это очищает базу от мусора (удалили 413 заглушек).
- **Платформа Dreamcast:** добавлены `sega dreamcast`, `dreamcast`, `dc`, `sega saturn` в `PLATFORM_MAP`, чтобы парсер видел платформу.
- **Очистка от «Edition»:** если слово `Edition` не распознано как издание, оно удаляется из `baseGameName` в конце.
- **`Bundle`:** если в названии есть `bundle`, `trilogy` и т.д. — тип устанавливается в `bundle` (переопределяет `game`).
- **`Overkill Edition`:** теперь издание ищется по якорю `Edition`, даже если до него нет `Edition` в `seed` (сработала нормализация).

**Что НЕ исправлено (известные баги, 20%):**

1. **Огрызки от издателя в скобках.** `( Run Games)` вместо `(Limited Run Games)`.
   - *Причина:* при поиске издателя в скобках парсер не вырезает его из строки, а просто ставит `publisherId`.
   - *Решение:* нужно вырезать `bracket_text` целиком, если издатель найден.
2. **`Deluxe` не вырезается.** Пример: `Angry Video Game Nerd 1 & 2 Deluxe`.
   - *Причина:* слова `Deluxe` нет в `seed`, поэтому парсер не знает, что это издание.
   - *Решение:* добавить `Deluxe` в `seed_editionTypes`.
3. **`Stellar` не вырезается.** Пример: `Everspace 2: Stellar Steelbook Edition` → осталось `Everspace 2: Stellar`.
   - *Причина:* слова `Stellar` нет в `seed`. Аналогично `Deluxe`.

**Итог:** Парсер отрабатывает 80% данных корректно. Остальные 20% — это уникальные издания (вроде `Stellar`, `Journey`, `Crimson Knight`), которые пока не в `seed`. В «Настройках» можно будет добавить их вручную.

**Следующий шаг:** API-тесты (`tests/test_api.py`) и обновление Git (фиксация текущего состояния ветки).

## 2026-11-09 — API-тесты и автоматизация (идея для Конструктора)

**Проблема:** OZON меняет структуру API регулярно (по отзывам — раз в месяц). Если формат ответа меняется, наш парсер и загрузчик молча теряют данные (как было с ценами и лимитом 100).

**Сделано (текущее):**
- Написаны API-тесты. Создана папка `tests/api/` с тестами для проверки структуры ответов.
- `tests/api/test_ozon_schema.py` — тест на контракт (JSON Schema). Проверяет, что реальный ответ OZON соответствует ожидаемому формату (наличие `posting_number`, `products` и т.д.). Если OZON меняет API, тест падает, и мы узнаем об этом до потери данных.
- `tests/api/test_api.py` — базовый тест «здоровья» (health-check) для FastAPI.

**Идея для Конструктора (автоматизация):**
- Использовать **OpenAPI Generator**. OZON публикует свою схему (swagger.json).
- Вместо ручного написания клиента (`ozon.py`) мы берем схему от OZON и генерируем код автоматически.
- **Плюсы:** скорость, безопасность типов (нельзя передать `limit=1000`, если схема говорит `max=100`), автоматическая синхронизация при обновлении API.
- **Когда внедрять:** когда запросов к OZON станет много (не только постинги, но и товары, отзывы, цены). Пока что ручной клиент + тест на схему — это нормально.

**Следующий шаг:** API-тест (проверка схемы) должен стать обязательным шагом в `pipeline.py` (чтобы пайплайн падал, если OZON изменил формат).

## 2026-11-10 — Рефакторинг парсера (v3.7): модули, тесты и чистка от огрызков

**Проблема:** `parse_names.py` разросся до 600+ строк, его стало тяжело читать и править. Плюс были баги с вырезанием издателей (оставались огрызки вроде `( Run Games)`) и неверным определением платформ (`PS4/PS5`).

**Что сделали (рефакторинг):**
- Разбили `parse_names.py` на модули в `src/parsers/`:
  - `dictionaries.py` (хардкод-словари)
  - `normalizer.py` (нормализация)
  - `extractors.py` (поиск платформ, изданий, медиа)
  - `parser.py` (главная логика сборки)
- Сам `src/scripts/parse_names.py` стал тонкой обёрткой, которая просто импортирует `parse_name` и обновляет базу.

**Что починили (баги):**
1. **Огрызки издателей:** теперь при поиске издателя в скобках (например, `(Limited Run Games)`) скобка вырезается **целиком**, а не только слово `Limited`.
2. **Платформы:** убрали костыли с `PS4/PS5`, `XO/XS`, `NSW/NSW2`. Теперь парсер находит в строке одиночную `PS4` и ставит её. Это надёжнее.
3. **Издания:** добавили нормализацию (`normalize_edition`) при загрузке словаря и поиске. Теперь `Collectors` (без апострофа) находит `Collector's`.
4. **Вырезание изданий:** если издание найдено без якоря `Edition` (например, `Deluxe` в `God of War Deluxe`), оно теперь корректно вырезается из `baseGameName` (больше не остаётся `God of War Deluxe`).

**Идея про Sega и другие платформы (отложено):**
Если в названии есть две платформы (например, `Sega` и `PS4`), это значит, что игра переиздана на новую платформу. По-хорошему, приоритет нужно отдавать современной платформе (`PS4`), а не старой (`Sega`). Это отложено до лучших времен (пока берём ту, что нашлась).

**Итог:** 25/25 тестов зелёные. Парсер готов на 90%.

## 2026-11-11 — Парсер v2: финальные правила (на основе реальных данных)

**Контекст:** аудит реальных 2000+ названий показал, что парсер ошибается (персонажи, Sega, издатели, скобки). Утверждён **порядок «нашел → вырезал»** и правила.

**1. Порядок парсера (строго по шагам):**
1. **Тип** — искать `TYPE_MAP` в **первых 3 словах** (не только первом). `Видеоигра` → `game`, `Геймпад` → `gamepad`, `Стилбук` → `steelbook`, и т.д. **Вырезать** найденное слово.
2. **`Steelbook Без Игры`** — скобка с `без игры`/`без диска` → `typeGoodId = steelbook`, **вырезать** скобку.
3. **`Лицензия`/`Пиратка`** — скобка → `restore = 1`, **вырезать** скобку.
4. **Издатель** — скобка, **точно** совпадающая с `publishers` (нормализованно) → `publisherId`, **вырезать** скобку.
5. **Регион** — скобка с `US`/`EU`/`PAL`/`Japan`/`NTSC U/C`/`DE Cover` → `regionId`, **вырезать** скобку.
6. **Платформа в скобках** — скобка, **точно** совпадающая с `platforms` → `platformId`, **вырезать** скобку. Если платформ несколько (`PS4/PS5`) — **меньшая** (`PS4`).
7. **Персонаж** — скобка (`Tails`, `Knuckles`, `Sonic`, `Green Hill Zone`), **только если** `typeGoodId is not None` **и** `typeGoodId not in (game, bundle)` → `editionId`, **вырезать** скобку.
8. **`Bundle`/`Trilogy`/`Double Pack`/`Combo`** — вне скобок, **только если** `typeGoodId is None` **или** `typeGoodId == game` → `typeGoodId = bundle`.
9. **Издание (якорь `Edition`)** — 1–3 слова до `Edition`, **точно** в `editionTypes` → `editionId`, **вырезать** фразу + `Edition`.
10. **Издание (без якоря, для не-игр)** — вне скобок фраза из `editionTypes`, **только если** `typeGoodId != game && typeGoodId != bundle` → `editionId`, **вырезать** фразу.
11. **Платформа вне скобок** — если в скобках **не найдена**. `Sega Dreamcast`/`Sega Saturn`/`Sega Game Gear` — платформа. `SEGA Mega Drive`/`Sega Genesis` — **не** платформа (часть названия). Если платформ несколько — **последняя упомянутая** (`Game for NDS PS5` → `PS5`).
12. **Издатель вне скобок** — **в конце** названия, **точно** в `publishers` → `publisherId`, **вырезать**.
13. **Остатки (не трогать)** — `(Без фото)`, `(Polaroid)`, `(обложка)`, `(Cover)`, `(Английская обложка)`, неизвестные скобки — **оставить** в `baseGameName`. `typeGoodId` по умолчанию — `game`.
14. **`baseGameName`** — `clean_text`.

**2. `seed_editionTypes` (изменения):**
- **Добавить:** `Tails`, `Knuckles`, `Sonic`, `Green Hill Zone`, `Special`, `Buster`, `American Wilds`, `Abducted`, `Origins Collection`, `10th Anniversary`.
- **Убрать:** `Black`, `Vengeance`, `Platinum`, `Mirror`. `Collection` — **только** `Anniversary Collection`.

**3. `platforms` (изменения):**
- `SEGA Mega Drive`/`Sega Genesis` — **не** добавлять (часть названия).
- `Sega Dreamcast`, `Sega Saturn`, `Sega Game Gear` — **есть**.

**4. Дубли (проверка):** пара не должна быть дублем, если `typeGoodId` или `editionId` разные (`Tails` ≠ `Knuckles`).

**5. Издатели (уточнение):** `Limited Rare Games` ≠ `Limited Run Games`, `Super Rare Games` ≠ `Limited Run Games`. Искать **точно**, не по подстроке `limited`.

**6. `Steelbook` (3 роли):**
- **Тип** (`Steelbook Без Игры`) — скобка → `typeGoodId = steelbook`.
- **Издание** (`Steelbook Edition`) — с `Edition` → `editionId = steelbook`.
- **Часть названия** (`Mortal Kombat 1 Steelbook (Steelbook Без Игры)`) — вне скобок **без** `Edition` → **не трогать**.

**7. Персонажи (`Tails`/`Knuckles`):** для **не-игр** (`gamepad`, `figure`, `toy`, `card`, `steelbook`, `badge`, `sticker`) — это **издание**. Для **игр** — **не** издание (оставить в `baseGameName`).

**8. `typeGoodId = None` на шаге 7:** персонаж **не** вырезается (тип неизвестен). Остаётся в `baseGameName`.

## 2026-11-12 — Ассемблирование парсера: гибрид нашего и внешнего решения

**Контекст:** проанализировали внешнее решение (автономный парсер `parser/` для Excel: `normalizer`, `classifier`, `extractor`, `validator`, `writer`, `dictionaries`). Прогнали на наших данных: у внешнего — ~48 ошибок из 2333, у нашего — больше. Решение: **ассемблировать подходы**, взяв лучшее из обоих, с сохранением наших принципов (БД, справочники, тесты).

### Принятые решения (не переспрашивать)

**1. Модульность — берём внешнюю (дробную).**
Новая структура `src/parsers/`:
- `normalizer.py` — `clean_text`, `clean_tail`, `detect_product_type`.
- `dictionaries.py` — **все** словари (наши + внешние), объединённые.
- `classifier.py` — `classify_fragment` (обработка скобок и остатка).
- `extractor.py` — `parse_name` (обёртка: скобки → остаток → сборка).
- `validator.py` — `validate_row` → `parse_status`.
- `edition_resolver.py` — поиск/создание издания (с проверкой дублей).

`src/scripts/parse_names.py` — тонкая обёртка (БД → БД).

**2. Тесты по модулям.**
- `tests/unit/parser_tests/` — новые тесты по модулям: `test_normalizer.py`, `test_classifier.py`, `test_extractor.py`, `test_validator.py`, `test_edition_resolver.py`.
- Наш `tests/unit/test_parse_names.py` остаётся как **интеграционный** (end-to-end, БД).
- Дополнительно: прогнать внешние 42 теста на нашем коде (адаптировав импорты) — для сверки логики.

**3. Два прохода + явный порядок внутри второго.**
- Проход 1: скобки (`classify_fragment` на каждую) — изолированно (как у внешних).
- Проход 2: остаток — с **фиксированным порядком** (тип → bundle → лицензия → издатель → media → регион → платформа → anniversary → edition regex → generic edition). Наш опыт + их изоляция.

**4. Словари — объединяем.**
- `TYPE_MAP`, `BUNDLE_MARKERS`, `STEELBOOK_MARKERS`, `PLATFORM_ALIASES`, `PUBLISHERS`, `REGIONS`, `MEDIA_MAP`, `EDITION_RULES` — один файл.
- Где у внешних `... edition` — смотрим код: если логично, добавляем `edition` к нашим значениям. **Каноническое имя** в `editionTypes` — без `edition` (например, `Collector's`, не `Collector's Edition`).
- После объединения — прогнать на наших данных, сверить с `Deluxe`/`GOTY`/`First Year`.

**5. Платформа — гибрид.**
- В скобках: **меньшая** (`PS4/PS5` → `PlayStation 4`) — наш.
- Вне скобок: **первая** — внешний.
- `Sega Mega Drive`/`Genesis` — **не** платформа (наш).
- `Xbox Series` (без X/S) → `Xbox Series X|S` (внешний).
- `1-2-Switch` — **не** платформа (ловушка внешних).

**6. Регион — вариант внешних.**
- Ищем **везде** (в скобках и вне).
- `Испания` → `EU` (внешний). В `parseNote` писать `region_guess: Испания→EU`.
- Словарь: `NTSC U/C`, `NTSC-U/C`, `PAL`, `EU`, `US`, `Japan`, `JP`, `Asia`, `France`, `Испания`.

**7. Издатель — вариант внешних.**
- Ищем **везде** (regex по списку, с границами слов).
- Список — объединяем (наш 30 + внешние 6). `Limited Run Games` ≠ `Limited Rare Games`.
- В скобках — **вырезаем скобку целиком** (наш урок, чтобы не было `( Run Games)`).

**8. Media — вариант внешних, словарь общий.**
- `e-key`, `digital key`, `цифровой ключ`, `физическая версия`, `physical`, `картридж` — объединяем с нашим (`physical`, `digital`, `cartridge`, `disc`, `code_in_a_box`, `download_code`).
- Ищем **везде**. Канонические имена — из `mediaTypes` (БД).

**9. Restore — наш.**
- `Лицензия` + `Пиратка` → `restore = 1`.
- Внешний `LICENSE_RE` (только `лицензия`) — дополняем `пиратк`.

**10. Одно поле имени.**
- Оставляем **одно** `baseGameName`.
- Нераспознанное — **остаётся** в `baseGameName` + флаг `parseStatus = 'needs_review'`.

**11. Валидация — берём.**
- `validate_row` → `parseStatus` (`ok`/`needs_review`).
- Критерии: `baseGameName` не пустой, без `Видеоигра`, `typeGoodId` есть, `platformId` есть (для игр).
- Поля в `products`: `parseStatus TEXT` (`'ok'`/`'needs_review'`), `parseNote TEXT` (что не так).

**12. Нераспознанное — флаг валидации.**
- `parseStatus = 'needs_review'` + `parseNote` (например, `unknown_bracket: APEX Predator Pack`).
- UI: фильтр «требует просмотра» в УТ / «Настройках».

**13. Создание изданий — с проверкой дублей.**
- `edition_resolver`: ищет точное (нормализованное) в `editionTypes`; если нет — **создаёт** (с `createdBy = 'parser'`, `needsReview = 1`).
- **Порог**: эвристика создаёт издание, только если слово/фраза **≥ 3–5 символов** и **не** часть `baseGameName` после вырезания. Иначе — `needs_review`, издание **не** создаём.
- Миграция: сначала объединяем **без** создания (только поиск), сверяем с внешним результатом (48/2333). Потом **включаем** создание с дублями.

**14. `parseNote` — расширенный.**
- `unknown_bracket: <text>` — нераспознанная скобка.
- `region_guess: Испания→EU` — эвристика региона.
- `edition_created: <name>` — создано издание парсером.
- `edition_suspicious: <name>` — эвристика дала подозрительное (не создали).

### Порядок работ
1. **Коррекция таблиц** (`schema.sql`): `products` += `parseStatus`, `parseNote`; `editionTypes` += `createdBy`, `needsReview`.
2. **Объединение словарей** (`dictionaries.py`).
3. **Модули** (`normalizer`, `classifier`, `extractor`, `validator`, `edition_resolver`).
4. **Тесты по модулям** (`tests/unit/parser_tests/`).
5. **Сверка** с внешним результатом (48/2333).
6. **Включение создания изданий** (с дублями).
7. **UI**: фильтр «требует просмотра».

**Урок:** ассемблирование подходов даёт лучшее покрытие, чем «только наш» или «только внешний». Но требует аккуратной миграции: сначала без создания, сверка, потом создание.

## 2026-11-12 — Парсер v4.0: ассемблирование подходов (зелёные тесты)

**Сделано:**
- `src/parsers/` — новые модули: `dictionaries.py` (объединённые словари), `normalizer.py`, `classifier.py`, `extractor.py`, `edition_resolver.py`, `validator.py`. Старый `parser.py` удалён.
- `src/scripts/parse_names.py` — тонкая обёртка (БД → БД), пишет `parseStatus` + `parseNote` (JSON).
- `schema.sql`: `products` += `parseStatus`/`parseNote`; `editionTypes` += `createdBy`/`needsReview`; индекс `idx_products_parseStatus`.
- Тесты: `tests/unit/parser_tests/` (5 файлов, ~90 тестов). Старый `tests/unit/test_parse_names.py` удалён.
- **173 passed, 1 skipped.**

**Ключевые решения (не переспрашивать):**
- Два прохода: скобки изолированно → остаток (с фиксированным порядком).
- Издание: поиск в `editionTypes` → создание (порог ≥3 символа, не число, не стоп-слово), `createdBy='parser'`, `needsReview=1`, имя — как в названии. `normalize_edition` — только для дублей (без пробелов).
- Платформа: в скобках — меньшая; `xbox series` → `Xbox Series`; `Sega Mega Drive`/`Genesis` — не платформа.
- Регион: ищем везде; `Испания` → `EU` + `parseNote region_guess`.
- Media: объединены (e-key, цифровой ключ, картридж).
- Restore: `Лицензия` + `Пиратка`.
- Одно поле имени: `baseGameName` (с мусором) + `parseStatus`/`parseNote` (флаг).
- `test_parse_names.py` удалён (устарел, `parser_tests/` + `test_extractor.py` покрывают).

**Дальше:** пересборка БД через `pipeline.py`, сверка с внешним результатом (48/2333), UI-фильтр «требует просмотра».

## 2026-11-12 — Парсер v4.0: стабильные тесты + pipeline с тестами

**Сделано:**
- Парсер v4.0 (модули `src/parsers/`), тесты `tests/unit/parser_tests/` (5 файлов).
- `PLATFORM_ALIASES` сверен с seed (`Nintendo Switch 1`, `Xbox One` — меньшая; `NES` → `Nintendo NES`; `XBX` → `Xbox Series`).
- `BUNDLE_MARKERS` += `set`.
- `classify_fragment`: порядок — платформа **раньше** издателя (Sega Dreamcast → платформа, не издатель).
- `extractor.replace_group`: `STEELBOOK_MARKERS` → не `unknown_bracket`.
- `validator`: `platformId` обязателен для `game`/`bundle`, не обязателен для `steelbook`/`gamepad`/...
- `export_xlsx.py`: листы `parsed` (ok), `review` (needs_review), `duplicates` (6 полей + `restore` + `typeGoodId`).
- `pipeline.py`: `step_tests` (pytest перед init_db, `--skip-tests` для быстрого прогона).
- **179 passed, 1 skipped.**

**Pipeline (последний прогон):**
- products: 2333, salesOrders: 6261, salesOrderItems: 6132.
- parseStatus: ok 2289, needs_review 44 (unknown_bracket 41, edition_suspicious 2, region_guess 1).
- editionTypes: seed 50, parser 68 (needsReview=1).
- statuses: 13 (10 seed + 3 от OZON).

**Ключевые решения (не переспрашивать):**
- Платформа в скобках — меньшая (`PS4/PS5` → `PlayStation 4`, `NSW/NSW2` → `Nintendo Switch 1`, `XO/XS` → `Xbox One`).
- Платформа раньше издателя (чтобы `Sega Dreamcast` не давал `publisher=Sega`).
- Платформа обязательна для `game`/`bundle`; для `steelbook`/`gamepad`/... — нет.
- `Steelbook Без Игры` — не `unknown_bracket` (тип уже `steelbook`).
- Дубли: `baseGameName` + `platformId` + `editionId` + `regionId` + `mediaTypeId` + `publisherId` + `typeGoodId` + `restore` (NULL ≠ значение).
- `parseNote` — JSON-список (`unknown_bracket`, `region_guess`, `edition_created`, `edition_suspicious`).
- `pipeline.py` — `step_tests` (pytest, `--skip-tests`), падение тестов → stop.

**Дальше:** прогон `export_xlsx.py`, проверка дублей (должны быть реальные), UI-фильтр «требует просмотра».

## 2026-11-12 — Парсер v4.0 готов, pipeline работает. Дальше — веб под v3.1

**Контекст:** завершён рефакторинг парсера (ассемблирование нашего и внешнего подходов). Pipeline end-to-end работает. На сервере (`https://only-limited-magazin.ru`) — **старый v2** (роутеры на схеме `product`/`listing`/`posting`), на локально — **v3.1** (схема `products`/`listings`/`salesOrders`/...). Нужно переписать веб под v3.1.

### Что сделано (парсер v4.0)

**Модули `src/parsers/`:**
- `dictionaries.py` — объединённые словари (наши + внешние): `TYPE_MAP`, `PLATFORM_ALIASES`, `REGIONS`, `PUBLISHERS` (31), `MEDIA_MAP`, `EDITION_RULES`, `BUNDLE_MARKERS` (+`set`), `STEELBOOK_MARKERS`, `LICENSE_RE` (+`пиратка`).
- `normalizer.py` — `clean_text`, `clean_tail`, `detect_product_type`, `normalize_edition` (без пробелов — для дублей), `normalize_for_match`.
- `classifier.py` — `classify_fragment` (порядок: лицензия → media → регион → платформа → издатель → anniversary → edition regex → generic edition), `extract_generic_edition`, `remove_bundle_phrase`. **Платформа раньше издателя** (Sega Dreamcast → платформа, не издатель).
- `extractor.py` — `parse_name` (два прохода: скобки изолированно → остаток). `STEELBOOK_MARKERS` → не `unknown_bracket`. Валидация через `validate_row`.
- `edition_resolver.py` — поиск/создание издания (порог ≥3 символа, не число, не стоп-слово; `createdBy='parser'`, `needsReview=1`, имя — как в названии).
- `validator.py` — `validate_row` → `parseStatus` (`ok`/`needs_review`). `platformId` обязателен для `game`/`bundle`.
- `src/scripts/parse_names.py` — тонкая обёртка (БД → БД), пишет `parseStatus` + `parseNote` (JSON).

**Схема (`schema.sql`):**
- `products` += `parseStatus TEXT DEFAULT 'ok'`, `parseNote TEXT`.
- `editionTypes` += `createdBy TEXT DEFAULT 'seed'`, `needsReview INTEGER DEFAULT 0`.
- Индекс `idx_products_parseStatus`.

**Тесты:**
- `tests/unit/parser_tests/` — 5 файлов (`test_normalizer`, `test_classifier`, `test_extractor`, `test_edition_resolver`, `test_validator`), ~90 тестов.
- Старый `tests/unit/test_parse_names.py` — **удалён** (устарел).
- **179 passed, 1 skipped.**

**Pipeline:**
- `step_tests` (pytest перед init_db, `--skip-tests` для быстрого прогона). Падение тестов → stop.
- `step_check` — `parseStatus` counts, `parseNote` по типам, `editionTypes` по `createdBy`.
- **Результат:** products 2333, salesOrders 6263, salesOrderItems 6135. `parseStatus`: ok 2306, needs_review 27. `parseNote`: `unknown_bracket` 25, `edition_suspicious` 2, `region_guess` 1, `edition_created` 68. `editionTypes`: seed 50, parser 68 (`needsReview=1`). `duplicates`: **0 пар** (ложные ушли после `typeGoodId` в ключе).

**Экспорт:**
- `src/scripts/export_xlsx.py` — 3 листа: `parsed` (ok, 2306), `review` (needs_review, 27), `duplicates` (0). Колонки: `productId`, `offerId`, `name`, `baseGameName`, `type`, `platform`, `edition`, `publisher`, `region`, `media`, `restore`, `parseStatus`, `parseNote`.

### Ключевые решения (не переспрашивать)

- **Платформа в скобках — меньшая:** `PS4/PS5` → `PlayStation 4`, `NSW/NSW2` → `Nintendo Switch 1`, `XO/XS` → `Xbox One`. `XBX` → `Xbox Series`.
- **Платформа раньше издателя** (чтобы `Sega Dreamcast` не давал `publisher=Sega`).
- **`Sega Mega Drive` / `Genesis`** — **не** платформа (часть названия).
- **`Испания` → `EU`** + `parseNote region_guess`.
- **`Лицензия` + `Пиратка`** → `restore = 1`.
- **`Steelbook Без Игры`** → `typeGoodId=steelbook`, не `unknown_bracket`.
- **Платформа обязательна** для `game`/`bundle`; для `steelbook`/`gamepad`/... — нет.
- **Издание:** поиск в `editionTypes` → создание (порог, дубли, `createdBy='parser'`). Имя — как в названии.
- **`normalize_edition`** — без пробелов (`Stellar Steelbook` = `Stellar-Steelbook`).
- **Одно поле имени:** `baseGameName` (с мусором) + `parseStatus`/`parseNote`.
- **`parseNote`** — JSON-список (`unknown_bracket`, `region_guess`, `edition_created`, `edition_suspicious`).
- **Дубли:** `baseGameName` + `platformId` + `editionId` + `regionId` + `mediaTypeId` + `publisherId` + `typeGoodId` + `restore` (NULL ≠ значение).
- **`init_db`** удаляет БД и создаёт заново (без `ALTER TABLE`).
- **`.env`** — не присылать ключи в чат.

### Что не сделано (на потом, не блокер)

- `(3)` в `Little Nightmares III (3)` — `unknown_bracket: 3` (мелочь).
- `Slitterhead Day 1 Edition` — `edition_suspicious: 1` (добавить `day 1` в `EDITION_RULES`).
- `(Physical Edition)` → `unknown_bracket: Edition` (мелочь).
- `pipeline_config` из «Настроек» (сейчас — JSON-файл).

### Дальше — веб под v3.1 (главная задача)

**Проблема:** на сервере — v2 (роутеры на `product`/`listing`/`stock_manual`/`posting`/`posting_item`/`buyer`). На v3.1 — `products`/`listings`/`stocks`/`salesOrders`/`salesOrderItems`/`buyers`. Роутеры **упадут**.

**План (по шагам):**
1. **`web/routers/keeper.py`** — инвентаризация (`products` + `stocks` + `warehouses` + `platforms`), УТ (`products` + `listings` + `stocks`), `save_product` (новый), `delete_product` (проверка `salesOrderItems`), фильтр `parseStatus='needs_review'`.
2. **`web/routers/seller.py`** — экран (`products` + `listings` + `stocks`), ручная продажа (`salesOrders` + `salesOrderItems` + `stocks` + `buyers`), история (`salesOrders` + `salesOrderItems`). Удалить `sync_ozon` (синхронизация — через `pipeline`/`settings`), `preorders` (нет `is_preorder` в v3.1).
3. **`web/routers/settings.py`** — справочники (v3.1: `warehouseId`, `platformId`, `editionId`, `publisherId`, `regionId`), `run_action` (fetch_products/fetch_postings), `review_edition` (снять `needsReview`).
4. **`web/routers/api.py`** — `rates`, `add_type`, `add_edition` (createdBy='manual'), `add_publisher`, `add_platform`, `add_warehouse` (перенести из keeper).
5. **Шаблоны (10):** `index`, `keeper_menu`, `keeper_inventory`, `manage_products` (+ колонка `parseStatus` + кнопка «Требует просмотра»), `add_product` (`save_product`), `seller`, `manual_sale`, `manual_sales_list`, `settings_menu`. Удалить: `sync_ozon`, `preorders_list`, `backup_menu`, `edit_product`, `keeper.html`.
6. **`app.py`** — ок (уже v3.1).

**Порядок:** HISTORY/CONTEXT → `keeper.py` → `seller.py` → `settings.py` → `api.py` → шаблоны → тесты → деплой.

**Уроки:**
- TDD работает: тесты описывают желаемое, код подгоняется.
- Ассемблирование подходов даёт лучшее покрытие, чем «только наш» или «только внешний».
- `parseNote` — JSON-список (проще парсить в UI).
- `duplicates` — только после `typeGoodId` в ключе.
- Pipeline с тестами (step_tests) — страховка от регрессий.

## 2026-11-13 — Глобальное обновление загрузки, интерфейса и тестов

**Что сделано:**

**Загрузка данных (`fetch_products.py`, `fetch_postings.py`):**
- Убраны временные файлы (работаем в памяти).
- `fetch_products` теперь обновляет **только цены** (`listings.price`) для существующих товаров. Названия и ручные правки не затираются.
- `fetch_postings` добавлена дедупликация по `marketplaceOrderId`. Если заказ уже есть — пропускаем. Если даты/суммы не совпадают — пишем в `warnings` (отчет "Чудеса").
- Отчеты о загрузке теперь сохраняются в `logs/*.txt` и в таблицу `syncLog` (поле `notes`).
- Исправлена ошибка `UnicodeEncodeError` (заменили `→` на `->` для Windows).

**Интерфейс Настроек (`settings_menu.html`):**
- Добавлена кнопка «📜 История загрузок» (модалка с таблицей отчетов из `syncLog`).
- Блок «Справочники изменения» переделан: один выпадающий список для типа, один для значения, и 3 кнопки (Добавить/Изменить/Удалить).
- Удаление из справочников защищено проверкой на использование в товарах (нельзя удалить `Standard`, если оно есть у товара).
- Добавлена обработка ошибок БД (вместо `undefined` теперь понятный текст, например, «Такая запись уже существует»).

**Интерфейс Кладовщика (`manage_products.html`, `keeper_inventory.html`):**
- Кнопка «Сохранить» у каждого товара. Меняет цвет, если изменены любые параметры (склад, кол-во, цены).
- Модалка подтверждения перед сохранением и удалением.
- Удаление товара проверяет `salesOrderItems`. Если есть продажи — ошибка (не удаляем). Если нет — физическое удаление.
- Убраны старые кнопки «Ред./Копия/Удалить» (заменены на иконки ✏️📋🗑️).
- В УТ добавлена колонка «Заметка» (`parseNote`).
- Убран `LIMIT 500` (теперь выводятся все 2333 товара).
- Справочники для фильтров берутся из БД, а не из строк (теперь полный список регионов и платформ).

**Тесты (добавлено 14 новых, итого 193 passed):**
- `tests/api/test_keeper.py` — тесты инвентаризации, цен, удаления (с проверкой продаж) и сохранения товаров (с проверкой дублей).
- `tests/api/test_settings.py` — тесты добавления/удаления справочников (с защитой от удаления используемых) и истории загрузок.
- Починены падения `database is locked` (добавлены `commit()`).

**Ключевые решения:**
- Загрузка работает без временных файлов на диске.
- Названия товаров при обновлении из OZON не затираются.
- `parseStatus` и `parseNote` — только для фильтрации и подсказок в UI.
- Удаление справочников заблокировано, если они используются в товарах (защита целостности БД).

## 2026-11-14 — Зафиксированная задача: уникальность артикула

**Контекст:** при загрузке карточек из OZON и редактировании товаров вручную мы можем наткнуться на ситуацию, когда один и тот же `offerId` (Артикул) используется в разных магазинах (LimitedGames и ConsoleGames) или привязан к разным площадкам.

**Требование:**
- Артикул (`offerId`) должен быть привязан к конкретной площадке (например, `marketplaceId`).
- Проверка уникальности артикула должна работать **в рамках одной площадки**.
- На разных площадках (OZON и Avito) артикулы могут совпадать.

**Статус:** Отложено. Требует изменения схемы БД (добавление `marketplaceId` в `products` или связка `listing` -> `offerId` -> `marketplaceId`) и переписывания логики проверки дублей.

## 2026-11-14 — Технический долг: `offerId` должен быть в `listings`

**Проблема:** сейчас `offerId` (артикул) хранится в таблице `products`. Это неверно для мультиплощадочности. Один и тот же товар может иметь разные артикулы на OZON, Avito и в ручном магазине.

**Правильная схема:**
- `products.offerId` — **удалить**.
- `listings.offerId` — **добавить**.
- `offerId` уникален **в связке** `(marketplaceId, offerId)`.

**Что это затрагивает:**
- Парсер (`fetch_products`, `fetch_postings`) должен искать товар по `(storeId, offerId)`, а не по глобальному `offerId`.
- Проверка дублей при создании товара вручную — должна проверять `offerId` только в рамках выбранной площадки.

## 2026-11-14 — Рефакторинг UI и передача проекта (итог)

**Контекст:** в попытках ускорить интерфейс, убрать дублирование и добавить валидацию мы внесли ряд изменений. Часть из них оказалась неудачной (сломали сортировку в УТ, потеряли поле «Название», внесли баги с ценами). Принято решение зафиксировать текущее состояние и передать проект.

### 1. Что хотели сделать с `_ui.html` (Единая библиотека полей)
**Цель:** убрать дублирование HTML-кода на разных страницах. Если мы меняем стиль поля, шаг цены или правило (например, запрет на минус), это должно меняться в одном файле.
**Как реализовали:** создали `web/templates/_ui.html` с макросами (`money`, `quantity`, `year`, `select_global`, `inline_money`, `inline_qty`).
**Проблема:**
- Макросы `select_global` пытались использовать глобальные справочники (`GLOBAL_platforms`), которые не грузились.
- Пришлось передавать списки прямо из роутеров (что правильно, но макросы оказались слишком запутанными).
- Добавление `oninput="if(this.value < 0) this.value = ''"` работало, но при копировании цен из базы в форму они выводились с плавающей точкой (например, `1.11111111`), а не как деньги (`111.11`).
**Текущее состояние:** макросы есть, но их использование требует аккуратности. В `add_product.html` мы перешли на прямые `input` для цен, чтобы обойти баг с округлением.

### 2. Какие тесты сделаны, какие планировали
**Сделано:**
- `tests/unit/parser_tests/` — 5 файлов (парсер, классификатор, резолвер изданий, валидатор). 90+ тестов.
- `tests/unit/test_db.py`, `test_seed.py`, `test_pragma.py` — 23 теста.
- `tests/unit/test_fetch_products.py`, `test_fetch_postings.py` — 39 тестов.
- `tests/api/test_keeper.py` — тесты инвентаризации, цен, удаления, сохранения (12 тестов).
- `tests/api/test_settings.py` — тесты справочников (refs) и истории (history) (6 тестов).
- **Итого: 193 теста (все зелёные).**

**Планировали:**
- Тесты для продавца (`tests/api/test_seller.py`): создание ручного заказа, проверка списания остатков, ошибки при недостатке товара.
- Тесты на `_ui.html` (проверка, что макросы рендерят правильные `type="number"` и `min="0"`).
- Тесты на загрузку данных (интеграционные, с моками API OZON).

### 3. Новая структура файлов (актуальная)
**`web/app.py`** — чистый, без дублирования `update_global_dicts`. Вызывает `init_globals(templates)`.
**`web/globals.py`** — хранит `_templates` и обновляет `GLOBAL_*` (но в шаблонах мы стараемся использовать данные из роутеров, чтобы избежать рассинхрона).
**`web/routers/`** — разбит на пакеты:
- `keeper/` (`menu.py`, `inventory_list.py`, `inventory_update.py`, `products_list.py`, `products_price.py`, `products_delete.py`, `products_save.py`, `forms_add.py`, `forms_edit.py`, `forms_copy.py`, `_dicts.py`, `_duplicates.py`, `_ozon_price.py`).
- `seller/` (`dashboard.py`, `manual_sale.py`, `orders.py`).
- `settings/` (`menu.py`, `stores.py`, `run_action.py`, `update_item.py`, `history.py`, `refs.py`, `backup.py`, `restore.py`, `_dicts.py`).
- `_shared/` (`common.py` — `error`, `ok`, `to_int`, `to_float`).
**`web/templates/`** — `_ui.html` (макросы), `base.html`, `index.html`, `keeper_menu.html`, `keeper_inventory.html`, `manage_products.html`, `add_product.html`, `seller_dashboard.html`, `seller_orders.html`, `settings_menu.html`.

### 4. Известные баги и технический долг (на момент передачи)
1. **Платформы 4/5:** в `seed_reference_data.py` есть строка `('PlayStation', '4/5', None, 0)`. Она не нужна для новых товаров, но пока остаётся в базе.
2. **Сортировка в УТ:** реализована через перезагрузку страницы (SQL). Работает, но JS-сортировка на клиенте была удалена.
3. **Окно «Сохранено»:** при нажатии «Сохранить» в УТ данные сохраняются, но страница не перезагружается (нужно добавить `location.reload()` или обновление строки).
4. **`offerId` в `products`:** архитектурно неверно. Артикул должен быть в `listings` и привязан к `marketplaceId` (технический долг, записан ранее).
5. **Валидация на уровне БД:** добавлены `CHECK` в `schema.sql` для `cost`, `price`, `quantity` (нужно пересобрать базу через `pipeline`).

**Урок:** не пытаться «чинить» всё сразу. Один баг — один фикс — один прогон тестов.

## 2026-11-15 — Гигиена: backup, тест clean_stubs.py, ветка refactor/ui-modules

**Сделано:**
- **Backup кода:** ветка `backup/2026-11-15` (создана от `refactor/schema-audit` с незакоммиченными изменениями), закоммичена (90 файлов, +5787/−4227), запушена на GitHub. Тег `v0.1-mvp` на `756b206` (последний рабочий коммит).
- **Backup БД:** не делаем (данные — демо, структура в `schema.sql` в Git).
- **Ветка `refactor/ui-modules`:** создана от `refactor/schema-audit` для UI-пересборки.
- **Тест `clean_stubs.py`:** `tests/unit/test_clean_stubs.py` (3 теста: заглушка удаляется, реальный товар сохраняется, пустая БД не падает). **3 passed.**
- **Решение:** `clean_stubs.py` не меняем (решение владельца: «гыть с телеги»). Техдолг `offerId` → `listings` — следующий шаг.

**HISTORY.md:** объединён (без дублей, с сохранением истории). Копии (`HISTORY — копия.md`, `HISTORY — копия (2).md`) — удалить.
## 2026-11-15 — Техдолг offerId → offerIds (часть 1: fetch_products)

- `schema.sql`: `products.offerId` удалён, добавлена `offerIds` (PK `offerLinkId`, UNIQUE `(externalOfferId, storeId, productId, marketplaceId)`), индексы.
- `src/db_helpers.py`: `find_product_by_offer`, `create_product_with_offer`.
- `src/scripts/fetch_products.py`: переписан (поиск через `offerIds`).
- `tests/unit/conftest.py`: добавлена фикстура `test_conn` (закрывает соединения).
- `tests/unit/test_fetch_products.py`: обновлён (16 passed).

## 2026-11-15 — Техдолг offerId → offerIds (часть 2: fetch_postings)

- `src/scripts/fetch_postings.py`: переписан (поиск через `offerIds`, `db_helpers`).
- `tests/unit/test_fetch_postings.py`: обновлён (23 passed).
## 2026-11-16 — Техдолг offerId → offerIds (закрыт)

- `schema.sql`: `products.offerId` удалён, добавлена `offerIds` (PK `offerLinkId`, UNIQUE `(externalOfferId, storeId, productId, marketplaceId)`).
- `src/db_helpers.py`: `find_product_by_offer`, `create_product_with_offer`.
- `src/scripts/fetch_products.py`: переписан (поиск через `offerIds`).
- `src/scripts/fetch_postings.py`: переписан (поиск через `offerIds`).
- `web/routers/keeper/products_save.py`: переписан (поиск через `offerIds`).
- `web/routers/keeper/_duplicates.py`: убран `products.offerId` (поиск дублей не зависит).
- `tests/unit/conftest.py`: добавлена фикстура `test_conn` (закрывает соединения).
- `tests/unit/test_fetch_products.py`, `test_fetch_postings.py`, `test_keeper.py`, `test_settings.py`, `test_clean_stubs.py`, `test_pragma.py`: обновлены.
- **196 passed, 1 skipped.**

## 2026-11-16 — Техдолг offerIds закрыт полностью (201 passed)

- `find_duplicate` перенесён из `_duplicates.py` в `src/db_helpers.py`.
- `_duplicates.py` — тонкая обёртка (импорт из `db_helpers`).
- Новые тесты `tests/unit/test_offerids.py` (5 тестов):
  - создание/поиск через `db_helpers`,
  - поиск несуществующего — `None`,
  - уникальность в рамках магазина (UNIQUE),
  - два товара с одинаковым `externalOfferId` в разных магазинах — разрешено,
  - поиск по разным магазинам — правильный товар.
- **201 passed, 1 skipped.**
- **Продакшн БД** не пересоздавалась (нужно перед деплоем: `pipeline.py`).

## 2026-11-16 — Pipeline работает с offerIds (6/6)

- `pipeline.py`: step_check (алиас `p`, все поля), step_fetch_postings (`created`, `warnings`).
- `parse_names.py`: вывод примеров (алиас `p`, все поля).
- `pipeline_config.json` восстановлен из `backup/2026-11-15`.
- **Pipeline**: 6/6 шагов. products 2333, salesOrders 6280, salesOrderItems 6157, salesOrderStatusHistory 6280.
- `clean_stubs` удалил 413 заглушек.
- **201 passed, 1 skipped** (тесты).

## 2026-11-16 — Merge backup в новую ветку (в процессе)

- Создана ветка `merge/backup-2026-11-16` от `refactor/ui-modules`.
- Закоммичено текущее состояние (техдолг offerIds + старые HTML из backup).
- **Завтра**: merge `backup/2026-11-15` в `merge/backup-2026-11-16`.
- **Порядок разрешения конфликтов**:
  1. `src/parsers/` — из backup (эталон).
  2. `seed_reference_data.py` — из backup (45 изданий, 31 издатель).
  3. `parse_names.py` — из backup (без дублей).
  4. `web/routers/` — пакеты из текущей (не старые файлы).
  5. `web/templates/` — из backup (если правильные).
  6. `web/app.py` — из backup (рабочий) или исправленный.
- **Потом**: тесты (201 passed), локальный запуск (UI).

## 2026-11-17 — Merge завершён, UI работает, баги зафиксированы

**Merge:** `backup/2026-11-15` → `merge/backup-2026-11-16` (все конфликты разрешены).
**Тесты:** 201 passed, 1 skipped.
**UI:** работает локально (настройки, инвентаризация, УТ, продавец).

**Баги (8):**
1. **«Товары под заказ»** — пропал (был функционал: заказы на отправку + ручные продажи). **Высокий** (MVP).
2. **Инвентаризация** — после добавления товара экран не обновляется (только F5). **Средний**.
3. **Смена склада** — остаётся количество от предыдущего. **Высокий** (данные).
4. **Сортировка Инвентаризации** — медленно (эталон — сайт). **Средний**.
5. **Сортировка УТ** — быстрее, чем в Инвентаризации (но хуже сайта). **Средний**.
6. **Фильтрация УТ** — не работает. **Высокий** (функционал сломан).
7. **Уведомление браузера** (alert) при записи/копировании/редактировании — вместо нашего модального окна. **Средний** (UX).
8. **Копирование/запись** — «offerId обязателен» (поле не передаётся из формы). **Высокий** (блокер).

**Следующий шаг:** функциональный деплой (давно не было).

## 2026-11-21 — Рефакторинг интерфейсов: статичные таблицы, клиентская СиФ

**Проблема:** Таблицы тормозили из-за `location.reload()` после каждого сохранения, серверной фильтрации и `inline`-обработчиков в тысячах строк.

**Решение (единый стандарт):**
- **Таблицы статичны:** Склад, Кол-во, Цены — только текст. Никаких `select` и `input` в строках.
- **СиФ только на клиенте:** JS-фильтры и сортировка по уже загруженным строкам (debounce 300 мс для поиска).
- **Обновление данных:** Добавление/Копирование/Редактирование/Удаление обновляют DOM (добавляют/меняют строку) без `location.reload()`.
- **Кнопка «Обновить»:** явная перезагрузка страницы (единственный случай, когда это разрешено).
- **Поиск:** глобальный (название, платформа, издание, издатель, артикул) на клиенте.
- **`find_duplicate`:** один SQL-запрос вместо перебора в Python.
- **`stocks`:** убран `UNIQUE (warehouseId, productId)`. Смена склада в `edit` создает новую позицию.

**Изменено:** `schema.sql`, `db_helpers.py`, `products_save.py`, `manage_products.html`, `keeper_inventory.html`, `seller_orders.html`, `seller_dashboard.html`.

## 2026-11-22 — Знакомство с ассистентом, анализ кода, выбор задачи

**Контекст:** новая сессия, полный анализ кода (бэкенд + фронтенд + тесты).
Ассистент предложил список критических/структурных/бизнес-ошибок. Владелец уточнил, какие пункты — реальные баги, какие — осознанные решения.

### Зафиксированные решения (критические ошибки)

1. **Ручная продажа / отмена позиций — двухфазное подтверждение.**
   Сервер сначала валидирует все позиции корзины → возвращает отчёт ("проведётся 4, не проведётся 1 по причине X") → пользователь подтверждает да/нет → запись.
   - Заказ с нулевым количеством не записывается (уже так).
   - Уникальность номера ручной продажи (`MAN-YYYYMMDDHHMMSS`) — не нужна (двойное нажатие за секунду нереально).
   - Отмена позиций (`cancel_batch`) — оставляем как есть.

2. **Частичное выполнение — это не баг.**
   Если часть позиций не прошла — это решение, не ошибка. Но пользователь **обязан** видеть, что именно прошло, а что нет (отчёт + причины).

### Зафиксированные решения (структурные ошибки)

1. **Фильтр НЕ "съедается"** — у владельца уже работает правильно (ассистент неправильно интерпретировал код).
2. **Колонка "Склад" пустая в Инвентаризации** — реальный баг (`warehouse_name` не выбирается в запросе). Чиним.
3. **Артикулы в списках** — решение: чек-бокс или кнопка "Показать артикул" в UI. Убрать артикул из всех списков по умолчанию (скорость + чистота).
4. **Инвентаризация** — переделать по стандарту 2026-11-21 (статичная таблица + клиентская СиФ).
5. **Форма edit при смене склада** — баг: остаётся старое значение количества. Должно подтягиваться реальное количество с выбранного склада. Одинаковые позиции на разных складах показываем везде.

### Про "Конструктор" (стратегическая цель)

**Мечта:** саморазворачивающееся приложение для малого предприятия.
Приложение задаёт вопросы про особенности деятельности (что закупаем, где продаём, сколько складов, есть ли импорт/таможня, нужны ли возвраты) и **пошагово собирает себя** под это предприятие: включает модули, наполняет справочники, настраивает контуры. Аналитика — диалогом ("покажи маржу по PS5 за квартал"), а не готовыми дашбордами.

**Правила на будущее (не закрывать дверь):**
- Все новые справочники — с `code` (уникальный короткий) + `name`.
- Не плодить жёсткие FK туда, где атрибут может стать опциональным (nullable, без FK, через JSON или отдельную таблицу).
- `pipeline_config.json` — не трогаем, но помним, что его место — в БД.
- `modules` (feature flags) — уже есть, хорошая заготовка.
- Новые таблицы — сначала думаем "а вдруг у другого предприятия этого нет?".
- Профиль предприятия (типы товаров, платформы, издания, медиа, издатели) — настраиваемый, не захардкожен.

### Про "профиль предприятия" (обсуждение, отложено)

Три варианта реализации:
- **A. JSON-файл** (просто): `seed_reference_data.py --profile=collectibles`.
- **B. Таблица `enterpriseProfiles` + M2M** (сложно, гибко).
- **C. Гибрид** (JSON → БД → seed).

**Решено:** это большой рефакторинг (уровень SaaS-продукта). Сейчас не момент.
Правила "закладки фундамента" (бесплатны сегодня, экономят недели завтра) — зафиксированы выше.

### Выбор текущей задачи

**Выбрано: B — "что такое строка в трёх таблицах"** (Инвентаризация / УТ / Продавец).

**План:**
- **Инвентаризация:** строка = товар × склад. Убрать JOIN с `offerIds` из основного запроса (или через подзапрос `LIMIT 1`). Добавить `warehouse_name` в SELECT (сейчас в запросе только `warehouse_id`, поэтому колонка "Склад" пустая).
- **УТ:** строка = товар (без складов в строках). Склады показать свёрнуто в одной ячейке: "Виталий: 3, Вениамин: 2" (через `GROUP_CONCAT` или подзапрос). Убрать JOIN с `stocks` и `offerIds` из основного запроса.
- **Продавец:** строка = товар × склад. Убрать JOIN с `offerIds` (или взять только один артикул через подзапрос `LIMIT 1`).
- **Общее:** артикулы в списках — через подзапрос `SELECT externalOfferId FROM offerIds WHERE productId = ? AND storeId = 1 LIMIT 1`. В шаблонах — чек-бокс "Показать артикул" (добавим позже).

**Подход:** TDD (сначала тесты, потом код).

### Предложенные тесты (ждут обсуждения)

1. `test_inventory_no_duplicates_by_offer` — товар с 2 артикулами даёт 1 строку на товар × склад.
2. `test_inventory_warehouse_name_not_empty` — колонка "Склад" заполнена.
3. `test_manage_products_no_duplicates_by_warehouse` — товар с 2 складами даёт 1 строку, склады свёрнуты.
4. `test_manage_products_no_duplicates_by_offer` — товар с 2 артикулами даёт 1 строку.
5. `test_seller_no_duplicates_by_offer` — товар с 2 артикулами на одном магазине даёт 1 строку на товар × склад.
6. `test_seller_multiple_warehouses` — товар с 2 складами даёт 2 строки.

### Что НЕ задачи (осознанные решения)

- Смена склада → товар на обоих складах (пока нет Контура прихода).
- `offerIds` при ручном добавлении — не создаём (артикул площадки, не важен для UI).
- Массовое изменение остатков — этап наполнения, пока не нужно.
- История изменений товара — mock.
- Валидация цен на сервере — пока продажа может быть любой.
- Защита от продажи `needs_review` — временная переменная.
- Разделение ролей — потом, сейчас "идём в бой".
- Логирование действий — избыточно для малого предприятия.
- Уникальность `MAN-` номера — не нужна.
- `pipeline_config.json` — оставляем как есть (JSON-файл).
- Шаги pipeline как данные — пока откладываем.

### Ошибки интерпретации ассистента (сняты)

При передаче файлов через интерфейс часть разметки терялась (двойные подчёркивания съедались как форматирование, HTML-теги вырезались, кавычки нормализовались). Поэтому пункты про `app.py` (отсутствие `#`), `refs.py` (пробелы в ключах), `_ui.html` (пустые макросы), шаблоны (Markdown вместо HTML) — **артефакты загрузки**, не реальные баги. В репозитории код нормальный.

**Вывод:** для анализа логики достаточно `.py` и `.sql`. HTML-шаблоны лучше обсуждать словами ("что должно быть на экране"), а не читать через этот канал.

## 2026-11-22 — Финализация UI-задач (Инвентаризация, УТ, Продавец, ИП)

**Контекст:** обсуждение деталей UI для всех основных таблиц (Инвентаризация, УТ, Меню Продавца, Товары на отгрузку, ИП).

### Зафиксированные решения (UI)

**Общие (CSS):**
- Убрать автоподгонку ширины (везде).
- Уменьшить базовый шрифт.
- Разрешить 2 строки для товара (`white-space: normal`, `line-clamp: 2`).

**Инвентаризация:**
1. Убрать колонку "Артикул" из списка.
2. Добавить кнопку "А" (Артикул) в колонку "Действие" (всплывающее меню, ESC для закрытия, блокировка фона).
3. Убрать фильтр платформ из общего меню (перенести под заголовок таблицы).
4. Браузерная сортировка по наименованию и платформе (клиентская).
5. Восстановить показ названия склада (не ID) + тест.
6. Фильтр по наименованиям перенести под меню (как в УТ).
7. Корректировка записей по разным складам (баг: старое значение количества при смене склада).
8. Подсветка `restore=1` (отдельная колонка "Лиц." с галочкой).
9. Зафиксировать меню (sticky header).
10. **Кнопка "Добавить"** (как в УТ, с проверкой дублей) + тест.

**УТ:**
1. Убрать сортировку по издателю.
2. Добавить сортировку по платформе.
3. Убрать фильтр "Издание".
4. Убрать колонку "Регион" (в edit/new/copy остаётся).
5. Добавить колонку "Количество" перед "Входная".
6. Кнопка "А" (Артикул) в колонку "Действие" (как в И).
7. Подсветка `restore=1` (колонка "Лиц.").
8. Зафиксировать меню (sticky header).
9. Допустить значение 0 в "Количество" (new/copy/edit).

**Меню продавца:**
1. Заголовок "Ручная продажа" над корзиной.
2. Убрать кнопку "Обновить".

**Товары на отгрузку:**
1. Привести к стилю приложения (CSS).
2. Кнопка "Печать" / "Скачать CSV" (техдолг).

**ИП (История продаж):**
1. Дата первого статуса (из `salesOrderStatusHistory`, fallback на `createdAt` для ручных).
2. Убрать фильтр "Статус" (из заголовка).
3. Убрать кнопку "Сбросить".
4. Убрать подсветку заказов (если тормозит).
5. Sticky header.
6. Серверная пагинация (LIMIT 100) + фильтрация на сервере.

### Зафиксированные решения (артикулы)

**Кнопка "А" (Артикул):**
- Буква "А" в колонке "Действие" (рядом с ✏️📋🗑️).
- При клике — всплывающее меню со списком артикулов товара.
- Надпись в меню: "Убрать по ESC".
- Закрытие: ESC (или клик вне меню).
- При открытом меню — остальные действия блокируются (modal overlay).
- Список артикулов: `SELECT externalOfferId, marketplaceId FROM offerIds WHERE productId = ?`.
- Формат: `ART-001 (OZON)`, `ART-002 (OZON)`, `ART-003 (Avito)`.

### Зафиксированные решения (тесты)

**Новые тесты (10):**
1. `test_inventory_multiple_warehouses` — товар на 2 складах → 2 строки в И.
2. `test_manage_products_multiple_warehouses` — товар на 2 складах → 2 строки в УТ.
3. `test_inventory_zero_quantity_shown` — количество 0 → строка есть в И.
4. `test_manage_products_zero_quantity_shown` — количество 0 → строка есть в УТ.
5. `test_inventory_warehouse_name_displayed` — колонка "Склад" показывает название (не ID) в И.
6. `test_manage_products_warehouse_name_displayed` — колонка "Склад" показывает название (не ID) в УТ.
7. `test_offer_button_shows_list` — клик по кнопке "А" открывает меню со списком артикулов.
8. `test_inventory_add_button_redirects` — кнопка "Добавить" в И ведёт на `/keeper/add_product`.
9. `test_orders_pagination` — пагинация работает (LIMIT 100, проверка OFFSET).
10. `test_orders_first_status_date` — дата первого статуса (из `salesOrderStatusHistory`).

### Порядок работ

1. Написать тесты (TDD).
2. Реализовать код (SQL-запросы, шаблоны, JS).
3. Проверить (pytest + ручное тестирование).
4. Деплой.

## 2026-11-22 — Тесты UI-задач пройдены (221 passed)

**Контекст:** завершён TDD-цикл для UI-задач (склады, артикулы, пагинация, дата первого статуса).

### Что сделано

**Тесты (10 новых):**
- `test_inventory_multiple_warehouses` — товар на 2 складах → 2 строки в И.
- `test_manage_products_multiple_warehouses` — товар на 2 складах → 2 строки в УТ.
- `test_inventory_zero_quantity_shown` — количество 0 → строка есть в И.
- `test_manage_products_zero_quantity_shown` — количество 0 → строка есть в УТ.
- `test_inventory_warehouse_name_displayed` — колонка "Склад" показывает название (не ID) в И.
- `test_manage_products_warehouse_name_displayed` — колонка "Склад" показывает название (не ID) в УТ.
- `test_offer_button_shows_list` — клик по кнопке "А" открывает меню со списком артикулов.
- `test_inventory_add_button_redirects` — кнопка "Добавить" в И ведёт на `/keeper/add_product`.
- `test_orders_pagination` — пагинация работает (LIMIT 100, проверка OFFSET).
- `test_orders_first_status_date` — дата первого статуса (из `salesOrderStatusHistory`).

**Результат:** 221 passed, 1 skipped (все тесты зелёные).

### Реализованные изменения

**`web/routers/keeper/_queries.py` (новый модуль):**
- `get_product_rows(conn)` — единый SQL-запрос для И и УТ (строка = товар × склад).
- `get_offers(conn, product_id)` — возвращает ВСЕ артикулы товара (для кнопки "А").

**`web/routers/keeper/inventory_list.py`:**
- Использует `get_product_rows` из `_queries.py`.
- Добавлен эндпоинт `/keeper/api/offers/{product_id}` для кнопки "А".

**`web/routers/keeper/products_list.py`:**
- Использует `get_product_rows` из `_queries.py`.

**`web/templates/keeper_inventory.html`:**
- Добавлены `data-product-id` и `data-warehouse-id` в `<tr>`.
- Кнопка "А" (артикулы) в колонке "Действие".
- Кнопка "Добавить" в меню.
- Фильтр по платформе (клиентский).
- Поиск (клиентский).

**`web/templates/manage_products.html`:**
- Добавлены `data-product-id` и `data-warehouse-id` в `<tr>`.
- Кнопка "А" (артикулы) в колонке "Действие".
- Фильтр по платформе (клиентский).
- Поиск (клиентский).

**`web/routers/seller/orders.py`:**
- Пагинация: `LIMIT 100 OFFSET ?` (серверная).
- Фильтр по дате первого статуса: `MIN(statusDate)` из `salesOrderStatusHistory`.
- Добавлен `data-item-id` в `<tr>`.

**`web/templates/seller_orders.html`:**
- Добавлены `data-item-id` в `<tr>`.
- Пагинация (кнопки "Назад/Вперёд").

### Технические решения

**Строка = товар × склад:**
- Во всех трёх таблицах (И, УТ, Продавец) строка = товар × склад.
- Если товар на 2 складах → 2 строки (не свёртка).
- Если на складе 0 → строка есть (с количеством 0).
- Артикулы не размножают строки (подзапрос с `GROUP_CONCAT`).

**Кнопка "А" (артикулы):**
- Буква "А" в колонке "Действие".
- При клике — всплывающее меню со списком артикулов.
- Закрытие: ESC или клик вне меню.
- Блокировка фона при открытом меню (modal overlay).

**Пагинация ИП:**
- Серверная пагинация (`LIMIT 100 OFFSET ?`).
- Фильтрация по дате первого статуса (не `createdAt`).
- Для ручных продаж (нет истории) — fallback на `createdAt`.

### Следующие задачи

**Общие (CSS):**
1. Убрать автоподгонку ширины (везде).
2. Уменьшить базовый шрифт.
3. Разрешить 2 строки для товара (`line-clamp: 2`).

**Меню продавца:**
4. Заголовок "Ручная продажа" над корзиной.
5. Убрать кнопку "Обновить".

**УТ:**
6. Убрать сортировку по издателю.
7. Добавить сортировку по платформе.
8. Убрать фильтр "Издание".
9. Убрать колонку "Регион" (в edit/new/copy остаётся).
10. Добавить колонку "Количество" перед "Входная".
11. Подсветка `restore=1` (колонка "Лиц.").
12. Sticky header.
13. Допустить значение 0 в "Количество" (new/copy/edit).

**ИП (История продаж):**
14. Убрать фильтр "Статус" (из заголовка).
15. Убрать кнопку "Сбросить".
16. Убрать подсветку заказов.
17. Sticky header.