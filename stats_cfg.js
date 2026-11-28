// Настройки статистики (GameAnalytics и наш сервер). КЛЮЧЕЙ ЗДЕСЬ НЕТ и быть не должно: репозиторий открытый.
// Ключи кладёт сборка отдельным файлом stats_keys.js (в .gitignore) — см. stats.js и tools/stats_keys.py.
const STATS_CFG = {
  // наш приёмник событий (server/stats/e.php на хостинге abpartners.uz); пустая строка — своя статистика выключена
  own: 'https://abpartners.uz/tw/e.php',
  // цена PRO для события покупки: валюта (ISO 4217) и сумма в сотых долях валюты (49 000 сум = 4 900 000)
  pro: { currency: 'UZS', cents: 4900000 },
};
