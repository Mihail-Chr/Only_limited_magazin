-- =====================================================================
-- Only_limited_magazin
-- Схема базы данных v3.2 (SQLite)
-- =====================================================================
-- Принципы:
--   - Таблицы: множественное число (products, buyers, salesOrders)
--   - Поля: единственное число, camelCase (productId, buyerId)
--   - Нормализация: только ID, без строк (JOIN при чтении)
--   - Аудит: createdAt, updatedAt (для сущностей действия)
--   - Feature flags: таблица modules (isEnabled)
--   - Однозначность: code + name в UI (ISO + название)
--   - UNIQUE: на все code и name (кроме products.name, products.baseGameName)
--   - offerIds: связка (externalOfferId, storeId, productId, marketplaceId)
-- =====================================================================

PRAGMA foreign_keys = ON;

-- =====================================================================
-- ЧАСТЬ 1: ФУНДАМЕНТ (справочники)
-- =====================================================================

-- ---------------------------------------------------------------------
-- modules — Модули приложения (feature flags)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS modules (
    moduleName      TEXT PRIMARY KEY,
    isEnabled       INTEGER NOT NULL DEFAULT 0,
    sortOrder       INTEGER DEFAULT 100,
    description     TEXT,
    versionAdded    TEXT
);

-- ---------------------------------------------------------------------
-- currencies — Валюты
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS currencies (
    currencyId      INTEGER PRIMARY KEY AUTOINCREMENT,
    currencyCode    TEXT NOT NULL UNIQUE,
    currencyName    TEXT NOT NULL UNIQUE,
    currencySymbol  TEXT,
    isCrypto        INTEGER NOT NULL DEFAULT 0,
    isActive        INTEGER NOT NULL DEFAULT 1,
    sortOrder       INTEGER DEFAULT 100
);

-- ---------------------------------------------------------------------
-- regions — Регионы выпуска
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS regions (
    regionId        INTEGER PRIMARY KEY AUTOINCREMENT,
    regionCode      TEXT NOT NULL UNIQUE,
    regionName      TEXT NOT NULL UNIQUE,
    sortOrder       INTEGER DEFAULT 100,
    isActive        INTEGER NOT NULL DEFAULT 1
);

-- ---------------------------------------------------------------------
-- platforms — Платформы
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS platforms (
    platformId      INTEGER PRIMARY KEY AUTOINCREMENT,
    platformName    TEXT NOT NULL,
    platformVersion TEXT NOT NULL,
    revision        TEXT,
    isPortable      INTEGER NOT NULL DEFAULT 0,
    sortOrder       INTEGER DEFAULT 100,
    isActive        INTEGER NOT NULL DEFAULT 1,
    UNIQUE (platformName, platformVersion)
);

-- ---------------------------------------------------------------------
-- typeGoods — Типы товаров
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS typeGoods (
    typeGoodId      INTEGER PRIMARY KEY AUTOINCREMENT,
    typeGoodName    TEXT NOT NULL UNIQUE,
    sortOrder       INTEGER DEFAULT 100,
    isActive        INTEGER NOT NULL DEFAULT 1
);

-- ---------------------------------------------------------------------
-- editionTypes — Типы изданий
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS editionTypes (
    editionId       INTEGER PRIMARY KEY AUTOINCREMENT,
    editionName     TEXT NOT NULL UNIQUE,
    createdBy       TEXT NOT NULL DEFAULT 'seed',
    needsReview     INTEGER NOT NULL DEFAULT 0,
    sortOrder       INTEGER DEFAULT 100,
    isActive        INTEGER NOT NULL DEFAULT 1
);

-- ---------------------------------------------------------------------
-- publishers — Издатели
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS publishers (
    publisherId     INTEGER PRIMARY KEY AUTOINCREMENT,
    publisherName   TEXT NOT NULL UNIQUE,
    sortOrder       INTEGER DEFAULT 100,
    isActive        INTEGER NOT NULL DEFAULT 1
);

