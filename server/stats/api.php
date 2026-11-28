<?php
// Данные для дешборда TEN WORLDS. Запрос: api.php?days=30&plat=all, заголовок X-Key — код из cfg.php.
// На сервере лежит в public_html/tw/dash/ (lib.php — папкой выше).
require dirname(__DIR__) . '/lib.php';
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Robots-Tag: noindex');
$c = tw_cfg();
$key = isset($_SERVER['HTTP_X_KEY']) ? $_SERVER['HTTP_X_KEY'] : '';
if (empty($c['key']) || !hash_equals($c['key'], $key)) { http_response_code(403); echo '{"error":"key"}'; exit; }

$t0 = microtime(true);
$days = isset($_GET['days']) ? max(1, min(365, (int)$_GET['days'])) : 30;
$plat = isset($_GET['plat']) && in_array($_GET['plat'], ['android', 'ios', 'web', 'test'], true) ? $_GET['plat'] : 'all';
$today = date('Y-m-d');
$from = date('Y-m-d', strtotime("-" . ($days - 1) . " day"));
$P = $plat === 'all' ? "p <> 'test'" : "p = '" . $plat . "'";      // пробные события (test) в общий счёт не идут
$db = tw_db();
$all = function ($sql, $a = []) use ($db) { $q = $db->prepare($sql); $q->execute($a); return $q->fetchAll(PDO::FETCH_NUM); };
$one = function ($sql, $a = []) use ($db) { $q = $db->prepare($sql); $q->execute($a); return $q->fetchColumn(); };
$num = function ($rows) { foreach ($rows as $j => $r) foreach ($r as $i => $x) if ($i > 0 && is_numeric($x)) $rows[$j][$i] = $x + 0; return $rows; };

// по дням
$byDay = [];
for ($i = 0; $i < $days; $i++) { $d = date('Y-m-d', strtotime($from . " +$i day")); $byDay[$d] = ['day' => $d, 'dau' => 0, 'new' => 0, 'ses' => 0, 'min' => 0]; }
foreach ($all("SELECT day, COUNT(*), SUM(ses), SUM(sec) FROM act WHERE $P AND day >= ? GROUP BY day", [$from]) as $r)
  if (isset($byDay[$r[0]])) { $byDay[$r[0]]['dau'] = (int)$r[1]; $byDay[$r[0]]['ses'] = (int)$r[2]; $byDay[$r[0]]['min'] = round($r[3] / 60); }
foreach ($all("SELECT first_day, COUNT(*) FROM usr WHERE $P AND first_day >= ? GROUP BY first_day", [$from]) as $r)
  if (isset($byDay[$r[0]])) $byDay[$r[0]]['new'] = (int)$r[1];

// главные числа
$act = function ($n) use ($one, $P) { return (int)$one("SELECT COUNT(DISTINCT u) FROM act WHERE $P AND day >= ?", [date('Y-m-d', strtotime("-" . ($n - 1) . " day"))]); };
$ret = function ($n) use ($one, $P, $from, $today) {
  $q = "FROM usr WHERE $P AND first_day >= ? AND first_day <= date(?, '-$n day')";
  $tot = (int)$one("SELECT COUNT(*) $q", [$from, $today]);
  $back = (int)$one("SELECT COUNT(*) $q AND EXISTS (SELECT 1 FROM act a WHERE a.u = usr.u AND a.day = date(usr.first_day, '+$n day'))", [$from, $today]);
  return ['of' => $tot, 'back' => $back];
};
$sum = $all("SELECT COUNT(*), SUM(sec), SUM(ses) FROM act WHERE $P AND day >= ?", [$from])[0];
$kpi = [
  'today' => $byDay[$today]['dau'], 'yday' => (int)$one("SELECT COUNT(*) FROM act WHERE $P AND day = date(?, '-1 day')", [$today]),
  'd7' => $act(7), 'd30' => $act(30), 'total' => (int)$one("SELECT COUNT(*) FROM usr WHERE $P"),
  'new_today' => $byDay[$today]['new'], 'range' => (int)$one("SELECT COUNT(DISTINCT u) FROM act WHERE $P AND day >= ?", [$from]),
  'min_per_day' => $sum[0] ? round($sum[1] / 60 / $sum[0], 1) : 0, 'ses' => (int)$sum[2],
  'r1' => $ret(1), 'r3' => $ret(3), 'r7' => $ret(7),
];

// кто играет: срезы по игрокам, активным за период
$split = function ($col) use ($all, $num, $P, $from) {
  return $num($all("SELECT COALESCE(NULLIF($col, ''), '—'), COUNT(*) FROM usr WHERE $P AND u IN (SELECT u FROM act WHERE day >= ?) GROUP BY 1 ORDER BY 2 DESC LIMIT 12", [$from]));
};

