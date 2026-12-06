<?php
declare(strict_types=1);

/**
 * Custom Japan Tour PDF Request Form (English / Inbound)
 * Compatible with ConoHa WING PHP 7.4+ / 8.x
 *
 * Pricing & Discount Flow:
 *  - Hook Tour Guide PDF : $5 USD (includes link + secret discount code on last page)
 *  - Custom Tour PDF     : $35 USD standard / $30 USD for Hook Tour buyers with valid code
 *  - Payment Flow        : Seller receives request -> sends receipt confirmation + payment URL
 *                          (or auto-includes payment URL if configured in .env)
 */

$config = require __DIR__ . '/config.php';
date_default_timezone_set($config['timezone']);

$hookPriceUsd       = (int)($config['hook_tour_price_usd'] ?? 5);
$standardPriceUsd   = (int)($config['standard_price_usd'] ?? 35);
$discountedPriceUsd = (int)($config['discounted_price_usd'] ?? 30);
$savingsUsd         = max(0, $standardPriceUsd - $discountedPriceUsd);

// Secure session cookie attributes
if (session_status() === PHP_SESSION_NONE) {
    $isHttps = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off')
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
 * Send UTF-8 plain text email safely on ConoHa WING
 */
function send_utf8_mail(
    string $to,
    string $subject,
    string $body,
    string $fromAddress,
    string $fromName,
    string $replyTo
): bool {
    $to          = sanitize_header_value($to);
    $fromAddress = sanitize_header_value($fromAddress);
    $fromName    = sanitize_header_value($fromName);
    $replyTo     = sanitize_header_value($replyTo);
    $subject     = sanitize_header_value($subject);

    if ($to === '' || !filter_var($to, FILTER_VALIDATE_EMAIL)) {
        return false;
    }

    if (function_exists('mb_language')) {
        mb_language('uni');
    }
    if (function_exists('mb_internal_encoding')) {
        mb_internal_encoding('UTF-8');
    }

    $encodedFromName = function_exists('mb_encode_mimeheader')
        ? mb_encode_mimeheader($fromName, 'UTF-8', 'B', "\r\n")
        : $fromName;

    $headers = [
        'MIME-Version: 1.0',
        'From: ' . $encodedFromName . ' <' . $fromAddress . '>',
        'Reply-To: ' . $replyTo,
        'Content-Type: text/plain; charset=UTF-8',
        'Content-Transfer-Encoding: 8bit',
        'X-Mailer: PHP/' . phpversion(),
    ];

    $headerStr = implode("\r\n", $headers);

    // Set envelope sender (-f) when valid for improved deliverability on shared hosting
    $extraParams = filter_var($fromAddress, FILTER_VALIDATE_EMAIL)
        ? '-f ' . escapeshellarg($fromAddress)
        : '';

    if (function_exists('mb_send_mail')) {
        return @mb_send_mail($to, $subject, $body, $headerStr, $extraParams);
    }
    return @mail($to, $subject, $body, $headerStr, $extraParams);
}

// Optional prefill of discount code via ?code=... (e.g., from hook tour PDF link)
$prefillCode = '';
if (isset($_GET['code']) && is_string($_GET['code'])) {
    $prefillCode = strtoupper(clean_line($_GET['code'], 40));
}

// Default form state
$formData = [
    'travel_dates'       => '',
    'group_info'         => '',
    'interests'          => '',
    'dietary'            => '',
    'pdf_language'       => 'English',
    'pdf_language_other' => '',
    'email'              => '',
    'discount_code'      => $prefillCode,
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
    // 1. Honeypot check (bots fill hidden fields)
    $honeypot = isset($_POST['company_website']) ? trim((string)$_POST['company_website']) : '';
    if ($honeypot !== '') {
        // Silently redirect to fake success without logging or mailing spam
        $_SESSION['ctr_last_submission'] = [
            'request_id'         => 'REQ-' . date('Ymd-His'),
            'travel_dates'       => '',
            'group_info'         => '',
            'interests'          => '',
            'dietary'            => '',
            'pdf_language'       => '',
            'email'              => '',
            'discount_code'      => '',
            'discount_applied'   => false,
            'invoice_amount_usd' => $standardPriceUsd,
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
    $formData['travel_dates']       = clean_line((string)($_POST['travel_dates'] ?? ''), 160);
    $formData['group_info']         = clean_line((string)($_POST['group_info'] ?? ''), 160);
    $formData['interests']          = clean_multiline((string)($_POST['interests'] ?? ''), 2500);
    $formData['dietary']            = clean_multiline((string)($_POST['dietary'] ?? ''), 600);
    $formData['pdf_language']       = clean_line((string)($_POST['pdf_language'] ?? ''), 60);
    $formData['pdf_language_other'] = clean_line((string)($_POST['pdf_language_other'] ?? ''), 80);
    $formData['email']              = clean_line((string)($_POST['email'] ?? ''), 254);
    $formData['discount_code']      = strtoupper(clean_line((string)($_POST['discount_code'] ?? ''), 40));
    $formData['agree_terms']        = isset($_POST['agree_terms']) && (string)$_POST['agree_terms'] === '1';

    // 6. Field validation
    if ($formData['travel_dates'] === '') {
        $fieldErrors['travel_dates'] = 'Please enter your travel dates and approximate number of days.';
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
            $fieldErrors['discount_code'] = 'That discount code does not match our records. Please check the secret code on the last page of your $' . $hookPriceUsd . ' tour guide, or leave this field blank to request at the standard $' . $standardPriceUsd . ' price.';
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

        $invoiceAmountUsd = $discountApplied ? $discountedPriceUsd : $standardPriceUsd;
        $paymentUrl       = $discountApplied
            ? trim((string)($config['payment_url_discounted'] ?? ''))
            : trim((string)($config['payment_url_standard'] ?? ''));

        $requestId   = 'REQ-' . date('Ymd-His') . '-' . strtoupper(bin2hex(random_bytes(2)));
        $submittedAt = date('Y-m-d H:i:s T');
        $ipAddress   = (string)($_SERVER['REMOTE_ADDR'] ?? 'unknown');
        $userAgent   = clean_line((string)($_SERVER['HTTP_USER_AGENT'] ?? 'unknown'), 250);

        $dietaryDisplay = $formData['dietary'] !== '' ? $formData['dietary'] : 'None specified';

        $priceSummaryJa = $discountApplied
            ? '$' . $discountedPriceUsd . ' USD（フック購入者割引 $' . $savingsUsd . ' OFF 適用 / 合言葉一致: ' . $formData['discount_code'] . '）'
            : '$' . $standardPriceUsd . ' USD（通常価格 / 割引コード未入力）';

        $priceSummaryEn = $discountApplied
            ? '$' . $discountedPriceUsd . ' USD ($' . $savingsUsd . ' OFF Hook Tour Buyer Discount applied - Code: ' . $formData['discount_code'] . ')'
            : '$' . $standardPriceUsd . ' USD (Standard Custom Tour PDF)';

        $subjectTag = $discountApplied
            ? '[$' . $discountedPriceUsd . ' 割引適用 / Code: ' . $formData['discount_code'] . ']'
            : '[$' . $standardPriceUsd . ' 通常]';

        // --- Admin notification email (includes ready-to-reply receipt + payment URL template) ---
        $adminSubject = '[Custom Tour Request] ' . $subjectTag . ' ' . $requestId . ' (' . $resolvedLanguage . ')';

        $paymentUrlForTemplate = $paymentUrl !== ''
            ? $paymentUrl
            : '[ここに $' . $invoiceAmountUsd . ' USD 用の決済用URL / 請求書URL を貼り付け]';

        $autoSentNote = $paymentUrl !== ''
            ? '※ .env に決済用URLが設定されているため、自動返信メールに決済用URLを同梱送信済みです。'
            : '※ 決済用URLは未自動送信です。内容確認後、下記の返信テンプレートに $' . $invoiceAmountUsd . ' USD の決済用URLを貼ってそのまま返信してください。';

        $adminBody = implode("\n", [
            '新しいカスタムツアー作成リクエストを受信しました。',
            '====================================================',
            '受付ID (Request ID)  : ' . $requestId,
            '受信日時 (Timestamp) : ' . $submittedAt,
            '請求金額 (Invoice)   : ' . $priceSummaryJa,
            '====================================================',
            $autoSentNote,
            '',
            '1. Travel Dates (旅行日程・日数):',
            $formData['travel_dates'],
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
            $discountApplied ? $formData['discount_code'] . ' (VERIFIED -> $' . $discountedPriceUsd . ' USD)' : 'None (Standard -> $' . $standardPriceUsd . ' USD)',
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
            'We have reviewed your travel details and would be delighted to create your custom guide in ' . $resolvedLanguage . '.',
            '',
            'Invoice Amount: ' . $priceSummaryEn,
            'Secure Payment Link ($' . $invoiceAmountUsd . ' USD):',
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

        $adminMailSent = send_utf8_mail(
            $config['admin_email'],
            $adminSubject,
            $adminBody,
            $config['mail_from_address'],
            $config['mail_from_name'],
            $formData['email']
        );

        // --- Auto-reply email to requester ---
        $userSubject = $paymentUrl !== ''
            ? 'Request Received & Payment Link ($' . $invoiceAmountUsd . ' USD) - ' . $requestId
            : 'We received your Custom Japan Tour Request ($' . $invoiceAmountUsd . ' USD) - ' . $requestId;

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
                'Confirmed Price: ' . $priceSummaryEn,
                '',
                '1. Our team has received your request and will review your details',
                '   within 24-48 hours.',
                '2. We will email you our official receipt confirmation together with',
                '   your secure payment URL for $' . $invoiceAmountUsd . ' USD.',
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
            '- This is a custom digital travel guide (PDF) creation service,',
            '  not a travel booking agency (flights/hotels/tickets are not booked).',
            '- Submitting this form does not automatically charge your card.',
            '- Once payment is completed and guide production begins,',
            '  cancellations and refunds are generally not available.',
            '',
            'If you need to add or update any details, simply reply to this email',
            'with your Reference ID (' . $requestId . ').',
            '',
            'Warm regards,',
            $config['brand_name'],
        ]));

        $userMailSent = send_utf8_mail(
            $formData['email'],
            $userSubject,
            $userBody,
            $config['mail_from_address'],
            $config['mail_from_name'],
            $config['mail_reply_to']
        );

        // --- Always persist backup log in protected data/ folder ---
        $record = [
            'request_id'         => $requestId,
            'submitted_at'       => $submittedAt,
            'invoice_amount_usd' => $invoiceAmountUsd,
            'discount_applied'   => $discountApplied,
            'discount_code'      => $discountApplied ? $formData['discount_code'] : '',
            'payment_url_sent'   => $paymentUrl !== '',
            'travel_dates'       => $formData['travel_dates'],
            'group_info'         => $formData['group_info'],
            'interests'          => $formData['interests'],
            'dietary'            => $dietaryDisplay,
            'pdf_language'       => $resolvedLanguage,
            'email'              => $formData['email'],
            'agreed_terms'       => true,
            'mail_admin_sent'    => $adminMailSent,
            'mail_user_sent'     => $userMailSent,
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
                'travel_dates'       => $formData['travel_dates'],
                'group_info'         => $formData['group_info'],
                'interests'          => $formData['interests'],
                'dietary'            => $dietaryDisplay,
                'pdf_language'       => $resolvedLanguage,
                'email'              => $formData['email'],
                'discount_code'      => $discountApplied ? $formData['discount_code'] : '',
                'discount_applied'   => $discountApplied,
                'invoice_amount_usd' => $invoiceAmountUsd,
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
  <title>Custom Japan Tour PDF Request ($<?= $standardPriceUsd ?> / $<?= $discountedPriceUsd ?> with Code) | <?= h($config['brand_name']) ?></title>
  <meta name="description" content="Request a tailor-made Japan travel itinerary PDF ($<?= $standardPriceUsd ?> USD standard, or $<?= $discountedPriceUsd ?> USD with the discount code from our $<?= $hookPriceUsd ?> tour guide).">
  <meta name="robots" content="noindex, nofollow">
  <link rel="stylesheet" href="style.css">
</head>
<body>

  <!-- Header -->
  <header class="site-header">
    <div class="header-inner">
      <a href="../index.html" class="brand">
        <div class="brand-mark" aria-hidden="true">JP</div>
        <div class="brand-text">
          <span class="brand-title"><?= h($config['brand_name']) ?></span>
          <span class="brand-sub">Bespoke Japan Travel Guide PDFs</span>
        </div>
      </a>
      <span class="header-badge">Custom $<?= $standardPriceUsd ?> &middot; Guide Buyers $<?= $discountedPriceUsd ?></span>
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

      <!-- Transparent Pricing Banner ($35 Standard / $30 Hook Tour Buyer Discount) -->
      <div class="pricing-banner" aria-label="Custom Tour Pricing">
        <div class="price-tier">
          <span class="price-tier-label">Standard Custom Tour PDF</span>
          <div class="price-tier-amount">$<?= $standardPriceUsd ?> <span class="price-currency">USD</span></div>
          <p class="price-tier-note">Bespoke itinerary, insider tips &amp; map links in your language.</p>
        </div>
        <div class="price-tier price-tier-special">
          <span class="price-tier-badge">Save $<?= $savingsUsd ?> &middot; Hook Tour Buyer Perk</span>
          <span class="price-tier-label">Purchased Our $<?= $hookPriceUsd ?> Tour Guide?</span>
          <div class="price-tier-amount">
            <span class="price-strike" aria-label="Regular price $<?= $standardPriceUsd ?>">$<?= $standardPriceUsd ?></span>
            $<?= $discountedPriceUsd ?> <span class="price-currency">USD</span>
          </div>
          <p class="price-tier-note">
            Enter the <strong>secret discount code</strong> from the last page of your $<?= $hookPriceUsd ?> guide below—your $<?= $hookPriceUsd ?> guide purchase is credited in full!
          </p>
        </div>
      </div>

      <div class="steps-grid" aria-label="How it works">
        <div class="step-card">
          <div class="step-num" aria-hidden="true">1</div>
          <div class="step-body">
            <h2>Submit your request</h2>
            <p>Share your trip preferences below (plus your discount code if you bought a $<?= $hookPriceUsd ?> guide). No charge today.</p>
          </div>
        </div>
        <div class="step-card">
          <div class="step-num" aria-hidden="true">2</div>
          <div class="step-body">
            <h2>Confirmation &amp; Payment URL</h2>
            <p>Once we receive your request, we email your confirmation together with your secure payment link ($<?= $standardPriceUsd ?> standard / $<?= $discountedPriceUsd ?> with valid code).</p>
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
          $sAmount   = (int)($successData['invoice_amount_usd'] ?? $standardPriceUsd);
          $sDiscount = !empty($successData['discount_applied']);
          $sCode     = (string)($successData['discount_code'] ?? '');
          $sPayUrl   = (string)($successData['payment_url'] ?? '');
        ?>
        <div class="success-panel" role="status" aria-live="polite">
          <div class="success-icon" aria-hidden="true">&#10003;</div>
          <h2>Thank You! Your Request Has Been Received.</h2>
          <p class="success-lead">
            <?php if ($sPayUrl !== ''): ?>
              We have sent a confirmation email with your secure payment link for <strong>$<?= $sAmount ?> USD</strong> to your inbox.
            <?php else: ?>
              We have sent a receipt email to your inbox. Once our team reviews your request, we will reply within <strong>24–48 hours</strong> with our confirmation and your secure payment URL for <strong>$<?= $sAmount ?> USD</strong>.
            <?php endif; ?>
            <br>No payment has been charged automatically.
          </p>

          <div class="ref-row">
            <div class="ref-box">
              Reference ID
              <strong><?= h((string)$successData['request_id']) ?></strong>
            </div>
            <div class="ref-box <?= $sDiscount ? 'ref-box-discount' : '' ?>">
              Confirmed Invoice Amount
              <strong>$<?= $sAmount ?> USD<?= $sDiscount ? ' ($' . $savingsUsd . ' OFF Applied!)' : '' ?></strong>
            </div>
          </div>

          <?php if ($sPayUrl !== '' && empty($successData['is_spam_trap'])): ?>
            <div class="pay-cta-box">
              <p>Ready to start right away? You can also open your secure payment page below:</p>
              <a href="<?= h($sPayUrl) ?>" class="btn-submit btn-pay-link" target="_blank" rel="noopener noreferrer">
                Proceed to Payment ($<?= $sAmount ?> USD) &rarr;
              </a>
            </div>
          <?php endif; ?>

          <?php if (empty($successData['is_spam_trap'])): ?>
            <div class="summary-box">
              <h3>Your Submitted Details</h3>
              <dl class="summary-list">
                <div class="summary-row">
                  <dt>Invoice Amount</dt>
                  <dd>
                    $<?= $sAmount ?> USD
                    <?php if ($sDiscount): ?>
                      (Hook Tour Buyer Discount &middot; Code: <?= h($sCode) ?>)
                    <?php else: ?>
                      (Standard Price)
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
          <p>Takes about 2 minutes. Standard custom tour is <strong>$<?= $standardPriceUsd ?> USD</strong> (or <strong>$<?= $discountedPriceUsd ?> USD</strong> with the secret code from our $<?= $hookPriceUsd ?> guide).</p>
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
          <!-- CSRF Token -->
          <input type="hidden" name="csrf_token" value="<?= h((string)$_SESSION['ctr_csrf_token']) ?>">

          <!-- Honeypot Anti-Spam Field (Do not remove) -->
          <div class="hp-field" aria-hidden="true">
            <label for="company_website">Leave this field empty</label>
            <input type="text" id="company_website" name="company_website" value="" tabindex="-1" autocomplete="off">
          </div>

          <!-- 1. Travel Dates -->
          <div class="form-group">
            <label class="form-label" for="travel_dates">
              <span>1. Travel Dates</span>
              <span class="badge-required">Required</span>
            </label>
            <span class="form-hint" id="hint_travel_dates">Enter your planned dates and number of days (approximate dates are completely fine).</span>
            <input
              type="text"
              id="travel_dates"
              name="travel_dates"
              class="form-control<?= isset($fieldErrors['travel_dates']) ? ' is-invalid' : '' ?>"
              value="<?= h($formData['travel_dates']) ?>"
              placeholder="e.g., May 10–12, 2027 (3 days) or Late October (2 days)"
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

          <!-- 2. Group Size & Ages -->
          <div class="form-group">
            <label class="form-label" for="group_info">
              <span>2. Group Size &amp; Ages</span>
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

          <!-- 3. Must-Visit or Interests -->
          <div class="form-group">
            <label class="form-label" for="interests">
              <span>3. Must-Visit or Interests</span>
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

          <!-- 4. Dietary Restrictions -->
          <div class="form-group">
            <label class="form-label" for="dietary">
              <span>4. Dietary Restrictions</span>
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

          <!-- 5. Preferred PDF Language -->
          <div class="form-group">
            <label class="form-label" for="pdf_language">
              <span>5. Preferred PDF Language</span>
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

          <!-- 6. Email -->
          <div class="form-group">
            <label class="form-label" for="email">
              <span>6. Email</span>
              <span class="badge-required">Required</span>
            </label>
            <span class="form-hint" id="hint_email">We will send your receipt confirmation, secure payment URL ($<?= $standardPriceUsd ?> or $<?= $discountedPriceUsd ?>), and final custom PDF to this email address.</span>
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

          <!-- 7. Discount Code (Hook Tour Buyer Secret Word) -->
          <div class="form-group discount-group">
            <label class="form-label" for="discount_code">
              <span>7. Hook Tour Buyer Discount Code</span>
              <span class="badge-discount">$<?= $savingsUsd ?> OFF ($<?= $standardPriceUsd ?> &rarr; $<?= $discountedPriceUsd ?>)</span>
              <span class="badge-optional">Optional</span>
            </label>
            <span class="form-hint" id="hint_discount_code">
              Purchased our $<?= $hookPriceUsd ?> Tour Guide PDF? Enter the <strong>secret code printed on the last page</strong> to receive your custom tour invoice at <strong>$<?= $discountedPriceUsd ?> USD</strong> instead of $<?= $standardPriceUsd ?> USD. Leave blank for standard pricing ($<?= $standardPriceUsd ?> USD).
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
                <strong>Pricing &amp; Hook Tour Buyer Discount:</strong>
                The standard price for a Custom Japan Tour PDF is <strong>$<?= $standardPriceUsd ?> USD</strong>. Buyers of our $<?= $hookPriceUsd ?> Tour Guide PDF receive a <strong>$<?= $savingsUsd ?> USD discount ($<?= $discountedPriceUsd ?> USD)</strong> when submitting the valid secret code found on the last page of the guide.
              </li>
              <li>
                <strong>Request &amp; Payment Flow:</strong>
                Submitting this form does not charge you automatically. After receiving your request, we send a confirmation email together with your secure payment URL ($<?= $standardPriceUsd ?> USD standard, or $<?= $discountedPriceUsd ?> USD with verified code). Production of your custom PDF starts only after payment is confirmed.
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
              I have read and agree to the <strong>Terms &amp; Disclaimer</strong> above, including the pricing ($<?= $standardPriceUsd ?> USD standard / $<?= $discountedPriceUsd ?> USD with valid discount code), that this is a custom PDF guide service (not a booking agency), and that no payment is charged upon submitting this form.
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
            No automatic charge &middot; Confirmation &amp; Payment URL emailed ($<?= $standardPriceUsd ?> / $<?= $discountedPriceUsd ?> with code)
          </p>
        </form>
      <?php endif; ?>

    </div>
  </main>

  <footer class="site-footer">
    <p>
      &copy; <?= date('Y') ?> <?= h($config['brand_name']) ?>. All rights reserved.
      &middot; <a href="../index.html">Back to Tour Portal</a>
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

      // Uppercase normalization for discount code on blur (avoid interrupting IME/typing)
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