-- ---------------------------------------------------------------------
-- statuses — Статусы заказов
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS statuses (
    statusId        INTEGER PRIMARY KEY AUTOINCREMENT,
    statusName      TEXT NOT NULL,
    statusType      TEXT NOT NULL CHECK (statusType IN ('purchase', 'sale')),
    sortOrder       INTEGER DEFAULT 100,
    isActive        INTEGER NOT NULL DEFAULT 1,
    UNIQUE (statusName, statusType)
);

-- ---------------------------------------------------------------------
-- mediaTypes — Типы носителей
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mediaTypes (
    mediaTypeId     INTEGER PRIMARY KEY AUTOINCREMENT,
    mediaTypeName   TEXT NOT NULL UNIQUE,
    sortOrder       INTEGER DEFAULT 100,
    isActive        INTEGER NOT NULL DEFAULT 1
);

-- ---------------------------------------------------------------------
-- ageGroups — Возрастные группы покупателей
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ageGroups (
    ageGroupId      INTEGER PRIMARY KEY AUTOINCREMENT,
    ageGroupName    TEXT NOT NULL UNIQUE,
    sortOrder       INTEGER DEFAULT 100,
    isActive        INTEGER NOT NULL DEFAULT 1
);

-- ---------------------------------------------------------------------
-- adjustmentTypes — Типы корректировок выплат
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS adjustmentTypes (
    adjustmentTypeId INTEGER PRIMARY KEY AUTOINCREMENT,
    code             TEXT NOT NULL UNIQUE,
    name             TEXT NOT NULL UNIQUE,
    sortOrder        INTEGER DEFAULT 100,
    isActive         INTEGER NOT NULL DEFAULT 1
);

-- ---------------------------------------------------------------------
-- exchangeRates — Курсы валют (история по датам)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS exchangeRates (
    exchangeRateId  INTEGER PRIMARY KEY AUTOINCREMENT,
    rateDate        TEXT NOT NULL,
    currencyId      INTEGER NOT NULL REFERENCES currencies(currencyId),
    rateToRub       REAL CHECK ( rateToRub IS NULL OR rateToRub >= 0),
    source          TEXT DEFAULT 'CBR',
    createdAt       TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (rateDate, currencyId)
);

-- =====================================================================
-- ЧАСТЬ 2: ПЛОЩАДКИ И СКЛАДЫ
-- =====================================================================

-- ---------------------------------------------------------------------
-- purchasePlatforms — Площадки закупки
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS purchasePlatforms (
    purchasePlatformId INTEGER PRIMARY KEY AUTOINCREMENT,
    code               TEXT NOT NULL UNIQUE,
    name               TEXT NOT NULL UNIQUE,
    url                TEXT,
    countryCode        TEXT,
    defaultCurrencyId  INTEGER REFERENCES currencies(currencyId),
    hasApi             INTEGER NOT NULL DEFAULT 0,
    isActive           INTEGER NOT NULL DEFAULT 1,
    sortOrder          INTEGER DEFAULT 100
);

-- ---------------------------------------------------------------------
-- marketplaces — Площадки продажи
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS marketplaces (
    marketplaceId         INTEGER PRIMARY KEY AUTOINCREMENT,
    code                  TEXT NOT NULL UNIQUE,
    name                  TEXT NOT NULL UNIQUE,
    url                   TEXT,
    countryCode           TEXT,
    defaultCurrencyId     INTEGER REFERENCES currencies(currencyId),
    defaultCommissionRate REAL,
    hasApi                INTEGER NOT NULL DEFAULT 0,
    isActive              INTEGER NOT NULL DEFAULT 1,
    sortOrder             INTEGER DEFAULT 100
);

