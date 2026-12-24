<?php
declare(strict_types=1);

/**
 * Custom Japan Tour PDF Request Form (English / Inbound)
 * Compatible with ConoHa WING PHP 7.4+ / 8.x
 *
 * Pricing & Discount Flow:
 *  - Hook Tour Guide PDF : $5 USD (includes HTTPS link + secret discount code on last page)
 *  - Custom Tour PDF     : 2-day itinerary $35 USD, +$15 USD per additional day
 *  - With Discount Code  : $30 USD for 2-day itinerary ($5 OFF, +$15 USD per additional day)
 *  - Payment Flow        : Seller receives request -> sends receipt confirmation + payment URL
 */

$config = require __DIR__ . '/config.php';
date_default_timezone_set($config['timezone']);

$hookPriceUsd       = (int)($config['hook_tour_price_usd'] ?? 5);
$baseDays           = max(1, (int)($config['base_days'] ?? 2));
$standardPriceUsd   = (int)($config['standard_price_usd'] ?? 35);
$discountedPriceUsd = (int)($config['discounted_price_usd'] ?? 30);
$extraDayPriceUsd   = (int)($config['extra_day_price_usd'] ?? 15);
$savingsUsd         = max(0, $standardPriceUsd - $discountedPriceUsd);

// Whitelist of selectable itinerary lengths
$dayOptions = [
    '2' => [
        'days'  => 2,
        'label' => '2-Day Itinerary — $' . $standardPriceUsd . ' USD ($' . $discountedPriceUsd . ' with discount code)',
    ],
    '3' => [
        'days'  => 3,
        'label' => '3-Day Itinerary — $' . ($standardPriceUsd + $extraDayPriceUsd) . ' USD ($' . ($discountedPriceUsd + $extraDayPriceUsd) . ' with code)',
    ],
    '4' => [
        'days'  => 4,
        'label' => '4-Day Itinerary — $' . ($standardPriceUsd + $extraDayPriceUsd * 2) . ' USD ($' . ($discountedPriceUsd + $extraDayPriceUsd * 2) . ' with code)',
    ],
    '5' => [
        'days'  => 5,
        'label' => '5-Day Itinerary — $' . ($standardPriceUsd + $extraDayPriceUsd * 3) . ' USD ($' . ($discountedPriceUsd + $extraDayPriceUsd * 3) . ' with code)',
    ],
    '6' => [
        'days'  => 6,
        'label' => '6-Day Itinerary — $' . ($standardPriceUsd + $extraDayPriceUsd * 4) . ' USD ($' . ($discountedPriceUsd + $extraDayPriceUsd * 4) . ' with code)',
    ],
    '7' => [
        'days'  => 7,
        'label' => '7-Day Itinerary — $' . ($standardPriceUsd + $extraDayPriceUsd * 5) . ' USD ($' . ($discountedPriceUsd + $extraDayPriceUsd * 5) . ' with code)',
    ],
    '8+' => [
        'days'  => null,
        'label' => '8+ Days — Custom Quote ($' . $standardPriceUsd . ' / $' . $discountedPriceUsd . ' base + $' . $extraDayPriceUsd . '/extra day)',
    ],
];

// Secure session cookie attributes
if (session_status() === PHP_SESSION_NONE) {
    $isHttps = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off')
        || (isset($_SERVER['HTTP_X_FORWARDED_PROTO']) && strtolower((string)$_SERVER['HTTP_X_FORWARDED_PROTO']) === 'https')
        || (isset($_SERVER['SERVER_PORT']) && (int)$_SERVER['SERVER_PORT'] === 443);

    session_set_cookie_params([
        'lifetime' => 0,
        'path'     => '/',
        'secure'   => $isHttps,
        'httponly' => true,
        'samesite' => 'Lax',
    ]);
    session_start();
}

// Ensure CSRF token exists
if (empty($_SESSION['ctr_csrf_token']) || !is_string($_SESSION['ctr_csrf_token'])) {
    $_SESSION['ctr_csrf_token'] = bin2hex(random_bytes(32));
}

/**
 * HTML-escape helper
 */