// прохождение: сколько игроков начали мир и сколько победили босса
$funnel = [];
for ($w = 1; $w <= 10; $w++) $funnel[sprintf('World%02d', $w)] = ['w' => $w, 'start' => 0, 'boss' => 0];
foreach ($all("SELECT b, COUNT(DISTINCT u) FROM ev WHERE $P AND day >= ? AND k = 'prog' AND a = 'Start' GROUP BY b", [$from]) as $r) if (isset($funnel[$r[0]])) $funnel[$r[0]]['start'] = (int)$r[1];
foreach ($all("SELECT b, COUNT(DISTINCT u) FROM ev WHERE $P AND day >= ? AND k = 'prog' AND a = 'Complete' AND c = 'Boss' GROUP BY b", [$from]) as $r) if (isset($funnel[$r[0]])) $funnel[$r[0]]['boss'] = (int)$r[1];

$out = [
  'today' => $today, 'from' => $from, 'days' => $days, 'plat' => $plat, 'updated' => date('d.m.Y H:i'),
  'kpi' => $kpi, 'byDay' => array_values($byDay),
  'split' => ['plat' => $split('p'), 'ver' => $split('v'), 'lang' => $split('l'), 'hero' => $split('h')],
  'funnel' => array_values($funnel),
  'deaths' => [
    'total' => (int)$one("SELECT COUNT(*) FROM ev WHERE $P AND day >= ? AND k = 'd' AND a = 'Death'", [$from]),
    'worlds' => $num($all("SELECT b, COUNT(*) FROM ev WHERE $P AND day >= ? AND k = 'd' AND a = 'Death' GROUP BY b ORDER BY b", [$from])),
    'killers' => $num($all("SELECT d, COUNT(*) FROM ev WHERE $P AND day >= ? AND k = 'd' AND a = 'Death' GROUP BY d ORDER BY 2 DESC LIMIT 10", [$from])),
    'spots' => $num($all("SELECT b || ' · ' || c, COUNT(*) FROM ev WHERE $P AND day >= ? AND k = 'd' AND a = 'Death' GROUP BY b, c ORDER BY 2 DESC LIMIT 10", [$from])),
  ],
  'money' => [
    'ads' => (int)$one("SELECT COUNT(*) FROM ev WHERE $P AND day >= ? AND k = 'ad' AND a = 'Show'", [$from]),
    'ads_fail' => (int)$one("SELECT COUNT(*) FROM ev WHERE $P AND day >= ? AND k = 'ad' AND a = 'FailedShow'", [$from]),
    'ads_players' => (int)$one("SELECT COUNT(DISTINCT u) FROM ev WHERE $P AND day >= ? AND k = 'ad' AND a = 'Show'", [$from]),
    'pro' => (int)$one("SELECT COUNT(*) FROM ev WHERE $P AND day >= ? AND k = 'biz'", [$from]),
  ],
  'cine' => $num($all("SELECT b, SUM(c = 'Watched'), SUM(c = 'Skipped') FROM ev WHERE $P AND day >= ? AND k = 'd' AND a = 'Cinematic' GROUP BY b ORDER BY b", [$from])),
  'items' => $num($all("SELECT c, COUNT(*) FROM ev WHERE $P AND day >= ? AND k = 'res' AND a = 'Sink' AND b = 'Item' GROUP BY c ORDER BY 2 DESC LIMIT 10", [$from])),
  'errors' => $num($all("SELECT a, COUNT(*), COUNT(DISTINCT u), MAX(v) FROM ev WHERE $P AND day >= ? AND k = 'err' GROUP BY a ORDER BY 2 DESC LIMIT 15", [$from])),
  // продвижение: откуда пришли новые игроки (метка ?src= в ссылке), вернулись ли на другой день и дошли ли до мира 2
  'sources' => $num($all("SELECT COALESCE(NULLIF(src, ''), '—'), COUNT(*),
      SUM(EXISTS (SELECT 1 FROM act a WHERE a.u = usr.u AND a.day > usr.first_day)),
      SUM(EXISTS (SELECT 1 FROM ev e WHERE e.u = usr.u AND e.k = 'prog' AND e.b = 'World02'))
    FROM usr WHERE $P AND first_day >= ? GROUP BY 1 ORDER BY 2 DESC LIMIT 20", [$from])),
];
$out['ms'] = round((microtime(true) - $t0) * 1000);
echo json_encode($out, JSON_UNESCAPED_UNICODE);