-- ---------------------------------------------------------------------
-- warehouses — Склады
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS warehouses (
    warehouseId       INTEGER PRIMARY KEY AUTOINCREMENT,
    code              TEXT NOT NULL UNIQUE,
    name              TEXT NOT NULL UNIQUE,
    defaultCurrencyId INTEGER REFERENCES currencies(currencyId),
    sortOrder         INTEGER DEFAULT 100,
    isActive          INTEGER NOT NULL DEFAULT 1,
    createdAt         TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ---------------------------------------------------------------------
-- stores — Наши магазины на площадках
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stores (
    storeId       INTEGER PRIMARY KEY AUTOINCREMENT,
    code          TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL UNIQUE,
    marketplaceId INTEGER NOT NULL REFERENCES marketplaces(marketplaceId),
    warehouseId   INTEGER REFERENCES warehouses(warehouseId),
    hasApi        INTEGER NOT NULL DEFAULT 0,
    isActive      INTEGER NOT NULL DEFAULT 1,
    sortOrder     INTEGER DEFAULT 100
);

-- =====================================================================
-- ЧАСТЬ 3: ТОВАРЫ
-- =====================================================================

-- ---------------------------------------------------------------------
-- products — Товары
-- ---------------------------------------------------------------------
-- ВНИМАНИЕ: products.offerId УДАЛЁН. Артикулы — в offerIds.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS products (
    productId               INTEGER PRIMARY KEY AUTOINCREMENT,
    name                    TEXT,
    baseGameName            TEXT,
    description             TEXT,
    typeGoodId              INTEGER REFERENCES typeGoods(typeGoodId),
    platformId              INTEGER REFERENCES platforms(platformId),
    editionId               INTEGER REFERENCES editionTypes(editionId),
    publisherId             INTEGER REFERENCES publishers(publisherId),
    mediaTypeId             INTEGER REFERENCES mediaTypes(mediaTypeId),
    regionId                INTEGER REFERENCES regions(regionId),
    releaseYear             INTEGER CHECK (releaseYear >= 1900 AND releaseYear <= 2100),
    restore                 INTEGER NOT NULL DEFAULT 0,
    parseStatus             TEXT NOT NULL DEFAULT 'ok',
    parseNote               TEXT,
    weightG                 INTEGER CHECK (weightG IS NULL OR weightG >= 0),
    widthMm                 INTEGER CHECK (widthMm IS NULL OR widthMm >= 0),
    heightMm                INTEGER CHECK (heightMm IS NULL OR heightMm >= 0),
    lengthMm                INTEGER CHECK (lengthMm IS NULL OR lengthMm >= 0),
    photoFilename           TEXT,
    cost                    REAL CHECK (cost IS NULL OR cost >= 0),
    needsReview             INTEGER NOT NULL DEFAULT 0,  
    costCurrencyId          INTEGER REFERENCES currencies(currencyId),
    avgSellCost             REAL CHECK (avgSellCost IS NULL OR avgSellCost >= 0),
    avgSellCostUpdatedAt    TEXT,
    avgSellCostSamples      INTEGER CHECK (avgSellCostSamples IS NULL OR avgSellCostSamples >= 0),
    avgSellCostBreakdown    TEXT,
    isActive                INTEGER NOT NULL DEFAULT 1,
    createdAt               TEXT NOT NULL DEFAULT (datetime('now')),
    updatedAt               TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_products_baseGameName ON products(baseGameName);
CREATE INDEX IF NOT EXISTS idx_products_platformId ON products(platformId);
CREATE INDEX IF NOT EXISTS idx_products_typeGoodId ON products(typeGoodId);
CREATE INDEX IF NOT EXISTS idx_products_isActive ON products(isActive);
CREATE INDEX IF NOT EXISTS idx_products_parseStatus ON products(parseStatus);

-- ---------------------------------------------------------------------
-- offerIds — Артикулы (связка: externalOfferId + storeId + productId + marketplaceId)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS offerIds (
    offerLinkId     INTEGER PRIMARY KEY AUTOINCREMENT,
    externalOfferId TEXT NOT NULL,
    storeId         INTEGER NOT NULL REFERENCES stores(storeId) ON DELETE CASCADE,
    productId       INTEGER NOT NULL REFERENCES products(productId) ON DELETE CASCADE,
    marketplaceId   INTEGER NOT NULL REFERENCES marketplaces(marketplaceId),
    createdAt       TEXT NOT NULL DEFAULT (datetime('now')),
    updatedAt       TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (externalOfferId, storeId, productId, marketplaceId)
);

CREATE INDEX IF NOT EXISTS idx_offerIds_storeId ON offerIds(storeId);
CREATE INDEX IF NOT EXISTS idx_offerIds_productId ON offerIds(productId);
CREATE INDEX IF NOT EXISTS idx_offerIds_externalOfferId ON offerIds(externalOfferId);

-- ---------------------------------------------------------------------
-- listings — Листинги (карточка товара на площадке)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS listings (
    listingId       INTEGER PRIMARY KEY AUTOINCREMENT,
    storeId         INTEGER NOT NULL REFERENCES stores(storeId) ON DELETE CASCADE,
    productId       INTEGER NOT NULL REFERENCES products(productId) ON DELETE CASCADE,
    sku             TEXT,
    brand           TEXT,
    price           REAL CHECK (price IS NULL OR price >= 0),
    priceAPI        REAL CHECK (priceAPI IS NULL OR priceAPI >= 0),
    status          TEXT DEFAULT 'draft',
    errorText       TEXT,
    defectsText     TEXT,
    commissionRate  REAL CHECK (commissionRate IS NULL OR commissionRate >= 0),
    payoutAmount    REAL,
    UNIQUE (storeId, productId)
);

CREATE INDEX IF NOT EXISTS idx_listings_storeId ON listings(storeId);
CREATE INDEX IF NOT EXISTS idx_listings_productId ON listings(productId);
CREATE INDEX IF NOT EXISTS idx_listings_sku ON listings(sku);

-- ---------------------------------------------------------------------
-- productGenres — Жанры товаров (M2M)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS productGenres (
    productId   INTEGER NOT NULL REFERENCES products(productId) ON DELETE CASCADE,
    genreId     INTEGER NOT NULL,
    PRIMARY KEY (productId, genreId)
);

-- ---------------------------------------------------------------------
-- productLanguages — Языки товаров (M2M)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS productLanguages (
    productId   INTEGER NOT NULL REFERENCES products(productId) ON DELETE CASCADE,
    languageId  INTEGER NOT NULL,
    PRIMARY KEY (productId, languageId)
);

-- ---------------------------------------------------------------------
-- bundleItems — Состав сборника (M2M)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS bundleItems (
    bundleGoodId    INTEGER NOT NULL REFERENCES products(productId) ON DELETE CASCADE,
    includedGoodId  INTEGER NOT NULL REFERENCES products(productId) ON DELETE RESTRICT,
    quantity        SMALLINT NOT NULL DEFAULT 1 CHECK (quantity > 0),
    PRIMARY KEY (bundleGoodId, includedGoodId)
);

-- =====================================================================
-- ЧАСТЬ 4: СКЛАД И ДЕЙСТВИЯ
-- =====================================================================

-- ---------------------------------------------------------------------
-- stocks — Остатки на складах
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stocks (
    stockId         INTEGER PRIMARY KEY AUTOINCREMENT,
    warehouseId     INTEGER NOT NULL REFERENCES warehouses(warehouseId),
    productId       INTEGER NOT NULL REFERENCES products(productId),
    quantity        INTEGER NOT NULL CHECK (quantity >= 0) DEFAULT 0,
    countOfRepair   INTEGER NOT NULL CHECK (countOfRepair >= 0) DEFAULT 0,
    createdAt       TEXT NOT NULL DEFAULT (datetime('now')),
    updatedAt       TEXT NOT NULL DEFAULT (datetime('now'))
    
);

CREATE INDEX IF NOT EXISTS idx_stocks_warehouseId ON stocks(warehouseId);
CREATE INDEX IF NOT EXISTS idx_stocks_productId ON stocks(productId);

-- ---------------------------------------------------------------------
-- stockHistory — История изменений остатков (аудит)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stockHistory (
    historyId       INTEGER PRIMARY KEY AUTOINCREMENT,
    warehouseId     INTEGER NOT NULL REFERENCES warehouses(warehouseId),
    productId       INTEGER NOT NULL REFERENCES products(productId),
    quantityDelta   INTEGER NOT NULL,
    reasonId        INTEGER REFERENCES returnReasons(reasonId),
    sourceType      TEXT,
    sourceId        INTEGER,
    createdAt       TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_stockHistory_productId ON stockHistory(productId);
CREATE INDEX IF NOT EXISTS idx_stockHistory_warehouseId ON stockHistory(warehouseId);

-- ---------------------------------------------------------------------
-- returnReasons — Справочник причин возвратов/списаний
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS returnReasons (
    reasonId        INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT NOT NULL UNIQUE,
    name            TEXT NOT NULL UNIQUE,
    context         TEXT NOT NULL CHECK (context IN ('purchase', 'sale', 'both')),
    sortOrder       INTEGER DEFAULT 100,
    isActive        INTEGER NOT NULL DEFAULT 1
);

-- ---------------------------------------------------------------------
-- stockWriteOffs — Списания (товар не подлежит восстановлению)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stockWriteOffs (
    writeOffId      INTEGER PRIMARY KEY AUTOINCREMENT,
    productId       INTEGER NOT NULL REFERENCES products(productId),
    warehouseId     INTEGER NOT NULL REFERENCES warehouses(warehouseId),
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    reasonId        INTEGER REFERENCES returnReasons(reasonId),
    sourceType      TEXT,
    sourceId        INTEGER,
    writeOffDate    TEXT NOT NULL,
    notes           TEXT,
    createdAt       TEXT NOT NULL DEFAULT (datetime('now')),
    updatedAt       TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_stockWriteOffs_productId ON stockWriteOffs(productId);
CREATE INDEX IF NOT EXISTS idx_stockWriteOffs_writeOffDate ON stockWriteOffs(writeOffDate);

-- ---------------------------------------------------------------------
-- salesReturns — Возвраты продажи (товар вернулся)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS salesReturns (
    returnId        INTEGER PRIMARY KEY AUTOINCREMENT,
    salesOrderId    INTEGER REFERENCES salesOrders(salesOrderId),
    productId       INTEGER NOT NULL REFERENCES products(productId),
    warehouseId     INTEGER NOT NULL REFERENCES warehouses(warehouseId),
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    reasonId        INTEGER REFERENCES returnReasons(reasonId),
    returnDate      TEXT NOT NULL,
    refundAmount    REAL CHECK (refundAmount >= 0),
    notes           TEXT,
    createdAt       TEXT NOT NULL DEFAULT (datetime('now')),
    updatedAt       TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ---------------------------------------------------------------------
-- purchaseReturns — Возвраты/потери покупки
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS purchaseReturns (
    returnId        INTEGER PRIMARY KEY AUTOINCREMENT,
    purchaseOrderId INTEGER,
    productId       INTEGER NOT NULL REFERENCES products(productId),
    warehouseId     INTEGER REFERENCES warehouses(warehouseId),
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    reasonId        INTEGER REFERENCES returnReasons(reasonId),
    returnDate      TEXT NOT NULL,
    refundAmount    REAL CHECK (refundAmount >= 0),
    notes           TEXT,
    createdAt       TEXT NOT NULL DEFAULT (datetime('now')),
    updatedAt       TEXT NOT NULL DEFAULT (datetime('now'))
);

-- =====================================================================
-- ЧАСТЬ 5: ТРАНЗАКЦИИ
-- =====================================================================

-- ---------------------------------------------------------------------
-- buyers — Покупатели
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS buyers (
    buyerId         INTEGER PRIMARY KEY AUTOINCREMENT,
    buyerNickname   TEXT NOT NULL UNIQUE,
    buyerCity       TEXT,
    ageGroupId      INTEGER REFERENCES ageGroups(ageGroupId),
    isActive        INTEGER NOT NULL DEFAULT 1,
    createdAt       TEXT NOT NULL DEFAULT (datetime('now')),
    updatedAt       TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ---------------------------------------------------------------------
-- salesOrders — Заказы на продажу
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS salesOrders (
    salesOrderId        INTEGER PRIMARY KEY AUTOINCREMENT,
    buyerId             INTEGER NOT NULL REFERENCES buyers(buyerId),
    marketplaceId       INTEGER NOT NULL REFERENCES marketplaces(marketplaceId),
    marketplaceOrderId  TEXT,
    currencyId          INTEGER NOT NULL REFERENCES currencies(currencyId),
    payoutId            INTEGER REFERENCES payouts(payoutId),
    notes               TEXT,
    createdAt           TEXT NOT NULL DEFAULT (datetime('now')),
    updatedAt           TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_salesOrders_buyerId ON salesOrders(buyerId);
CREATE INDEX IF NOT EXISTS idx_salesOrders_marketplaceId ON salesOrders(marketplaceId);
CREATE INDEX IF NOT EXISTS idx_salesOrders_marketplaceOrderId ON salesOrders(marketplaceOrderId);

-- ---------------------------------------------------------------------
-- salesOrderItems — Позиции заказа
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS salesOrderItems (
    salesOrderItemId    INTEGER PRIMARY KEY AUTOINCREMENT,
    salesOrderId        INTEGER NOT NULL REFERENCES salesOrders(salesOrderId) ON DELETE CASCADE,
    productId           INTEGER NOT NULL REFERENCES products(productId),
    quantity            INTEGER NOT NULL CHECK (quantity > 0),
    salePrice           REAL NOT NULL CHECK (salePrice >= 0),
    warehouseId         INTEGER NOT NULL REFERENCES warehouses(warehouseId),
    isCancelled         INTEGER NOT NULL DEFAULT 0,  -- 1 = отменено (возврат на склад)
    notes               TEXT,
    createdAt           TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_salesOrderItems_salesOrderId ON salesOrderItems(salesOrderId);
CREATE INDEX IF NOT EXISTS idx_salesOrderItems_productId ON salesOrderItems(productId);

-- ---------------------------------------------------------------------
-- salesOrderStatusHistory — История статусов заказа
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS salesOrderStatusHistory (
    historyId       INTEGER PRIMARY KEY AUTOINCREMENT,
    salesOrderId    INTEGER NOT NULL REFERENCES salesOrders(salesOrderId) ON DELETE CASCADE,
    statusId        INTEGER NOT NULL REFERENCES statuses(statusId),
    statusDate      TEXT NOT NULL,
    comment         TEXT
);

CREATE INDEX IF NOT EXISTS idx_salesOrderStatusHistory_salesOrderId ON salesOrderStatusHistory(salesOrderId);

-- ---------------------------------------------------------------------
-- payouts — Выплаты маркетплейсов
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS payouts (
    payoutId        INTEGER PRIMARY KEY AUTOINCREMENT,
    marketplaceId   INTEGER NOT NULL REFERENCES marketplaces(marketplaceId),
    periodStart     TEXT NOT NULL,
    periodEnd       TEXT NOT NULL,
    paidAt          TEXT NOT NULL,
    totalAmount     REAL NOT NULL CHECK (totalAmount >= 0),
    reportNumber    TEXT,
    notes           TEXT,
    createdAt       TEXT NOT NULL DEFAULT (datetime('now')),
    updatedAt       TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ---------------------------------------------------------------------
-- payoutAdjustments — Детализация выплаты
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS payoutAdjustments (
    adjustmentId        INTEGER PRIMARY KEY AUTOINCREMENT,
    payoutId            INTEGER NOT NULL REFERENCES payouts(payoutId) ON DELETE CASCADE,
    salesOrderId        INTEGER NOT NULL REFERENCES salesOrders(salesOrderId),
    adjustmentTypeId    INTEGER NOT NULL REFERENCES adjustmentTypes(adjustmentTypeId),
    amount              REAL NOT NULL,
    notes               TEXT,
    createdAt           TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_payoutAdjustments_payoutId ON payoutAdjustments(payoutId);
CREATE INDEX IF NOT EXISTS idx_payoutAdjustments_salesOrderId ON payoutAdjustments(salesOrderId);

-- ---------------------------------------------------------------------
-- syncLog — Лог синхронизации
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS syncLog (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    syncType        TEXT NOT NULL,
    dateFrom        TEXT,
    dateTo          TEXT,
    recordsCount    INTEGER DEFAULT 0,
    syncedAt        TEXT NOT NULL DEFAULT (datetime('now')),
    notes           TEXT
);

-- =====================================================================
-- ГОТОВО. Все таблицы и индексы созданы (v3.2).
-- Изменения: products.offerId УДАЛЁН, добавлена offerIds (offerLinkId PK).
-- =====================================================================