function h(string $value): string
{
    return htmlspecialchars($value, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

/**
 * Strip CR/LF to prevent email header injection
 */
function sanitize_header_value(string $value): string
{
    return trim(str_replace(["\r", "\n", "\0"], '', $value));
}

/**
 * Normalize single-line input
 */
function clean_line(string $value, int $maxLen): string
{
    $value = trim(preg_replace('/[\r\n\t]+/u', ' ', $value) ?? $value);
    if (function_exists('mb_substr')) {
        return mb_substr($value, 0, $maxLen, 'UTF-8');
    }
    return substr($value, 0, $maxLen);
}

/**
 * Normalize multi-line input
 */
function clean_multiline(string $value, int $maxLen): string
{
    $value = str_replace(["\r\n", "\r"], "\n", $value);
    $value = trim($value);
    if (function_exists('mb_substr')) {
        return mb_substr($value, 0, $maxLen, 'UTF-8');
    }
    return substr($value, 0, $maxLen);
}

/**
 * Timing-safe server-side discount code verification
 *
 * @param string $inputCode
 * @param array<int, string> $validCodes
 * @return bool
 */
function verify_discount_code(string $inputCode, array $validCodes): bool
{
    $normalized = strtoupper(trim($inputCode));
    if ($normalized === '' || empty($validCodes)) {
        return false;
    }
    foreach ($validCodes as $valid) {
        $v = strtoupper(trim((string)$valid));
        if ($v !== '' && hash_equals($v, $normalized)) {
            return true;
        }
    }
    return false;
}

/**
 * Persist request log to JSONL and CSV inside protected data/ directory
 *
 * @param array<string, mixed> $record
 * @param string $dataDir
 * @return bool
 */
function save_request_log(array $record, string $dataDir): bool
{
    if (!is_dir($dataDir)) {
        @mkdir($dataDir, 0755, true);
    }

    $ok = true;

    // 1. JSON Lines log
    $jsonlFile = rtrim($dataDir, '/\\') . '/requests.jsonl';
    $jsonLine  = json_encode($record, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    if ($jsonLine === false || @file_put_contents($jsonlFile, $jsonLine . "\n", FILE_APPEND | LOCK_EX) === false) {
        $ok = false;
    }

    // 2. UTF-8 BOM CSV log (Excel friendly)
    $csvFile  = rtrim($dataDir, '/\\') . '/requests.csv';
    $isNewCsv = !is_file($csvFile) || filesize($csvFile) === 0;
    $fp       = @fopen($csvFile, 'ab');
    if ($fp !== false) {
        if (flock($fp, LOCK_EX)) {
            if ($isNewCsv) {
                fwrite($fp, "\xEF\xBB\xBF");
                fputcsv($fp, [
                    'request_id',
                    'submitted_at',
                    'itinerary_days',
                    'invoice_amount_usd',
                    'discount_applied',
                    'discount_code',
                    'payment_url_sent',
                    'travel_dates',
                    'group_info',
                    'interests',
                    'dietary',
                    'pdf_language',
                    'email',
                    'agreed_terms',
                    'mail_admin_sent',
                    'mail_user_sent',
                    'ip_address',
                ]);
            }
            fputcsv($fp, [
                $record['request_id'],
                $record['submitted_at'],
                $record['itinerary_days'],
                $record['invoice_amount_usd'],
                $record['discount_applied'] ? 'yes' : 'no',
                $record['discount_code'],
                $record['payment_url_sent'] ? 'yes' : 'no',
                $record['travel_dates'],
                $record['group_info'],
                $record['interests'],
                $record['dietary'],
                $record['pdf_language'],
                $record['email'],
                $record['agreed_terms'] ? 'yes' : 'no',
                $record['mail_admin_sent'] ? 'yes' : 'no',
                $record['mail_user_sent'] ? 'yes' : 'no',
                $record['ip_address'],
            ]);
            fflush($fp);
            flock($fp, LOCK_UN);
        }
        fclose($fp);
    } else {
        $ok = false;
    }

    return $ok;
}

/**
 * Read a full (possibly multi-line) SMTP response
 *
 * @param resource $fp
 * @return array{code: int, text: string}
 */
function smtp_read_response($fp): array
{
    $response = '';
    $code     = 0;
    while (!feof($fp)) {
        $line = fgets($fp, 515);
        if ($line === false) {
            break;
        }
        $response .= $line;
        if (strlen($line) >= 4 && $line[3] === ' ') {
            $code = (int)substr($line, 0, 3);
            break;
        }
    }
    return ['code' => $code, 'text' => trim($response)];
}

/**
 * Send raw RFC 5322 email via authenticated SMTP (supports port 465 SSL and port 587 STARTTLS)
 *
 * @return array{ok: bool, error: string}
 */
function send_via_smtp(
    string $host,
    int $port,
    string $user,
    string $pass,
    string $fromAddress,
    string $to,
    string $rawMessage
): array {
    $transport = ($port === 465 ? 'ssl://' : 'tcp://') . $host . ':' . $port;
    $errno     = 0;
    $errstr    = '';
    $context   = stream_context_create([
        'ssl' => [
            'verify_peer'      => true,
            'verify_peer_name' => true,
            'allow_self_signed'=> false,
        ],
    ]);
    $fp = @stream_socket_client($transport, $errno, $errstr, 5, STREAM_CLIENT_CONNECT, $context);
    if ($fp === false) {
        return ['ok' => false, 'error' => 'SMTP connect failed (' . $host . ':' . $port . '): ' . $errstr . ' (' . $errno . ')'];
    }
    stream_set_timeout($fp, 5);

    $greet = smtp_read_response($fp);
    if ($greet['code'] !== 220) {
        fclose($fp);
        return ['ok' => false, 'error' => 'SMTP greeting error: ' . $greet['text']];
    }

    $sendCmd = static function (string $cmd, array $expectedCodes) use ($fp): array {
        fwrite($fp, $cmd . "\r\n");
        $res = smtp_read_response($fp);
        return [
            'ok'    => in_array($res['code'], $expectedCodes, true),
            'error' => $res['text'],
        ];
    };

    $domain = sanitize_header_value((string)($_SERVER['HTTP_HOST'] ?? 'localhost'));
    $helo   = 'EHLO ' . ($domain !== '' ? $domain : 'localhost');

    $r = $sendCmd($helo, [250]);
    if (!$r['ok']) {
        @fwrite($fp, "QUIT\r\n");
        fclose($fp);
        return ['ok' => false, 'error' => 'SMTP EHLO error: ' . $r['error']];
    }

    // Upgrade to TLS when using port 587 (STARTTLS)
    if ($port === 587) {
        $tlsRes = $sendCmd('STARTTLS', [220]);
        if (!$tlsRes['ok']) {
            @fwrite($fp, "QUIT\r\n");
            fclose($fp);
            return ['ok' => false, 'error' => 'SMTP STARTTLS error: ' . $tlsRes['error']];
        }
        $cryptoMethod = defined('STREAM_CRYPTO_METHOD_TLSv1_2_CLIENT')
            ? STREAM_CRYPTO_METHOD_TLSv1_2_CLIENT | (defined('STREAM_CRYPTO_METHOD_TLSv1_3_CLIENT') ? STREAM_CRYPTO_METHOD_TLSv1_3_CLIENT : 0)
            : STREAM_CRYPTO_METHOD_TLS_CLIENT;
        if (!@stream_socket_enable_crypto($fp, true, $cryptoMethod)) {
            fclose($fp);
            return ['ok' => false, 'error' => 'SMTP TLS handshake failed on port 587'];
        }
        $r2 = $sendCmd($helo, [250]);
        if (!$r2['ok']) {
            @fwrite($fp, "QUIT\r\n");
            fclose($fp);
            return ['ok' => false, 'error' => 'SMTP post-TLS EHLO error: ' . $r2['error']];
        }
    }

    $steps = [
        ['AUTH LOGIN', [334]],
        [base64_encode($user), [334]],
        [base64_encode($pass), [235]],
        ['MAIL FROM:<' . $fromAddress . '>', [250]],
        ['RCPT TO:<' . $to . '>', [250, 251]],
        ['DATA', [354]],
    ];

    foreach ($steps as $step) {
        $r = $sendCmd($step[0], $step[1]);
        if (!$r['ok']) {
            @fwrite($fp, "QUIT\r\n");
            fclose($fp);
            return ['ok' => false, 'error' => 'SMTP error (' . substr($step[0], 0, 12) . '): ' . $r['error']];
        }
    }

    // RFC 5321 dot-stuffing
    $stuffed = preg_replace('/^\./m', '..', str_replace(["\r\n", "\r"], "\n", $rawMessage));
    $stuffed = str_replace("\n", "\r\n", (string)$stuffed);
    fwrite($fp, $stuffed . "\r\n.\r\n");
    $dataRes = smtp_read_response($fp);

    @fwrite($fp, "QUIT\r\n");
    fclose($fp);

    if ($dataRes['code'] !== 250) {
        return ['ok' => false, 'error' => 'SMTP DATA rejected: ' . $dataRes['text']];
    }
    return ['ok' => true, 'error' => ''];
}

/**
 * Send clean RFC 5322 UTF-8 plain text email (SMTP if configured, otherwise clean mail() without duplicate MIME headers)
 *
 * @param array<string, mixed> $config
 * @return array{ok: bool, method: string, error: string}
 */
function send_utf8_mail(
    string $to,
    string $subject,
    string $body,
    string $fromAddress,
    string $fromName,
    string $replyTo,
    array $config = []
): array {
    $to          = sanitize_header_value($to);
    $fromAddress = sanitize_header_value($fromAddress);
    $fromName    = sanitize_header_value($fromName);
    $replyTo     = sanitize_header_value($replyTo);
    $subject     = sanitize_header_value($subject);

    if ($to === '' || !filter_var($to, FILTER_VALIDATE_EMAIL)) {
        return ['ok' => false, 'method' => 'none', 'error' => 'Invalid recipient email address'];
    }

    if (function_exists('mb_internal_encoding')) {
        mb_internal_encoding('UTF-8');
    }

    $encodedFromName = preg_match('/[^\x20-\x7E]/', $fromName)
        ? '=?UTF-8?B?' . base64_encode($fromName) . '?='
        : '"' . str_replace('"', '', $fromName) . '"';

    $encodedSubject = preg_match('/[^\x20-\x7E]/', $subject)
        ? '=?UTF-8?B?' . base64_encode($subject) . '?='
        : $subject;

    $fromDomain = 'conohawing.com';
    $atPos      = strrpos($fromAddress, '@');
    if ($atPos !== false) {
        $fromDomain = substr($fromAddress, $atPos + 1);
    }
    $messageId = '<' . date('YmdHis') . '.' . bin2hex(random_bytes(6)) . '@' . $fromDomain . '>';

    $normalizedBody = str_replace(["\r\n", "\r"], "\n", $body);

    // 1. Prefer authenticated SMTP if configured in .env (uses strict RFC 5321 CRLF)
    $smtpHost = trim((string)($config['smtp_host'] ?? ''));
    $smtpPort = (int)($config['smtp_port'] ?? 465);
    $smtpUser = trim((string)($config['smtp_user'] ?? ''));
    $smtpPass = trim((string)($config['smtp_password'] ?? ''));

    $smtpError = '';
    static $smtpDeadHosts = [];
    $smtpKey = $smtpHost . ':' . $smtpPort;
    if ($smtpHost !== '' && $smtpUser !== '' && $smtpPass !== '') {
        if (isset($smtpDeadHosts[$smtpKey])) {
            $smtpError = $smtpDeadHosts[$smtpKey];
        } else {
            $smtpFrom    = filter_var($smtpUser, FILTER_VALIDATE_EMAIL) ? $smtpUser : $fromAddress;
            $encodedBody = chunk_split(base64_encode($normalizedBody), 76, "\r\n");
            $smtpHeaders = [
                'Date: ' . date(DATE_RFC2822),
                'Message-ID: ' . $messageId,
                'To: ' . $to,
                'Subject: ' . $encodedSubject,
                'From: ' . $encodedFromName . ' <' . $smtpFrom . '>',
                'Reply-To: ' . $replyTo,
                'MIME-Version: 1.0',
                'Content-Type: text/plain; charset=UTF-8',
                'Content-Transfer-Encoding: base64',
                'X-Mailer: PHP/' . phpversion(),
            ];
            $rawMsg  = implode("\r\n", $smtpHeaders) . "\r\n\r\n" . $encodedBody;
            $smtpRes = send_via_smtp($smtpHost, $smtpPort, $smtpUser, $smtpPass, $smtpFrom, $to, $rawMsg);
            if ($smtpRes['ok']) {
                return ['ok' => true, 'method' => 'smtp', 'error' => ''];
            }
            $smtpError = $smtpRes['error'];
            if (strpos($smtpError, 'SMTP connect failed') === 0) {
                $smtpDeadHosts[$smtpKey] = $smtpError;
            }
        }
    }

    // 2. Fallback: native Linux mail() using LF (\n) only and a safe non-freemail From address (never spoof @gmail.com!)
    $fallbackFrom = $fromAddress;
    if (preg_match('/@(gmail\.com|googlemail\.com|yahoo\.co\.jp|yahoo\.com|icloud\.com|outlook\.com|hotmail\.com)$/i', $fallbackFrom)) {
        $fallbackFrom = 'tour@clearpathjp.com';
    }
    $mailHeaders = [
        'From: ' . $encodedFromName . ' <' . $fallbackFrom . '>',
        'Reply-To: ' . $replyTo,
        'MIME-Version: 1.0',
        'Content-Type: text/plain; charset=UTF-8',
        'Content-Transfer-Encoding: base64',
        'X-Mailer: PHP/' . phpversion(),
    ];
    $headerStr   = implode("\n", $mailHeaders);
    $mailBody    = chunk_split(base64_encode($normalizedBody), 76, "\n");
    $extraParams = filter_var($fallbackFrom, FILTER_VALIDATE_EMAIL)
        ? '-f ' . escapeshellarg($fallbackFrom)
        : '';

    error_clear_last();
    $sent = @mail($to, $encodedSubject, $mailBody, $headerStr, $extraParams);
    if ($sent) {
        return ['ok' => true, 'method' => 'mail', 'error' => $smtpError];
    }
    $lastErr = error_get_last();
    $errMsg  = is_array($lastErr) ? (string)($lastErr['message'] ?? 'mail() returned false') : 'mail() returned false';
    if ($smtpError !== '') {
        $errMsg = $smtpError . ' | mail() fallback: ' . $errMsg;
    }
    return ['ok' => false, 'method' => 'mail', 'error' => $errMsg];
}

/**
 * Send form submission JSON payload to Google Apps Script (GAS) Web App via cURL.
 * Failures are isolated and reported cleanly so email delivery and local logging never break.
 *
 * @param string $webhookUrl
 * @param array<string, string> $payload
 * @return array{ok: bool, skipped: bool, http_code: int, error: string}
 */
function send_to_gas_webhook(string $webhookUrl, array $payload): array
{
    $url = trim($webhookUrl);
    if ($url === '') {
        return ['ok' => false, 'skipped' => true, 'http_code' => 0, 'error' => 'GAS_WEBHOOK_URL not configured'];
    }
    if (!function_exists('curl_init')) {
        return ['ok' => false, 'skipped' => false, 'http_code' => 0, 'error' => 'PHP cURL extension is not available'];
    }

    $jsonBody = json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    if ($jsonBody === false) {
        return ['ok' => false, 'skipped' => false, 'http_code' => 0, 'error' => 'Failed to JSON-encode GAS payload'];
    }

    $ch = curl_init($url);
    if ($ch === false) {
        return ['ok' => false, 'skipped' => false, 'http_code' => 0, 'error' => 'curl_init failed'];
    }

    curl_setopt_array($ch, [
        CURLOPT_POST           => true,
        CURLOPT_POSTFIELDS     => $jsonBody,
        CURLOPT_HTTPHEADER     => [
            'Content-Type: application/json; charset=UTF-8',
            'Accept: application/json, text/plain, */*',
        ],
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_FOLLOWLOCATION => true,
        CURLOPT_MAXREDIRS      => 5,
        CURLOPT_CONNECTTIMEOUT => 5,
        CURLOPT_TIMEOUT        => 10,
        CURLOPT_SSL_VERIFYPEER => true,
        CURLOPT_SSL_VERIFYHOST => 2,
    ]);

    $response = curl_exec($ch);
    $curlErr  = curl_error($ch);
    $httpCode = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    if ($response === false || $curlErr !== '') {
        return [
            'ok'        => false,
            'skipped'   => false,
            'http_code' => $httpCode,
            'error'     => 'cURL error: ' . ($curlErr !== '' ? $curlErr : 'request failed'),
        ];
    }

    $respStr = trim((string)$response);
    $preview = function_exists('mb_substr') ? mb_substr($respStr, 0, 200, 'UTF-8') : substr($respStr, 0, 200);

    if ($httpCode < 200 || $httpCode >= 300) {
        return [
            'ok'        => false,
            'skipped'   => false,
            'http_code' => $httpCode,
            'error'     => 'HTTP ' . $httpCode . ($preview !== '' ? ': ' . $preview : ''),
        ];
    }

    // Check structured JSON error payloads returned by GAS (e.g. invalid token)
    $decoded = json_decode($respStr, true);
    if (is_array($decoded)) {
        $isExplicitError = (isset($decoded['ok']) && $decoded['ok'] === false)
            || (isset($decoded['success']) && $decoded['success'] === false)
            || (isset($decoded['status']) && is_string($decoded['status']) && strtolower($decoded['status']) === 'error')
            || (isset($decoded['result']) && is_string($decoded['result']) && strtolower($decoded['result']) === 'error');
        if ($isExplicitError) {
            $msg = '';
            foreach (['error', 'message', 'detail'] as $k) {
                if (isset($decoded[$k]) && is_string($decoded[$k]) && trim($decoded[$k]) !== '') {
                    $msg = trim($decoded[$k]);
                    break;
                }
            }
            return [
                'ok'        => false,
                'skipped'   => false,
                'http_code' => $httpCode,
                'error'     => 'GAS rejected payload: ' . ($msg !== '' ? $msg : $preview),
            ];
        }
    }

    return [
        'ok'        => true,
        'skipped'   => false,
        'http_code' => $httpCode,
        'error'     => '',
    ];
}

/**
 * Push custom tour request event to AI Agent Control Dashboard (https://ojuken-navi.com/agents/)
 * Non-blocking on failure so email, GAS, and local logging are never affected.
 *
 * @param string $webhookUrl
 * @param string $webhookToken
 * @param array<string, mixed> $payload
 * @return array{ok: bool, skipped: bool, http_code: int, error: string}
 */
function send_to_dashboard_webhook(string $webhookUrl, string $webhookToken, array $payload): array
{
    $url = trim($webhookUrl);
    if ($url === '' || strtolower($url) === 'off' || strtolower($url) === 'false') {
        return ['ok' => false, 'skipped' => true, 'http_code' => 0, 'error' => 'DASHBOARD_WEBHOOK_URL disabled'];
    }
    if (!function_exists('curl_init')) {
        return ['ok' => false, 'skipped' => false, 'http_code' => 0, 'error' => 'PHP cURL extension is not available'];
    }

    $jsonBody = json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    if ($jsonBody === false) {
        return ['ok' => false, 'skipped' => false, 'http_code' => 0, 'error' => 'Failed to JSON-encode dashboard payload'];
    }

    $ch = curl_init($url);
    if ($ch === false) {
        return ['ok' => false, 'skipped' => false, 'http_code' => 0, 'error' => 'curl_init failed'];
    }

    $headers = [
        'Content-Type: application/json; charset=UTF-8',
        'Accept: application/json',
    ];
    $tok = trim($webhookToken);
    if ($tok !== '') {
        $headers[] = 'X-Webhook-Token: ' . sanitize_header_value($tok);
    }

    curl_setopt_array($ch, [
        CURLOPT_POST           => true,
        CURLOPT_POSTFIELDS     => $jsonBody,
        CURLOPT_HTTPHEADER     => $headers,
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_FOLLOWLOCATION => true,
        CURLOPT_MAXREDIRS      => 3,
        CURLOPT_CONNECTTIMEOUT => 4,
        CURLOPT_TIMEOUT        => 6,
        CURLOPT_SSL_VERIFYPEER => true,
        CURLOPT_SSL_VERIFYHOST => 2,
    ]);

    $response = curl_exec($ch);
    $curlErr  = curl_error($ch);
    $httpCode = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    if ($response === false || $curlErr !== '') {
        return [
            'ok'        => false,
            'skipped'   => false,
            'http_code' => $httpCode,
            'error'     => 'cURL error: ' . ($curlErr !== '' ? $curlErr : 'request failed'),
        ];
    }

    $respStr = trim((string)$response);
    $preview = function_exists('mb_substr') ? mb_substr($respStr, 0, 200, 'UTF-8') : substr($respStr, 0, 200);
    if ($httpCode < 200 || $httpCode >= 300) {
        return [
            'ok'        => false,
            'skipped'   => false,
            'http_code' => $httpCode,
            'error'     => 'HTTP ' . $httpCode . ($preview !== '' ? ': ' . $preview : ''),
        ];
    }

    return [
        'ok'        => true,
        'skipped'   => false,
        'http_code' => $httpCode,
        'error'     => '',
    ];
}

// Optional prefill of discount code via ?code=... and referral source via ?ref=... (e.g., from hook tour PDF link)
$prefillCode = '';
if (isset($_GET['code']) && is_string($_GET['code'])) {
    $prefillCode = strtoupper(clean_line($_GET['code'], 40));
}
$prefillRef = '';
if (isset($_GET['ref']) && is_string($_GET['ref'])) {
    $prefillRef = clean_line($_GET['ref'], 100);
}

// Default form state
$formData = [
    'itinerary_days'     => '2',
    'travel_dates'       => '',
    'group_info'         => '',
    'interests'          => '',
    'dietary'            => '',
    'pdf_language'       => 'English',
    'pdf_language_other' => '',
    'email'              => '',
    'discount_code'      => $prefillCode,
    'ref'                => $prefillRef,
    'agree_terms'        => false,
];
$errors      = [];
$fieldErrors = [];
$successData = null;

// Handle PRG success view
if (isset($_GET['status']) && $_GET['status'] === 'success' && !empty($_SESSION['ctr_last_submission'])) {
    $successData = $_SESSION['ctr_last_submission'];
    unset($_SESSION['ctr_last_submission']);
}

// Handle POST submission
if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'POST') {
    // 1. Honeypot check (unchecked hidden checkbox: bots tick it, browser autofill never touches checkboxes)
    if (!empty($_POST['ctr_hp_opt'])) {
        // Silently redirect to fake success without logging or mailing spam
        $_SESSION['ctr_last_submission'] = [
            'request_id'         => 'REQ-' . date('Ymd-His'),
            'itinerary_days'     => '2 Days',
            'travel_dates'       => '',
            'group_info'         => '',
            'interests'          => '',
            'dietary'            => '',
            'pdf_language'       => '',
            'email'              => '',
            'discount_code'      => '',
            'discount_applied'   => false,
            'invoice_amount_usd' => (string)$standardPriceUsd,
            'invoice_display'    => '$' . $standardPriceUsd . ' USD',
            'payment_url'        => '',
            'is_spam_trap'       => true,
        ];
        header('Location: ./?status=success', true, 303);
        exit;
    }

    // 2. CSRF token verification
    $postedToken  = isset($_POST['csrf_token']) ? (string)$_POST['csrf_token'] : '';
    $sessionToken = isset($_SESSION['ctr_csrf_token']) ? (string)$_SESSION['ctr_csrf_token'] : '';
    if ($postedToken === '' || $sessionToken === '' || !hash_equals($sessionToken, $postedToken)) {
        $errors[] = 'Your session has expired or the request could not be verified. Please reload the page and try again.';
    }

    // 3. Same-origin Referer check (if browser sends Referer header)
    if (!empty($_SERVER['HTTP_REFERER']) && !empty($_SERVER['HTTP_HOST'])) {
        $refHost     = parse_url((string)$_SERVER['HTTP_REFERER'], PHP_URL_HOST);
        $currentHost = preg_replace('/:\d+$/', '', (string)$_SERVER['HTTP_HOST']);
        if (is_string($refHost) && $refHost !== '' && strcasecmp($refHost, (string)$currentHost) !== 0) {
            $errors[] = 'Invalid request origin detected. Please submit the form directly from this page.';
        }
    }

    // 4. Rate limit check per session
    $lastSent = isset($_SESSION['ctr_last_sent_ts']) ? (int)$_SESSION['ctr_last_sent_ts'] : 0;
    $waitSec  = (int)$config['rate_limit_seconds'] - (time() - $lastSent);
    if ($lastSent > 0 && $waitSec > 0) {
        $errors[] = 'Please wait ' . $waitSec . ' seconds before submitting another request.';
    }

    // 5. Collect and normalize fields
    $formData['itinerary_days']     = clean_line((string)($_POST['itinerary_days'] ?? '2'), 10);
    $formData['travel_dates']       = clean_line((string)($_POST['travel_dates'] ?? ''), 160);
    $formData['group_info']         = clean_line((string)($_POST['group_info'] ?? ''), 160);
    $formData['interests']          = clean_multiline((string)($_POST['interests'] ?? ''), 2500);
    $formData['dietary']            = clean_multiline((string)($_POST['dietary'] ?? ''), 600);
    $formData['pdf_language']       = clean_line((string)($_POST['pdf_language'] ?? ''), 60);
    $formData['pdf_language_other'] = clean_line((string)($_POST['pdf_language_other'] ?? ''), 80);
    $formData['email']              = clean_line((string)($_POST['email'] ?? ''), 254);
    $formData['discount_code']      = strtoupper(clean_line((string)($_POST['discount_code'] ?? ''), 40));
    $formData['ref']                = clean_line((string)($_POST['ref'] ?? ''), 100);
    $formData['agree_terms']        = isset($_POST['agree_terms']) && (string)$_POST['agree_terms'] === '1';

    // 6. Field validation
    if (!array_key_exists($formData['itinerary_days'], $dayOptions)) {
        $fieldErrors['itinerary_days'] = 'Please select your itinerary length.';
    }
    if ($formData['travel_dates'] === '') {
        $fieldErrors['travel_dates'] = 'Please enter your planned travel dates.';
    }
    if ($formData['group_info'] === '') {
        $fieldErrors['group_info'] = 'Please enter your group size and age range.';
    }
    if ($formData['interests'] === '') {
        $fieldErrors['interests'] = 'Please share at least one place, interest, or preference.';
    }
    if (!array_key_exists($formData['pdf_language'], $config['language_options'])) {
        $fieldErrors['pdf_language'] = 'Please select a valid PDF language.';
    } elseif ($formData['pdf_language'] === 'Other' && $formData['pdf_language_other'] === '') {
        $fieldErrors['pdf_language_other'] = 'Please specify your preferred language.';
    }
    if ($formData['email'] === '' || !filter_var($formData['email'], FILTER_VALIDATE_EMAIL)) {
        $fieldErrors['email'] = 'Please enter a valid email address.';
    }

    // Discount code verification (server-side only)
    $discountApplied = false;
    if ($formData['discount_code'] !== '') {
        if (verify_discount_code($formData['discount_code'], (array)($config['discount_codes'] ?? []))) {
            $discountApplied = true;
        } else {
            $fieldErrors['discount_code'] = 'That discount code does not match our records. Please check the secret code on the last page of your $' . $hookPriceUsd . ' tour guide, or leave this field blank for standard pricing ($' . $standardPriceUsd . ' for 2 days, +$' . $extraDayPriceUsd . '/extra day).';
        }
    }

    if (!$formData['agree_terms']) {
        $fieldErrors['agree_terms'] = 'You must agree to the Terms & Disclaimer before submitting.';
    }

    if (!empty($fieldErrors)) {
        $errors[] = 'Please check the highlighted fields below and try again.';
    }

    // 7. Process valid request
    if (empty($errors)) {
        $resolvedLanguage = $formData['pdf_language'] === 'Other'
            ? 'Other: ' . $formData['pdf_language_other']
            : $config['language_options'][$formData['pdf_language']];

        $selectedDayMeta = $dayOptions[$formData['itinerary_days']];
        $selectedDaysInt = $selectedDayMeta['days']; // int|null
        $basePriceUsd    = $discountApplied ? $discountedPriceUsd : $standardPriceUsd;

        if ($selectedDaysInt !== null) {
            $extraDays        = max(0, $selectedDaysInt - $baseDays);
            $invoiceAmountNum = $basePriceUsd + ($extraDays * $extraDayPriceUsd);
            $invoiceAmountStr = (string)$invoiceAmountNum;
            $invoiceDisplay   = '$' . $invoiceAmountNum . ' USD';
            $daysDisplayEn    = $selectedDaysInt . ' Days';
            $daysDisplayJa    = $selectedDaysInt . '日間' . ($extraDays > 0 ? '（基本' . $baseDays . '日 + 追加' . $extraDays . '日）' : '（基本' . $baseDays . '日間工程）');
        } else {
            $extraDays        = null;
            $invoiceAmountNum = null;
            $invoiceAmountStr = 'Custom Quote';
            $invoiceDisplay   = 'Custom Quote ($' . $basePriceUsd . ' base + $' . $extraDayPriceUsd . '/extra day)';
            $daysDisplayEn    = '8+ Days (Custom)';
            $daysDisplayJa    = '8日間以上（基本' . $baseDays . '日 $' . $basePriceUsd . ' + 追加1日ごと $' . $extraDayPriceUsd . ' で個別計算）';
        }

        // Auto-attach fixed payment URL only for exact 2-day base plans when configured in .env
        $paymentUrl = '';
        if ($selectedDaysInt === $baseDays) {
            $paymentUrl = $discountApplied
                ? trim((string)($config['payment_url_discounted'] ?? ''))
                : trim((string)($config['payment_url_standard'] ?? ''));
        }

        $requestId      = 'REQ-' . date('Ymd-His') . '-' . strtoupper(bin2hex(random_bytes(2)));
        $submittedAt    = date('Y-m-d H:i:s T');
        $submittedAtGas = date('Y/m/d H:i:s');
        $ipAddress      = (string)($_SERVER['REMOTE_ADDR'] ?? 'unknown');
        $userAgent      = clean_line((string)($_SERVER['HTTP_USER_AGENT'] ?? 'unknown'), 250);

        $dietaryDisplay = $formData['dietary'] !== '' ? $formData['dietary'] : 'None specified';

        // --- 0. Append row to Google Spreadsheet via GAS Web App (non-blocking on failure) ---
        $gasPayload = [
            'token'                => (string)($config['gas_secret_token'] ?? ''),
            'submitted_at'         => $submittedAtGas,
            'travel_dates'         => $formData['travel_dates'],
            'group_size_ages'      => $formData['group_info'],
            'must_visit_interests' => $formData['interests'],
            'dietary_restrictions' => $formData['dietary'],
            'preferred_language'   => $resolvedLanguage,
            'email'                => $formData['email'],
            'ref'                  => $formData['ref'],
        ];
        $gasRes = send_to_gas_webhook((string)($config['gas_webhook_url'] ?? ''), $gasPayload);
        $gasStatusJa = $gasRes['skipped']
            ? '未設定（.env に GAS_WEBHOOK_URL 未設定）'
            : ($gasRes['ok']
                ? '追記成功（HTTP ' . $gasRes['http_code'] . '）'
                : '追記失敗（理由: ' . $gasRes['error'] . '）');

        // --- 0b. Push real-time notification to AI Agent Control Dashboard (non-blocking) ---
        $dashboardPayload = [
            'request_id'           => $requestId,
            'submitted_at'         => $submittedAtGas,
            'itinerary_days'       => $daysDisplayEn,
            'invoice_amount_usd'   => $invoiceAmountStr,
            'discount_applied'     => $discountApplied,
            'discount_code'        => $discountApplied ? $formData['discount_code'] : '',
            'travel_dates'         => $formData['travel_dates'],
            'group_size_ages'      => $formData['group_info'],
            'must_visit_interests' => $formData['interests'],
            'dietary_restrictions' => $formData['dietary'],
            'preferred_language'   => $resolvedLanguage,
            'email'                => $formData['email'],
            'ref'                  => $formData['ref'],
        ];
        $dashRes = send_to_dashboard_webhook(
            (string)($config['dashboard_webhook_url'] ?? ''),
            (string)($config['dashboard_webhook_token'] ?? ''),
            $dashboardPayload
        );
        $dashStatusJa = $dashRes['skipped']
            ? '無効設定'
            : ($dashRes['ok']
                ? '通知成功（HTTP ' . $dashRes['http_code'] . '）'
                : '通知失敗（理由: ' . $dashRes['error'] . '）');

        $priceSummaryJa = $discountApplied
            ? $invoiceDisplay . '（' . $daysDisplayJa . ' / フック購入者割引 $' . $savingsUsd . ' OFF 適用 / 合言葉一致: ' . $formData['discount_code'] . '）'
            : $invoiceDisplay . '（' . $daysDisplayJa . ' / 通常価格）';

        $priceSummaryEn = $discountApplied
            ? $invoiceDisplay . ' (' . $daysDisplayEn . ' - $' . $savingsUsd . ' OFF Hook Tour Buyer Discount applied, Code: ' . $formData['discount_code'] . ')'
            : $invoiceDisplay . ' (' . $daysDisplayEn . ' - Standard Pricing: $' . $standardPriceUsd . ' for 2 days, +$' . $extraDayPriceUsd . '/extra day)';

        $subjectTag = $discountApplied
            ? '[' . $invoiceDisplay . ' / ' . $daysDisplayEn . ' / 割引: ' . $formData['discount_code'] . ']'
            : '[' . $invoiceDisplay . ' / ' . $daysDisplayEn . ' / 通常]';

        // --- 1. Auto-reply email to requester (send first so delivery status can be reported to admin) ---
        $userSubject = $paymentUrl !== ''
            ? 'Custom Japan Tour Request Received & Payment Link (' . $requestId . ')'
            : 'We received your Custom Japan Tour Request (' . $requestId . ')';

        $paymentSectionLines = $paymentUrl !== ''
            ? [
                '----------------------------------------------------',
                'INVOICE & SECURE PAYMENT LINK',
                '----------------------------------------------------',
                'Invoice Amount : ' . $priceSummaryEn,
                'Payment URL    : ' . $paymentUrl,
                '',
                'Once your payment is completed, our team will craft and email your',
                'custom Japan travel guide PDF in ' . $resolvedLanguage . '.',
            ]
            : [
                '----------------------------------------------------',
                'NEXT STEPS (Receipt Confirmation & Payment Link)',
                '----------------------------------------------------',
                'Estimated Invoice: ' . $priceSummaryEn,
                '',
                '1. Our team has received your request and will review your details',
                '   within 24-48 hours.',
                '2. We will email you our official receipt confirmation together with',
                '   your secure payment URL for ' . $invoiceDisplay . '.',
                '3. Once your payment is confirmed, we will craft and deliver your',
                '   custom travel guide PDF in ' . $resolvedLanguage . '.',
            ];

        $userBody = implode("\n", array_merge([
            'Hello,',
            '',
            'Thank you for submitting your Custom Japan Tour PDF request!',
            'We have received your travel details.',
            '',
        ], $paymentSectionLines, [
            '',
            'Reference ID: ' . $requestId,
            'Submitted At: ' . $submittedAt,
            '',
            '----------------------------------------------------',
            'SUMMARY OF YOUR REQUEST',
            '----------------------------------------------------',
            'Itinerary Length       : ' . $daysDisplayEn,
            'Invoice Amount         : ' . $priceSummaryEn,
            'Travel Dates           : ' . $formData['travel_dates'],
            'Group Size & Ages      : ' . $formData['group_info'],
            'Preferred PDF Language : ' . $resolvedLanguage,
            'Dietary Restrictions   : ' . $dietaryDisplay,
            'Must-Visit / Interests :',
            $formData['interests'],
            '',
            '----------------------------------------------------',
            'IMPORTANT REMINDER',
            '----------------------------------------------------',
            '- Submitting this form does not automatically charge your card.',
            '- Once payment is completed and guide production begins,',
            '  cancellations and refunds are generally not available.',
            '',
            'Warm regards,',
            $config['brand_name'],
        ]));

        $userMailRes  = send_utf8_mail(
            $formData['email'],
            $userSubject,
            $userBody,
            $config['mail_from_address'],
            $config['mail_from_name'],
            $config['mail_reply_to'],
            $config
        );
        $userMailSent = $userMailRes['ok'];

        // Brief pause before sending second email to avoid simultaneous-burst throttling on shared MTA
        usleep(500000);

        $userMailStatusJa = $userMailSent
            ? '送信成功（方式: ' . $userMailRes['method'] . ' / 宛先: ' . $formData['email'] . ($userMailRes['error'] !== '' ? ' / SMTP警告: ' . $userMailRes['error'] : '') . '）'
            : '送信失敗（方式: ' . $userMailRes['method'] . ' / 理由: ' . $userMailRes['error'] . '）';

        // --- 2. Admin notification email (includes customer auto-reply status + ready-to-reply template) ---
        $adminSubject = '[Custom Tour Request] ' . $subjectTag . ' ' . $requestId . ' (' . $resolvedLanguage . ')';

        $paymentUrlForTemplate = $paymentUrl !== ''
            ? $paymentUrl
            : '[ここに ' . $invoiceDisplay . ' 用の決済用URL / 請求書URL を貼り付け]';

        $autoSentNote = $paymentUrl !== ''
            ? '※ .env に決済用URLが設定されているため、自動返信メールに決済用URLを同梱送信済みです。'
            : '※ 決済用URLは未自動送信です。内容確認後、下記の返信テンプレートに ' . $invoiceDisplay . ' の決済用URLを貼ってそのまま返信してください。';

        $adminBody = implode("\n", [
            '新しいカスタムツアー作成リクエストを受信しました。',
            '====================================================',
            '受付ID (Request ID)  : ' . $requestId,
            '受信日時 (Timestamp) : ' . $submittedAt,
            '行程日数 (Length)    : ' . $daysDisplayJa,
            '請求金額 (Invoice)   : ' . $priceSummaryJa,
            'お客様自動返信       : ' . $userMailStatusJa,
            'スプレッドシート連携 : ' . $gasStatusJa,
            '統制ダッシュボード   : ' . $dashStatusJa,
            '流入元 (ref)         : ' . ($formData['ref'] !== '' ? $formData['ref'] : 'None'),
            '====================================================',
            $autoSentNote,
            '',
            '1. Itinerary Length & Travel Dates (希望日数・旅行日程):',
            $daysDisplayEn . ' / ' . $formData['travel_dates'],
            '',
            '2. Group Size & Ages (参加人数・年齢層):',
            $formData['group_info'],
            '',
            '3. Must-Visit or Interests (行きたい場所・興味・避けたいこと):',
            $formData['interests'],
            '',
            '4. Dietary Restrictions (食事制限・NG食材):',
            $dietaryDisplay,
            '',
            '5. Preferred PDF Language (希望PDF言語):',
            $resolvedLanguage,
            '',
            '6. Customer Email (返信先メール):',
            $formData['email'],
            '',
            '7. Discount Code (フックツアー合言葉):',
            $discountApplied
                ? $formData['discount_code'] . ' (VERIFIED -> Base $' . $discountedPriceUsd . ' USD)'
                : 'None (Standard -> Base $' . $standardPriceUsd . ' USD)',
            '',
            '====================================================',
            '▼ お客様への「受領連絡＋決済用URL送付」返信テンプレート',
            '（このメールにそのまま返信して以下をコピペ・URL差し替えで送信できます）',
            '====================================================',
            'Subject: Re: Your Custom Japan Tour Request & Payment Link (' . $requestId . ')',
            '',
            'Hello,',
            '',
            'Thank you for your Custom Japan Tour PDF request (' . $requestId . ')!',
            'We have reviewed your ' . $daysDisplayEn . ' travel details and would be delighted to create your custom guide in ' . $resolvedLanguage . '.',
            '',
            'Invoice Amount: ' . $priceSummaryEn,
            'Secure Payment Link (' . $invoiceDisplay . '):',
            $paymentUrlForTemplate,
            '',
            'Once your payment is confirmed, we will begin crafting your bespoke PDF guide and deliver it to this email address.',
            '',
            'Warm regards,',
            $config['brand_name'],
            '',
            '----------------------------------------------------',
            'Terms & Disclaimer Agreed : YES',
            'Client IP                 : ' . $ipAddress,
            'User-Agent                : ' . $userAgent,
            '----------------------------------------------------',
        ]);

        $adminMailRes  = send_utf8_mail(
            $config['admin_email'],
            $adminSubject,
            $adminBody,
            $config['mail_from_address'],
            $config['mail_from_name'],
            $formData['email'],
            $config
        );
        $adminMailSent = $adminMailRes['ok'];

        // --- Always persist backup log in protected data/ folder ---
        $record = [
            'request_id'         => $requestId,
            'submitted_at'       => $submittedAt,
            'itinerary_days'     => $daysDisplayEn,
            'invoice_amount_usd' => $invoiceAmountStr,
            'discount_applied'   => $discountApplied,
            'discount_code'      => $discountApplied ? $formData['discount_code'] : '',
            'payment_url_sent'   => $paymentUrl !== '',
            'travel_dates'       => $formData['travel_dates'],
            'group_info'         => $formData['group_info'],
            'interests'          => $formData['interests'],
            'dietary'            => $dietaryDisplay,
            'pdf_language'       => $resolvedLanguage,
            'email'              => $formData['email'],
            'ref'                => $formData['ref'],
            'agreed_terms'       => true,
            'gas_sent'           => $gasRes['ok'],
            'gas_http_code'      => $gasRes['http_code'],
            'gas_error'          => $gasRes['error'],
            'dashboard_sent'     => $dashRes['ok'],
            'dashboard_http_code'=> $dashRes['http_code'],
            'dashboard_error'    => $dashRes['error'],
            'mail_admin_sent'    => $adminMailSent,
            'mail_admin_method'  => $adminMailRes['method'],
            'mail_admin_error'   => $adminMailRes['error'],
            'mail_user_sent'     => $userMailSent,
            'mail_user_method'   => $userMailRes['method'],
            'mail_user_error'    => $userMailRes['error'],
            'env_loaded'         => !empty($config['env_loaded']),
            'smtp_configured'    => (trim((string)($config['smtp_host'] ?? '')) !== '' && trim((string)($config['smtp_user'] ?? '')) !== '' && trim((string)($config['smtp_password'] ?? '')) !== ''),
            'ip_address'         => $ipAddress,
            'user_agent'         => $userAgent,
        ];

        $logSaved = save_request_log($record, $config['data_dir']);

        if (!$logSaved && !$adminMailSent) {
            $errors[] = 'We encountered a temporary server issue while saving your request. Please try again shortly.';
        } else {
            // Rotate CSRF token and record rate-limit timestamp
            $_SESSION['ctr_csrf_token']   = bin2hex(random_bytes(32));
            $_SESSION['ctr_last_sent_ts'] = time();
            $_SESSION['ctr_last_submission'] = [
                'request_id'         => $requestId,
                'itinerary_days'     => $daysDisplayEn,
                'travel_dates'       => $formData['travel_dates'],
                'group_info'         => $formData['group_info'],
                'interests'          => $formData['interests'],
                'dietary'            => $dietaryDisplay,
                'pdf_language'       => $resolvedLanguage,
                'email'              => $formData['email'],
                'discount_code'      => $discountApplied ? $formData['discount_code'] : '',
                'discount_applied'   => $discountApplied,
                'invoice_amount_usd' => $invoiceAmountStr,
                'invoice_display'    => $invoiceDisplay,
                'payment_url'        => $paymentUrl,
                'is_spam_trap'       => false,
            ];
            header('Location: ./?status=success', true, 303);
            exit;
        }
    }
}
?>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Custom Japan Tour PDF Request (2 Days $<?= $standardPriceUsd ?> / +$<?= $extraDayPriceUsd ?>/day) | <?= h($config['brand_name']) ?></title>
  <meta name="description" content="Request a tailor-made Japan travel itinerary PDF: 2-day itinerary $<?= $standardPriceUsd ?> USD (+$<?= $extraDayPriceUsd ?> per additional day), or $<?= $discountedPriceUsd ?> USD for 2 days with a discount code.">
  <meta name="robots" content="noindex, nofollow">
  <link rel="stylesheet" href="style.css">
</head>
<body>

  <!-- Header -->
  <header class="site-header">
    <div class="header-inner">
      <a href="../index.html" class="brand">
        <div class="brand-mark" aria-hidden="true">CP</div>
        <div class="brand-text">
          <span class="brand-title"><?= h($config['brand_name']) ?></span>
          <span class="brand-sub">Bespoke Japan Travel Guide PDFs</span>
        </div>
      </a>
      <span class="header-badge">2 Days $<?= $standardPriceUsd ?> (+$<?= $extraDayPriceUsd ?>/day) &middot; Code $<?= $discountedPriceUsd ?></span>
    </div>
  </header>

  <!-- Hero & Pricing + 3-Step Flow -->
  <section class="hero">
    <div class="hero-inner">
      <span class="hero-eyebrow">Tailor-Made Digital Itinerary</span>
      <h1>Request Your Custom Japan Tour PDF</h1>
      <p class="hero-lead">
        Want a personalized itinerary crafted around your pace, favorite neighborhoods, and food preferences? Tell us about your trip—including crowd-avoidance timing, local hidden gems, and dietary-safe spots.
      </p>

      <!-- Transparent Pricing Banner (2-Day $35, +$15/extra day, $30 with discount code) -->
      <div class="pricing-banner" aria-label="Custom Tour Pricing">
        <div class="price-tier">
          <span class="price-tier-label">Standard Pricing (2-Day Itinerary)</span>
          <div class="price-tier-amount">$<?= $standardPriceUsd ?> <span class="price-currency">USD / 2 days</span></div>
          <p class="price-tier-extra">
            <strong>+$<?= $extraDayPriceUsd ?> USD</strong> for each additional day (Day 3+)
          </p>
          <p class="price-tier-note">
            Example: 2 Days = $<?= $standardPriceUsd ?> &middot; 3 Days = $<?= $standardPriceUsd + $extraDayPriceUsd ?> &middot; 4 Days = $<?= $standardPriceUsd + ($extraDayPriceUsd * 2) ?>
          </p>
        </div>
        <div class="price-tier price-tier-special">
          <span class="price-tier-badge">Discount Code Offer &middot; Save $<?= $savingsUsd ?></span>
          <span class="price-tier-label">Have a Discount Code? ($<?= $hookPriceUsd ?> Guide Buyers)</span>
          <div class="price-tier-amount">
            <span class="price-strike" aria-label="Regular 2-day price $<?= $standardPriceUsd ?>">$<?= $standardPriceUsd ?></span>
            $<?= $discountedPriceUsd ?> <span class="price-currency">USD / 2 days</span>
          </div>
          <p class="price-tier-extra">
            <strong>+$<?= $extraDayPriceUsd ?> USD</strong> for each additional day (3 Days = $<?= $discountedPriceUsd + $extraDayPriceUsd ?>, 4 Days = $<?= $discountedPriceUsd + ($extraDayPriceUsd * 2) ?>)
          </p>
          <p class="price-tier-note">
            Enter the <strong>secret discount code</strong> from the last page of our $<?= $hookPriceUsd ?> tour guide below—your 2-day custom tour drops to <strong>$<?= $discountedPriceUsd ?> USD</strong>!
          </p>
        </div>
      </div>

      <div class="steps-grid" aria-label="How it works">
        <div class="step-card">
          <div class="step-num" aria-hidden="true">1</div>
          <div class="step-body">
            <h2>Submit your request</h2>
            <p>Choose your trip length &amp; preferences below (and enter your discount code if you have one). No charge today.</p>
          </div>
        </div>
        <div class="step-card">
          <div class="step-num" aria-hidden="true">2</div>
          <div class="step-body">
            <h2>Confirmation &amp; Payment URL</h2>
            <p>Once we receive your request, we email your confirmation together with your secure payment link ($<?= $standardPriceUsd ?> for 2 days, +$<?= $extraDayPriceUsd ?>/extra day, or $<?= $discountedPriceUsd ?> base with valid code).</p>
          </div>
        </div>
        <div class="step-card">
          <div class="step-num" aria-hidden="true">3</div>
          <div class="step-body">
            <h2>Receive Custom PDF</h2>
            <p>Once payment is confirmed, we craft and deliver your print-ready guide PDF in your chosen language.</p>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- Main Content -->
  <main class="main-container">
    <div class="card">

      <?php if ($successData !== null): ?>
        <!-- Success / Thank You View -->
        <?php
          $sInvoiceDisplay = (string)($successData['invoice_display'] ?? ('$' . $standardPriceUsd . ' USD'));
          $sDays           = (string)($successData['itinerary_days'] ?? '2 Days');
          $sDiscount       = !empty($successData['discount_applied']);
          $sCode           = (string)($successData['discount_code'] ?? '');
          $sPayUrl         = (string)($successData['payment_url'] ?? '');
        ?>
        <div class="success-panel" role="status" aria-live="polite">
          <div class="success-icon" aria-hidden="true">&#10003;</div>
          <h2>Thank You! Your Request Has Been Received.</h2>
          <p class="success-lead">
            <?php if ($sPayUrl !== ''): ?>
              We have sent a confirmation email with your secure payment link for <strong><?= h($sInvoiceDisplay) ?></strong> to your inbox.
            <?php else: ?>
              We have sent a receipt email to your inbox. Once our team reviews your request, we will reply within <strong>24–48 hours</strong> with our confirmation and your secure payment URL for <strong><?= h($sInvoiceDisplay) ?></strong>.
            <?php endif; ?>
            <br>No payment has been charged automatically.
          </p>

          <div class="ref-row">
            <div class="ref-box">
              Reference ID
              <strong><?= h((string)$successData['request_id']) ?></strong>
            </div>
            <div class="ref-box <?= $sDiscount ? 'ref-box-discount' : '' ?>">
              Invoice Amount (<?= h($sDays) ?>)
              <strong><?= h($sInvoiceDisplay) ?><?= $sDiscount ? ' ($' . $savingsUsd . ' OFF Applied!)' : '' ?></strong>
            </div>
          </div>

          <?php if ($sPayUrl !== '' && empty($successData['is_spam_trap'])): ?>
            <div class="pay-cta-box">
              <p>Ready to start right away? You can also open your secure payment page below:</p>
              <a href="<?= h($sPayUrl) ?>" class="btn-submit btn-pay-link" target="_blank" rel="noopener noreferrer">
                Proceed to Payment (<?= h($sInvoiceDisplay) ?>) &rarr;
              </a>
            </div>
          <?php endif; ?>

          <?php if (empty($successData['is_spam_trap'])): ?>
            <div class="summary-box">
              <h3>Your Submitted Details</h3>
              <dl class="summary-list">
                <div class="summary-row">
                  <dt>Itinerary Length &amp; Price</dt>
                  <dd>
                    <?= h($sDays) ?> &middot; <?= h($sInvoiceDisplay) ?>
                    <?php if ($sDiscount): ?>
                      (Discount Code: <?= h($sCode) ?>)
                    <?php endif; ?>
                  </dd>
                </div>
                <div class="summary-row">
                  <dt>Travel Dates</dt>
                  <dd><?= h((string)$successData['travel_dates']) ?></dd>
                </div>
                <div class="summary-row">
                  <dt>Group Size &amp; Ages</dt>
                  <dd><?= h((string)$successData['group_info']) ?></dd>
                </div>
                <div class="summary-row">
                  <dt>Must-Visit or Interests</dt>
                  <dd><?= h((string)$successData['interests']) ?></dd>
                </div>
                <div class="summary-row">
                  <dt>Dietary Restrictions</dt>
                  <dd><?= h((string)$successData['dietary']) ?></dd>
                </div>
                <div class="summary-row">
                  <dt>Preferred PDF Language</dt>
                  <dd><?= h((string)$successData['pdf_language']) ?></dd>
                </div>
                <div class="summary-row">
                  <dt>Email</dt>
                  <dd><?= h((string)$successData['email']) ?></dd>
                </div>
              </dl>
            </div>
          <?php endif; ?>

          <p class="submit-note" style="margin-bottom: 18px;">
            Didn't receive our confirmation email within a few minutes? Please check your spam or junk folder.
          </p>

          <a href="./" class="btn-secondary">Submit Another Request</a>
        </div>

      <?php else: ?>
        <!-- Request Form View -->
        <div class="card-intro">
          <h2>Tell Us About Your Ideal Japan Trip</h2>
          <p>
            <strong>2-day itinerary: $<?= $standardPriceUsd ?> USD</strong> (<strong>$<?= $discountedPriceUsd ?> USD</strong> with discount code) &middot; <strong>+$<?= $extraDayPriceUsd ?> USD per additional day</strong>. Takes about 2 minutes.
          </p>
        </div>

        <?php if (!empty($errors)): ?>
          <div class="alert alert-error" role="alert" id="formErrorSummary" tabindex="-1">
            <strong>Please review the following:</strong>
            <ul>
              <?php foreach ($errors as $err): ?>
                <li><?= h($err) ?></li>
              <?php endforeach; ?>
            </ul>
          </div>
        <?php endif; ?>

        <form method="post" action="./" novalidate id="customTourForm">
          <!-- CSRF Token & Referral Parameter -->
          <input type="hidden" name="csrf_token" value="<?= h((string)$_SESSION['ctr_csrf_token']) ?>">
          <input type="hidden" name="ref" value="<?= h($formData['ref']) ?>">

          <!-- Honeypot Anti-Spam Field (Checkbox prevents Chrome/browser autofill false positives) -->
          <div class="hp-field" aria-hidden="true">
            <label for="ctr_hp_opt">Leave this unchecked</label>
            <input type="checkbox" id="ctr_hp_opt" name="ctr_hp_opt" value="1" tabindex="-1">
          </div>

          <!-- 1. Itinerary Length (Days) -->
          <div class="form-group">
            <label class="form-label" for="itinerary_days">
              <span>1. Itinerary Length (Number of Days)</span>
              <span class="badge-required">Required</span>
            </label>
            <span class="form-hint" id="hint_itinerary_days">
              Base 2-day itinerary is <strong>$<?= $standardPriceUsd ?> USD</strong> (<strong>$<?= $discountedPriceUsd ?> USD</strong> with discount code), plus <strong>$<?= $extraDayPriceUsd ?> USD</strong> for each additional day.
            </span>
            <select
              id="itinerary_days"
              name="itinerary_days"
              class="form-control<?= isset($fieldErrors['itinerary_days']) ? ' is-invalid' : '' ?>"
              aria-describedby="hint_itinerary_days<?= isset($fieldErrors['itinerary_days']) ? ' err_itinerary_days' : '' ?>"
              <?= isset($fieldErrors['itinerary_days']) ? 'aria-invalid="true"' : '' ?>
              required
            >
              <?php foreach ($dayOptions as $dayVal => $meta): ?>
                <option value="<?= h((string)$dayVal) ?>"<?= $formData['itinerary_days'] === (string)$dayVal ? ' selected' : '' ?>>
                  <?= h($meta['label']) ?>
                </option>
              <?php endforeach; ?>
            </select>
            <?php if (isset($fieldErrors['itinerary_days'])): ?>
              <div class="field-error" id="err_itinerary_days"><?= h($fieldErrors['itinerary_days']) ?></div>
            <?php endif; ?>
          </div>

          <!-- 2. Travel Dates -->
          <div class="form-group">
            <label class="form-label" for="travel_dates">
              <span>2. Travel Dates</span>
              <span class="badge-required">Required</span>
            </label>
            <span class="form-hint" id="hint_travel_dates">Enter your planned travel dates (approximate dates or season are completely fine).</span>
            <input
              type="text"
              id="travel_dates"
              name="travel_dates"
              class="form-control<?= isset($fieldErrors['travel_dates']) ? ' is-invalid' : '' ?>"
              value="<?= h($formData['travel_dates']) ?>"
              placeholder="e.g., May 10–12, 2027 or Late October"
              maxlength="160"
              enterkeyhint="next"
              aria-describedby="hint_travel_dates<?= isset($fieldErrors['travel_dates']) ? ' err_travel_dates' : '' ?>"
              <?= isset($fieldErrors['travel_dates']) ? 'aria-invalid="true"' : '' ?>
              required
            >
            <?php if (isset($fieldErrors['travel_dates'])): ?>
              <div class="field-error" id="err_travel_dates"><?= h($fieldErrors['travel_dates']) ?></div>
            <?php endif; ?>
          </div>

          <!-- 3. Group Size & Ages -->
          <div class="form-group">
            <label class="form-label" for="group_info">
              <span>3. Group Size &amp; Ages</span>
              <span class="badge-required">Required</span>
            </label>
            <span class="form-hint" id="hint_group_info">Knowing who is traveling helps us tailor walking pace, rest stops, and atmosphere.</span>
            <input
              type="text"
              id="group_info"
              name="group_info"
              class="form-control<?= isset($fieldErrors['group_info']) ? ' is-invalid' : '' ?>"
              value="<?= h($formData['group_info']) ?>"
              placeholder="e.g., 2 Adults (30s), 1 Teen (14)"
              maxlength="160"
              enterkeyhint="next"
              aria-describedby="hint_group_info<?= isset($fieldErrors['group_info']) ? ' err_group_info' : '' ?>"
              <?= isset($fieldErrors['group_info']) ? 'aria-invalid="true"' : '' ?>
              required
            >
            <?php if (isset($fieldErrors['group_info'])): ?>
              <div class="field-error" id="err_group_info"><?= h($fieldErrors['group_info']) ?></div>
            <?php endif; ?>
          </div>

          <!-- 4. Must-Visit or Interests -->
          <div class="form-group">
            <label class="form-label" for="interests">
              <span>4. Must-Visit or Interests</span>
              <span class="badge-required">Required</span>
            </label>
            <span class="form-hint" id="hint_interests">Share areas you want to explore, themes you love, budget feel (budget / mid-range / luxury), or anything you want to avoid.</span>
            <textarea
              id="interests"
              name="interests"
              class="form-control<?= isset($fieldErrors['interests']) ? ' is-invalid' : '' ?>"
              placeholder="e.g., Asakusa &amp; Ueno, sumo-related chanko nabe, local coffee shops, Japanese kitchen knives, quiet shrines. Prefer less walking and avoiding peak tourist crowds."
              maxlength="2500"
              aria-describedby="hint_interests<?= isset($fieldErrors['interests']) ? ' err_interests' : '' ?>"
              <?= isset($fieldErrors['interests']) ? 'aria-invalid="true"' : '' ?>
              required
            ><?= h($formData['interests']) ?></textarea>
            <?php if (isset($fieldErrors['interests'])): ?>
              <div class="field-error" id="err_interests"><?= h($fieldErrors['interests']) ?></div>
            <?php endif; ?>
          </div>

          <!-- 5. Dietary Restrictions -->
          <div class="form-group">
            <label class="form-label" for="dietary">
              <span>5. Dietary Restrictions</span>
              <span class="badge-optional">Optional</span>
            </label>
            <span class="form-hint" id="hint_dietary">Allergies, vegetarian/vegan, halal-friendly, no pork, gluten-free, etc.</span>
            <input
              type="text"
              id="dietary"
              name="dietary"
              class="form-control"
              value="<?= h($formData['dietary']) ?>"
              placeholder="e.g., No pork, vegetarian, halal-friendly, shellfish allergy (Leave blank if none)"
              maxlength="600"
              enterkeyhint="next"
              aria-describedby="hint_dietary"
            >
          </div>

          <!-- 6. Preferred PDF Language -->
          <div class="form-group">
            <label class="form-label" for="pdf_language">
              <span>6. Preferred PDF Language</span>
              <span class="badge-required">Required</span>
            </label>
            <span class="form-hint" id="hint_pdf_language">Choose the language you would like your custom guide PDF written in.</span>
            <select
              id="pdf_language"
              name="pdf_language"
              class="form-control<?= isset($fieldErrors['pdf_language']) ? ' is-invalid' : '' ?>"
              aria-describedby="hint_pdf_language<?= isset($fieldErrors['pdf_language']) ? ' err_pdf_language' : '' ?>"
              <?= isset($fieldErrors['pdf_language']) ? 'aria-invalid="true"' : '' ?>
              required
            >
              <?php foreach ($config['language_options'] as $val => $label): ?>
                <option value="<?= h($val) ?>"<?= $formData['pdf_language'] === $val ? ' selected' : '' ?>>
                  <?= h($label) ?>
                </option>
              <?php endforeach; ?>
            </select>
            <?php if (isset($fieldErrors['pdf_language'])): ?>
              <div class="field-error" id="err_pdf_language"><?= h($fieldErrors['pdf_language']) ?></div>
            <?php endif; ?>

            <div class="other-lang-wrap<?= $formData['pdf_language'] === 'Other' ? ' is-visible' : '' ?>" id="otherLangWrap">
              <label class="sr-only" for="pdf_language_other">Specify preferred language</label>
              <input
                type="text"
                id="pdf_language_other"
                name="pdf_language_other"
                class="form-control<?= isset($fieldErrors['pdf_language_other']) ? ' is-invalid' : '' ?>"
                value="<?= h($formData['pdf_language_other']) ?>"
                placeholder="Please specify your language (e.g., Deutsch, Italiano, ไทย)"
                maxlength="80"
                enterkeyhint="next"
                <?= isset($fieldErrors['pdf_language_other']) ? 'aria-invalid="true"' : '' ?>
              >
              <?php if (isset($fieldErrors['pdf_language_other'])): ?>
                <div class="field-error"><?= h($fieldErrors['pdf_language_other']) ?></div>
              <?php endif; ?>
            </div>
          </div>

          <!-- 7. Email -->
          <div class="form-group">
            <label class="form-label" for="email">
              <span>7. Email</span>
              <span class="badge-required">Required</span>
            </label>
            <span class="form-hint" id="hint_email">We will send your receipt confirmation, secure payment URL, and final custom PDF to this email address.</span>
            <input
              type="email"
              id="email"
              name="email"
              class="form-control<?= isset($fieldErrors['email']) ? ' is-invalid' : '' ?>"
              value="<?= h($formData['email']) ?>"
              placeholder="your.email@example.com"
              autocomplete="email"
              autocorrect="off"
              autocapitalize="none"
              spellcheck="false"
              maxlength="254"
              enterkeyhint="next"
              aria-describedby="hint_email<?= isset($fieldErrors['email']) ? ' err_email' : '' ?>"
              <?= isset($fieldErrors['email']) ? 'aria-invalid="true"' : '' ?>
              required
            >
            <?php if (isset($fieldErrors['email'])): ?>
              <div class="field-error" id="err_email"><?= h($fieldErrors['email']) ?></div>
            <?php endif; ?>
          </div>

          <!-- 8. Discount Code (Hook Tour Buyer Secret Word) -->
          <div class="form-group discount-group">
            <label class="form-label" for="discount_code">
              <span>8. Discount Code (Hook Tour Buyers)</span>
              <span class="badge-discount">2 Days: $<?= $discountedPriceUsd ?> USD ($<?= $savingsUsd ?> OFF)</span>
              <span class="badge-optional">Optional</span>
            </label>
            <span class="form-hint" id="hint_discount_code">
              Purchased our $<?= $hookPriceUsd ?> Tour Guide PDF? Enter the <strong>secret code printed on the last page</strong> to get <strong>$<?= $savingsUsd ?> OFF</strong> (2-day itinerary becomes <strong>$<?= $discountedPriceUsd ?> USD</strong> instead of $<?= $standardPriceUsd ?> USD; additional days remain +$<?= $extraDayPriceUsd ?>/day). Leave blank for standard pricing.
            </span>
            <input
              type="text"
              id="discount_code"
              name="discount_code"
              class="form-control discount-input<?= isset($fieldErrors['discount_code']) ? ' is-invalid' : '' ?>"
              value="<?= h($formData['discount_code']) ?>"
              placeholder="Enter secret code from the last page of your $<?= $hookPriceUsd ?> guide (Optional)"
              autocomplete="off"
              autocorrect="off"
              autocapitalize="characters"
              spellcheck="false"
              maxlength="40"
              enterkeyhint="done"
              aria-describedby="hint_discount_code<?= isset($fieldErrors['discount_code']) ? ' err_discount_code' : '' ?>"
              <?= isset($fieldErrors['discount_code']) ? 'aria-invalid="true"' : '' ?>
            >
            <?php if (isset($fieldErrors['discount_code'])): ?>
              <div class="field-error" id="err_discount_code"><?= h($fieldErrors['discount_code']) ?></div>
            <?php endif; ?>
          </div>

          <!-- Terms & Disclaimer -->
          <section class="terms-box" aria-labelledby="termsHeading">
            <h3 class="terms-title" id="termsHeading">Terms &amp; Disclaimer</h3>
            <ul class="terms-list">
              <li>
                <strong>Service Scope (No Booking Agency):</strong>
                This service creates tailor-made digital travel itineraries and local guide PDFs (informational content only). We are not a licensed travel agency and do not book, arrange, or guarantee flights, hotels, restaurants, tours, or admission tickets.
              </li>
              <li>
                <strong>Pricing &amp; Discount Code:</strong>
                A 2-day Custom Japan Tour PDF is <strong>$<?= $standardPriceUsd ?> USD</strong>, plus <strong>$<?= $extraDayPriceUsd ?> USD for each additional day</strong> (Day 3+). Buyers of our $<?= $hookPriceUsd ?> Tour Guide PDF who enter the valid secret discount code receive <strong>$<?= $savingsUsd ?> OFF</strong> (2-day itinerary for <strong>$<?= $discountedPriceUsd ?> USD</strong>, +$<?= $extraDayPriceUsd ?>/additional day).
              </li>
              <li>
                <strong>Request &amp; Payment Flow:</strong>
                Submitting this form does not charge you automatically. After receiving your request, we send a confirmation email together with your secure payment URL. Production of your custom PDF starts only after payment is confirmed.
              </li>
              <li>
                <strong>Cancellation &amp; Refund Policy:</strong>
                Due to the bespoke digital nature of this service, cancellations and refunds are generally not possible once payment is completed and creation has begun.
              </li>
              <li>
                <strong>Information Accuracy:</strong>
                Opening hours, prices, seasonal closures, and timed-entry ticket rules may change without notice. Please verify final details via official sources before your visit.
              </li>
              <li>
                <strong>Privacy:</strong>
                Your personal details are used exclusively to review your request, send your confirmation &amp; payment link, communicate regarding your custom itinerary, and deliver your guide PDF.
              </li>
            </ul>
          </section>

          <!-- Mandatory Agreement Checkbox -->
          <label class="consent-label<?= isset($fieldErrors['agree_terms']) ? ' is-invalid' : '' ?>" for="agree_terms">
            <input
              type="checkbox"
              id="agree_terms"
              name="agree_terms"
              value="1"
              <?= $formData['agree_terms'] ? 'checked' : '' ?>
              <?= isset($fieldErrors['agree_terms']) ? 'aria-invalid="true"' : '' ?>
              required
            >
            <span class="consent-text">
              I have read and agree to the <strong>Terms &amp; Disclaimer</strong> above, including the pricing ($<?= $standardPriceUsd ?> USD for 2 days / +$<?= $extraDayPriceUsd ?> per extra day / $<?= $discountedPriceUsd ?> base with valid discount code), that this is a custom PDF guide service (not a booking agency), and that no payment is charged upon submitting this form.
            </span>
          </label>
          <?php if (isset($fieldErrors['agree_terms'])): ?>
            <div class="field-error" style="margin-top: -14px; margin-bottom: 18px;"><?= h($fieldErrors['agree_terms']) ?></div>
          <?php endif; ?>

          <!-- Submit Button -->
          <button type="submit" class="btn-submit" id="submitBtn">
            Submit Custom Tour Request &rarr;
          </button>
          <p class="submit-note">
            No automatic charge &middot; 2 Days $<?= $standardPriceUsd ?> (+$<?= $extraDayPriceUsd ?>/extra day) &middot; $<?= $discountedPriceUsd ?> with Discount Code
          </p>
        </form>
      <?php endif; ?>

    </div>
  </main>

  <footer class="site-footer">
    <p>
      &copy; <?= date('Y') ?> <?= h($config['brand_name']) ?>. All rights reserved.
      &middot; <a href="../index.html">Back to ClearPath Home</a>
      &middot; <a href="../privacy.html">Privacy Policy</a>
    </p>
  </footer>

  <script>
    (function () {
      var langSelect = document.getElementById('pdf_language');
      var otherWrap  = document.getElementById('otherLangWrap');
      var otherInput = document.getElementById('pdf_language_other');

      if (langSelect && otherWrap && otherInput) {
        function toggleOther() {
          var isOther = langSelect.value === 'Other';
          otherWrap.classList.toggle('is-visible', isOther);
          otherInput.required = isOther;
        }
        langSelect.addEventListener('change', toggleOther);
        toggleOther();
      }

      // Uppercase normalization for discount code on blur
      var codeInput = document.getElementById('discount_code');
      if (codeInput) {
        codeInput.addEventListener('blur', function () {
          codeInput.value = codeInput.value.trim().toUpperCase();
        });
      }

      // Clear server-side invalid state on input once user edits a field
      var form = document.getElementById('customTourForm');
      if (form) {
        var controls = form.querySelectorAll('.form-control, input[type="checkbox"]');
        controls.forEach(function (el) {
          el.addEventListener('input', function () {
            el.classList.remove('is-invalid');
            el.removeAttribute('aria-invalid');
          });
        });

        // Move focus to first invalid control if server returned errors
        var firstInvalid = form.querySelector('[aria-invalid="true"]');
        if (firstInvalid) {
          firstInvalid.focus();
        }
      }

      var submitBtn = document.getElementById('submitBtn');
      if (form && submitBtn) {
        form.addEventListener('submit', function () {
          if (form.checkValidity()) {
            submitBtn.disabled = true;
            submitBtn.textContent = 'Sending your request...';
          }
        });
      }
    })();
  </script>
</body>
</html>
