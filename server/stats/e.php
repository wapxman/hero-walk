<?php
// Приёмник событий игры (stats.js → own). POST, тело — JSON текстом:
//   { u: номер установки, s: номер запуска, p: web|android|ios, v: версия, l: язык, h: герой, src: откуда пришёл,
//     e: [[сколько секунд назад, вид, a, b, c, d, число], …] }
// Отвечает 204. Адрес игрока не сохраняется.
require __DIR__ . '/lib.php';
header('Access-Control-Allow-Origin: *');
header('Cache-Control: no-store');
$m = $_SERVER['REQUEST_METHOD'];
if ($m === 'OPTIONS') { header('Access-Control-Allow-Methods: POST'); header('Access-Control-Allow-Headers: content-type'); http_response_code(204); exit; }
if ($m !== 'POST') { http_response_code(405); exit; }

$raw = file_get_contents('php://input', false, null, 0, 65536);
$d = json_decode($raw, true);
if (!is_array($d) || !isset($d['e']) || !is_array($d['e'])) { http_response_code(400); exit; }
$u = isset($d['u']) ? (string)$d['u'] : '';
if (!preg_match('/^[a-z0-9]{12,32}$/', $u)) { http_response_code(400); exit; }
$s = preg_match('/^[a-z0-9]{4,16}$/', isset($d['s']) ? (string)$d['s'] : '') ? (string)$d['s'] : '0';
$p = isset($d['p']) && in_array($d['p'], ['web', 'android', 'ios', 'test'], true) ? $d['p'] : 'web';
$v = isset($d['v']) ? max(0, min(99999, (int)$d['v'])) : 0;
$l = tw_s(isset($d['l']) ? $d['l'] : '', 5);
$h = tw_s(isset($d['h']) ? $d['h'] : '', 16);
$src = tw_s(isset($d['src']) ? $d['src'] : '', 40);
$KINDS = ['open', 'hb', 'prog', 'd', 'res', 'ad', 'biz', 'err'];
$now = time();

try {
  $db = tw_db();
  $db->beginTransaction();
  // не больше 4000 событий в день с одной установки
  $q = $db->prepare('SELECT ev FROM act WHERE day = ? AND u = ?'); $q->execute([date('Y-m-d', $now), $u]);
  $left = 4000 - (int)$q->fetchColumn();
  $ins = $db->prepare('INSERT INTO ev (ts, day, u, s, p, v, l, h, k, a, b, c, d, n) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)');
  $days = [];      // день → [сессий, секунд, событий]
  $first = $now;
  foreach (array_slice($d['e'], 0, 300) as $e) {
    if ($left <= 0) break;
    if (!is_array($e) || count($e) < 2 || !in_array($e[1], $KINDS, true)) continue;
    $ts = $now - max(0, min(3 * 86400, (int)$e[0]));
    $day = date('Y-m-d', $ts);
    $k = $e[1];
    $n = isset($e[6]) && is_numeric($e[6]) ? (float)$e[6] : null;
    if (!isset($days[$day])) $days[$day] = [0, 0, 0];
    $days[$day][2]++;
    if ($ts < $first) $first = $ts;
    if ($k === 'open') $days[$day][0]++;
    if ($k === 'hb') { $days[$day][1] += max(0, min(120, (int)$n)); $left--; continue; }      // время игры копим в act, строкой не храним
    $ins->execute([$ts, $day, $u, $s, $p, $v, $l, $h, $k,
      tw_s(isset($e[2]) ? $e[2] : '', $k === 'err' ? 220 : 64), tw_s(isset($e[3]) ? $e[3] : ''), tw_s(isset($e[4]) ? $e[4] : ''), tw_s(isset($e[5]) ? $e[5] : ''), $n]);
    $left--;
  }
  if ($days) {
    $db->prepare('INSERT OR IGNORE INTO usr (u, first_ts, first_day, last_ts, p, v, l, h, src) VALUES (?,?,?,?,?,?,?,?,?)')
       ->execute([$u, $first, date('Y-m-d', $first), $now, $p, $v, $l, $h, $src]);
    $db->prepare('UPDATE usr SET last_ts = ?, p = ?, v = ?, l = ?, h = ? WHERE u = ?')->execute([$now, $p, $v, $l, $h, $u]);
    $a1 = $db->prepare('INSERT OR IGNORE INTO act (day, u, p) VALUES (?,?,?)');
    $a2 = $db->prepare('UPDATE act SET ses = ses + ?, sec = sec + ?, ev = ev + ?, p = ? WHERE day = ? AND u = ?');
    foreach ($days as $day => $x) { $a1->execute([$day, $u, $p]); $a2->execute([$x[0], $x[1], $x[2], $p, $day, $u]); }
  }
  $db->commit();
} catch (Exception $ex) { http_response_code(500); exit; }
http_response_code(204);
