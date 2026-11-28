<?php
// Своя статистика TEN WORLDS: общий код приёмника (e.php) и дешборда (dash/api.php).
// На сервере лежит в public_html/tw/. Настройки — cfg.php рядом (в git его нет): ['db' => путь к базе, 'key' => код дешборда].
// База — SQLite вне папки сайта. Личных данных нет: случайный номер установки, без адресов и имён.
date_default_timezone_set('Asia/Tashkent');

function tw_cfg() {
  static $c = null;
  if ($c === null) { $f = __DIR__ . '/cfg.php'; $c = is_file($f) ? (require $f) : []; }
  return $c;
}

function tw_db() {
  $c = tw_cfg();
  $path = isset($c['db']) ? $c['db'] : dirname($_SERVER['DOCUMENT_ROOT'], 3) . '/tw_stats/stats.db';
  $dir = dirname($path);
  if (!is_dir($dir)) @mkdir($dir, 0700, true);
  $db = new PDO('sqlite:' . $path);
  $db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
  $db->exec('PRAGMA journal_mode=WAL');
  $db->exec('PRAGMA busy_timeout=4000');
  $db->exec('PRAGMA synchronous=NORMAL');
  // ev — события; usr — установки (первое появление); act — кто играл в какой день (сессии, секунды, число событий)
  $db->exec('CREATE TABLE IF NOT EXISTS ev (id INTEGER PRIMARY KEY, ts INTEGER, day TEXT, u TEXT, s TEXT, p TEXT, v INTEGER, l TEXT, h TEXT,
    k TEXT, a TEXT, b TEXT, c TEXT, d TEXT, n REAL)');
  $db->exec('CREATE INDEX IF NOT EXISTS ev_dk ON ev (day, k)');
  $db->exec('CREATE INDEX IF NOT EXISTS ev_ka ON ev (k, a)');
  $db->exec('CREATE TABLE IF NOT EXISTS usr (u TEXT PRIMARY KEY, first_ts INTEGER, first_day TEXT, last_ts INTEGER, p TEXT, v INTEGER, l TEXT, h TEXT, src TEXT)');
  $db->exec('CREATE INDEX IF NOT EXISTS usr_fd ON usr (first_day)');
  $db->exec('CREATE TABLE IF NOT EXISTS act (day TEXT, u TEXT, p TEXT, ses INTEGER DEFAULT 0, sec INTEGER DEFAULT 0, ev INTEGER DEFAULT 0, PRIMARY KEY (day, u))');
  return $db;
}

// строка для базы: только безопасные знаки, не длиннее $max
function tw_s($x, $max = 64) {
  if (!is_string($x) && !is_int($x) && !is_float($x)) return '';
  $x = preg_replace('/[^\x20-\x7E\x{0400}-\x{04FF}]/u', '', (string)$x);
  return function_exists('mb_substr') ? mb_substr($x, 0, $max) : substr($x, 0, $max);
}
